"""Per-key and aggregate quota queries for router providers with verified balance APIs.

Only providers with a real key-level remaining quota/balance endpoint are configured here.
Providers that lack a key balance endpoint (or expose only placeholder limits like
unlimited NewAPI/OneAPI keys) are intentionally left unconfigured.
"""
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

BACKBOARD_BALANCE_URL = os.environ.get('BACKBOARD_BALANCE_URL', 'https://app.backboard.io/api/billing/balance')
KIRO_HOSTS = frozenset(('q.us-east-1.amazonaws.com', 'q.eu-central-1.amazonaws.com'))
LOOPBACK_HOSTS = frozenset(('127.0.0.1', 'localhost', '::1'))
SECRET_RE = re.compile(r'(Bearer\s+[^\s]+|(?:espr|bb|lmr|ksk|rc)_[A-Za-z0-9_-]{8,}|(?:sk|rc)-[A-Za-z0-9_-]{8,}|nvapi-[A-Za-z0-9_-]{8,})')

# Concurrency & resilience tuning
REMOTE_HOST_CONCURRENCY = 6
LOOPBACK_HOST_CONCURRENCY = 12
BRIDGE_REVEAL_CONCURRENCY = 8
REMOTE_CONNECT_TIMEOUT = 3.5
REMOTE_READ_TIMEOUT = 6.0
LOOPBACK_CONNECT_TIMEOUT = 1.5
LOOPBACK_READ_TIMEOUT = 3.5
KEY_NEGATIVE_TTL = 45.0
HOST_CIRCUIT_THRESHOLD = 3
HOST_CIRCUIT_WINDOW = 15.0
HOST_CIRCUIT_TTL = 20.0
QUOTA_CACHE_FILE = 'router-quota-cache.json'

_STATE_LOCK = threading.Lock()
_HOST_SEMAPHORES = {}
_BRIDGE_SEM = threading.Semaphore(BRIDGE_REVEAL_CONCURRENCY)
_KEY_CIRCUIT = {}    # (provider_id, key_id, secret_hash12, url) -> (expires_mono, status, message)
_HOST_FAILS = {}     # host_key -> [monotonic_ts, ...]
_HOST_OPEN_UNTIL = {}  # host_key -> expires_mono
_PROVIDER_QUOTA_CACHE = {}  # (provider_id, bool(include_disabled)) -> (wall_ms, report)
_ALL_QUOTA_CACHE = {}       # bool(include_disabled) -> (wall_ms, report)
_KIRO_SYNC_INFLIGHT = set()
_DISK_CACHE_LOADED = set()


def _host_key(url):
    parts = urllib.parse.urlsplit(str(url or ''))
    scheme = (parts.scheme or 'http').lower()
    host = (parts.hostname or '').lower()
    port = parts.port or (443 if scheme == 'https' else 80)
    return (scheme, host, port)


def _host_semaphore(url):
    hk = _host_key(url)
    with _STATE_LOCK:
        sem = _HOST_SEMAPHORES.get(hk)
        if sem is None:
            limit = LOOPBACK_HOST_CONCURRENCY if hk[1] in LOOPBACK_HOSTS else REMOTE_HOST_CONCURRENCY
            sem = threading.Semaphore(limit)
            _HOST_SEMAPHORES[hk] = sem
        return sem


def _secret_digest(secret):
    return hashlib.sha256(str(secret or '').encode('utf-8')).hexdigest()[:12]


def _key_circuit_get(provider_id, key_id, secret_hash, url):
    now = time.monotonic()
    ck = (provider_id, key_id, secret_hash, url)
    with _STATE_LOCK:
        entry = _KEY_CIRCUIT.get(ck)
        if entry is None:
            return None
        expires, status, message = entry
        if now >= expires:
            _KEY_CIRCUIT.pop(ck, None)
            return None
        return status, message


def _key_circuit_set(provider_id, key_id, secret_hash, url, status, message, ttl=KEY_NEGATIVE_TTL):
    ck = (provider_id, key_id, secret_hash, url)
    with _STATE_LOCK:
        _KEY_CIRCUIT[ck] = (time.monotonic() + ttl, status, message)
        if len(_KEY_CIRCUIT) > 512:
            _KEY_CIRCUIT.pop(next(iter(_KEY_CIRCUIT)))


def _key_circuit_clear(provider_id, key_id, secret_hash, url):
    ck = (provider_id, key_id, secret_hash, url)
    with _STATE_LOCK:
        _KEY_CIRCUIT.pop(ck, None)


def _host_circuit_check(url):
    hk = _host_key(url)
    now = time.monotonic()
    with _STATE_LOCK:
        until = _HOST_OPEN_UNTIL.get(hk)
        if until is not None:
            if now < until:
                return True
            _HOST_OPEN_UNTIL.pop(hk, None)
            _HOST_FAILS.pop(hk, None)
    return False


def _host_circuit_record_failure(url):
    hk = _host_key(url)
    now = time.monotonic()
    with _STATE_LOCK:
        stamps = [t for t in _HOST_FAILS.get(hk, ()) if now - t <= HOST_CIRCUIT_WINDOW]
        stamps.append(now)
        _HOST_FAILS[hk] = stamps
        if len(stamps) >= HOST_CIRCUIT_THRESHOLD:
            _HOST_OPEN_UNTIL[hk] = now + HOST_CIRCUIT_TTL


def _host_circuit_record_success(url):
    hk = _host_key(url)
    with _STATE_LOCK:
        _HOST_FAILS.pop(hk, None)
        _HOST_OPEN_UNTIL.pop(hk, None)


def _scrub_obj(obj):
    if isinstance(obj, str):
        return scrub_secrets(obj)
    if isinstance(obj, list):
        return [_scrub_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _scrub_obj(v) for k, v in obj.items()}
    return obj


def _load_disk_cache(state_dir):
    if not state_dir:
        return
    path = Path(state_dir) / QUOTA_CACHE_FILE
    key = str(path)
    with _STATE_LOCK:
        if key in _DISK_CACHE_LOADED:
            return
        _DISK_CACHE_LOADED.add(key)
    try:
        if not path.is_file() or path.stat().st_size > 4 * 1024 * 1024:
            return
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or data.get('version') != 1:
            return
        with _STATE_LOCK:
            for flag_str, rep in (data.get('all') or {}).items():
                if isinstance(rep, dict) and 'totals' in rep:
                    flag = flag_str == '1'
                    _ALL_QUOTA_CACHE.setdefault(flag, (int(rep.get('checkedAt') or 0), rep))
            for pk, rep in (data.get('providers') or {}).items():
                if isinstance(rep, dict) and ':' in pk:
                    pid_str, flag_str = pk.rsplit(':', 1)
                    try:
                        pid = int(pid_str)
                    except ValueError:
                        pid = pid_str
                    _PROVIDER_QUOTA_CACHE.setdefault((pid, flag_str == '1'), (int(rep.get('checkedAt') or 0), rep))
    except (OSError, ValueError, TypeError):
        pass


def _save_disk_cache(state_dir):
    if not state_dir:
        return
    path = Path(state_dir) / QUOTA_CACHE_FILE
    with _STATE_LOCK:
        all_map = {('1' if k else '0'): _scrub_obj(v[1]) for k, v in _ALL_QUOTA_CACHE.items()}
        prov_map = {f'{k[0]}:{"1" if k[1] else "0"}': _scrub_obj(v[1]) for k, v in _PROVIDER_QUOTA_CACHE.items()}
    payload = {'version': 1, 'all': all_map, 'providers': prov_map}
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        tmp = path.with_suffix('.tmp')
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            os.fchmod(f.fileno(), 0o600)
            json.dump(payload, f, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        pass


def get_cached_all_quotas(include_disabled=False, state_dir=None):
    _load_disk_cache(state_dir)
    flag = bool(include_disabled)
    with _STATE_LOCK:
        entry = _ALL_QUOTA_CACHE.get(flag)
    if entry is None:
        return None
    rep = copy.deepcopy(entry[1])
    rep['fromCache'] = True
    return rep


def get_cached_provider_quotas(provider_id, include_disabled=True, state_dir=None):
    _load_disk_cache(state_dir)
    flag = bool(include_disabled)
    with _STATE_LOCK:
        entry = _PROVIDER_QUOTA_CACHE.get((provider_id, flag))
        if entry is None and not flag:
            entry = _PROVIDER_QUOTA_CACHE.get((provider_id, True))
    if entry is None:
        return None
    rep = copy.deepcopy(entry[1])
    rep['fromCache'] = True
    return rep


def invalidate_quota_cache(provider_id=None, state_dir=None):
    with _STATE_LOCK:
        _ALL_QUOTA_CACHE.clear()
        if provider_id is None:
            _PROVIDER_QUOTA_CACHE.clear()
            _KEY_CIRCUIT.clear()
            _HOST_FAILS.clear()
            _HOST_OPEN_UNTIL.clear()
        else:
            for k in [k for k in _PROVIDER_QUOTA_CACHE if k[0] == provider_id]:
                _PROVIDER_QUOTA_CACHE.pop(k, None)
            for k in [k for k in _KEY_CIRCUIT if k[0] == provider_id]:
                _KEY_CIRCUIT.pop(k, None)
    if state_dir:
        _save_disk_cache(state_dir)


def clear_quota_caches():
    with _STATE_LOCK:
        _KEY_CIRCUIT.clear()
        _HOST_FAILS.clear()
        _HOST_OPEN_UNTIL.clear()
        _PROVIDER_QUOTA_CACHE.clear()
        _ALL_QUOTA_CACHE.clear()
        _DISK_CACHE_LOADED.clear()


def scrub_secrets(text):
    return SECRET_RE.sub('[REDACTED]', str(text or ''))


def _as_float(value):
    if value is None or isinstance(value, bool):
        return 0.0
    return float(value)


def quota_profile(provider):
    """Return quota adapter config for a provider, or None if unsupported."""
    if not isinstance(provider, dict):
        return None
    base = str(provider.get('baseUrl') or '').strip()
    if not base:
        return None
    try:
        parts = urllib.parse.urlsplit(base)
    except ValueError:
        return None

    host = (parts.hostname or '').lower()
    path = parts.path.rstrip('/')
    has_extra = bool(parts.username or parts.password or parts.query or parts.fragment)

    if parts.scheme == 'https' and host in KIRO_HOSTS and not parts.port and path == '' and not has_extra:
        return {'id': 'kiro', 'kind': 'credits', 'unit': 'credits', 'label': 'Kiro 点数'}

    if parts.scheme == 'https' and host == 'developer.amd.com.cn' and path in ('/radeon/api/v1', '/radeon/api') and not parts.port and not has_extra:
        return {'id': 'amd_tokenfactory', 'kind': 'daily', 'unit': 'USD', 'label': 'AMD TokenFactory 日额度'}

    name = str(provider.get('name') or '').strip().lower()
    is_backboard_cloud = parts.scheme == 'https' and host == 'app.backboard.io' and not parts.port and not has_extra
    is_backboard_shim = parts.scheme == 'http' and host in ('127.0.0.1', 'localhost') and name == 'backboard' and path in ('/v1', '') and not has_extra
    if is_backboard_cloud or is_backboard_shim:
        return {'id': 'backboard', 'kind': 'balance', 'unit': 'USD', 'label': 'Backboard 可用余额'}

    if parts.scheme == 'https' and host == 'sharellm.cc' and path in ('/v1', '') and not parts.port and not has_extra:
        return {'id': 'sharellm', 'kind': 'balance', 'unit': 'USD', 'label': 'ShareLLM 令牌额度'}

    if parts.scheme == 'https' and host == 'api.xingchiapi.com' and path in ('/v1', '') and not parts.port and not has_extra:
        return {'id': 'xingchi', 'kind': 'balance', 'unit': 'USD', 'label': '星驰API 钱包余额'}

    return None


def attach_quota_support(snapshot_data):
    """Annotate router snapshot providers with configured quota capability flags."""
    if not isinstance(snapshot_data, dict):
        return snapshot_data
    providers = snapshot_data.get('providers')
    if not isinstance(providers, list):
        return snapshot_data
    enriched = []
    for provider in providers:
        item = dict(provider) if isinstance(provider, dict) else provider
        if isinstance(item, dict):
            prof = quota_profile(item)
            item['quotaSupported'] = prof is not None
            item['quotaKind'] = prof['kind'] if prof else None
            item['quotaUnit'] = prof['unit'] if prof else None
        enriched.append(item)
    return dict(snapshot_data, providers=enriched)


def _read_http_error(err):
    raw = b''
    try:
        if getattr(err, 'fp', None) is not None:
            raw = err.read(4096) or b''
    except Exception:
        raw = b''
    finally:
        close = getattr(err, 'close', None)
        if callable(close):
            try:
                close()
            except Exception:
                pass
    text = raw.decode('utf-8', 'replace').strip() if raw else ''
    if text:
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                detail = obj.get('detail')
                if not detail and isinstance(obj.get('error'), dict):
                    detail = obj['error'].get('message')
                if isinstance(detail, str) and detail.strip():
                    return scrub_secrets(detail.strip())[:160]
        except Exception:
            pass
        return scrub_secrets(re.sub(r'\s+', ' ', text))[:160]
    return scrub_secrets(getattr(err, 'reason', '') or '')[:160]


def _get_json(http, url, headers, timeout=None, connect_timeout=None):
    hk = _host_key(url)
    is_loopback = hk[1] in LOOPBACK_HOSTS
    if timeout is None:
        timeout = LOOPBACK_READ_TIMEOUT if is_loopback else REMOTE_READ_TIMEOUT
    if connect_timeout is None:
        connect_timeout = LOOPBACK_CONNECT_TIMEOUT if is_loopback else REMOTE_CONNECT_TIMEOUT
    req = urllib.request.Request(url, headers=headers, method='GET')
    from console_router import PooledHttpClient
    sem = _host_semaphore(url)
    with sem:
        if isinstance(http, PooledHttpClient):
            resp_ctx = http.open(req, timeout=timeout, connect_timeout=connect_timeout)
        else:
            resp_ctx = http.open(req, timeout=timeout)
        with resp_ctx as resp:
            raw = resp.read(2 * 1024 * 1024)
            status = getattr(resp, 'status', 200)
    if status != 200:
        raise RuntimeError(f'HTTP {status}')
    data = json.loads(raw.decode('utf-8'))
    if not isinstance(data, dict):
        raise ValueError('返回格式无效')
    return data


def _parse_backboard(data):
    credit_fields = ('paid_credit_usd', 'subscription_credits_usd', 'nash_credit_usd')
    has_credit_fields = any(field in data for field in credit_fields)
    if not has_credit_fields and 'balance_usd' not in data:
        raise ValueError('余额返回缺少额度字段')
    bal = _as_float(data.get('balance_usd')) if 'balance_usd' in data else 0.0
    free = max(0.0, _as_float(data.get('free_credit_usd')))
    if 'balance_usd' in data and bal <= 0.0:
        avail = 0.0
    elif has_credit_fields:
        avail = (
            max(0.0, _as_float(data.get('paid_credit_usd')))
            + max(0.0, _as_float(data.get('subscription_credits_usd')))
            + max(0.0, _as_float(data.get('nash_credit_usd')))
        )
    else:
        avail = max(0.0, bal)

    cid = data.get('client_id')
    account_id = f'client:{cid}' if cid is not None else None
    if avail > 0:
        msg = f'可用 ${avail:.4f}'
        if free > 0:
            msg += f'（免费 ${free:.2f} 不可用）'
    else:
        msg = f'可用额度已耗尽（免费 ${free:.2f} 不可用）' if free > 0 else '余额已耗尽'
    return {
        'ok': True,
        'remaining': round(avail, 6),
        'limit': round(max(0.0, bal), 6) if 'balance_usd' in data else None,
        'used': None,
        'extraFree': round(free, 6),
        'accountId': account_id,
        'message': msg,
    }


def _parse_amd(data):
    if 'daily_cost_remaining_usd' not in data and 'daily_cost_limit_usd' not in data:
        raise ValueError('余额返回缺少日额度字段')
    limit = max(0.0, _as_float(data.get('daily_cost_limit_usd')))
    used = max(0.0, _as_float(data.get('daily_cost_used_usd')))
    rem = max(0.0, _as_float(data['daily_cost_remaining_usd']) if 'daily_cost_remaining_usd' in data else (limit - used))
    all_cost = max(0.0, _as_float((data.get('all_time') or {}).get('cost')))
    org = data.get('organization_id')
    msg = f'今日剩余 ${rem:.4f} / ${limit:.2f}'
    if all_cost > 0:
        msg += f'（累计 ${all_cost:.4f}）'
    return {
        'ok': True,
        'remaining': round(rem, 6),
        'limit': round(limit, 6),
        'used': round(used, 6),
        'extraFree': 0.0,
        'accountId': f'org:{org}' if org else None,
        'message': msg,
    }


def _parse_kiro(data, base_quota_only=False):
    breakdowns = data.get('usageBreakdownList')
    if not isinstance(breakdowns, list) or not breakdowns:
        raise ValueError('未返回 Kiro 额度明细')
    base_rem = 0.0
    base_lim = 0.0
    base_used = 0.0
    bonus_rem = 0.0
    bonus_lim = 0.0
    bonus_used = 0.0
    for item in breakdowns:
        if not isinstance(item, dict):
            continue
        lim = _as_float(item.get('usageLimitWithPrecision') if item.get('usageLimitWithPrecision') is not None else item.get('usageLimit'))
        used = _as_float(item.get('currentUsageWithPrecision') if item.get('currentUsageWithPrecision') is not None else item.get('currentUsage'))
        base_lim += max(0.0, lim)
        base_used += max(0.0, used)
        base_rem += max(0.0, lim - used)
        for bonus in item.get('bonuses') or []:
            if not isinstance(bonus, dict) or str(bonus.get('status') or '').upper() != 'ACTIVE':
                continue
            blim = max(0.0, _as_float(bonus.get('usageLimit')))
            bused = max(0.0, _as_float(bonus.get('currentUsage')))
            bonus_lim += blim
            bonus_used += bused
            bonus_rem += max(0.0, blim - bused)

    paused = bool(base_quota_only and base_rem <= 0.0)
    rem = base_rem if base_quota_only else (base_rem + bonus_rem)
    extra_bonus = bonus_rem if base_quota_only else 0.0
    plan = str(((data.get('subscriptionInfo') or {}).get('subscriptionTitle')) or '').strip()
    uid = (data.get('userInfo') or {}).get('userId')
    parts = [f'{plan}'] if plan else []
    if base_quota_only:
        if paused:
            parts.append(f'基础额度已用完（已暂停，赠送 {bonus_rem:.2f} 未启用）' if bonus_rem > 0 else '基础额度已用完（已暂停）')
        elif bonus_rem > 0:
            parts.append(f'仅基础 {base_rem:.2f} credits（赠送 {bonus_rem:.2f} 未启用）')
        else:
            parts.append(f'仅基础 {base_rem:.2f} / {base_lim:.2f} credits')
    else:
        if bonus_rem > 0:
            parts.append(f'剩余 {rem:.2f} credits（基础 {base_rem:.2f} + 赠送 {bonus_rem:.2f}）')
        else:
            parts.append(f'剩余 {rem:.2f} / {base_lim:.2f} credits')
    return {
        'ok': True,
        'remaining': round(rem, 6),
        'limit': round(base_lim if base_quota_only else (base_lim + bonus_lim), 6),
        'used': round(base_used if base_quota_only else (base_used + bonus_used), 6),
        'extraFree': 0.0,
        'extraBonusCredits': round(extra_bonus, 6),
        'baseRemaining': round(base_rem, 6),
        'bonusRemaining': round(bonus_rem, 6),
        'paused': paused,
        'pauseReason': 'base_quota_exhausted' if paused else None,
        'accountId': f'kiro:{uid}' if uid else None,
        'plan': plan or None,
        'message': ' · '.join(parts),
    }


def _build_key_request(provider, profile, secret, balance_urls=None):
    pid = profile['id']
    base = str(provider.get('baseUrl') or '').strip().rstrip('/')
    override_url = (balance_urls or {}).get(pid)
    base_quota_only = bool(provider.get('baseQuotaOnly'))
    if pid == 'backboard':
        url = override_url or BACKBOARD_BALANCE_URL
        headers = {'X-API-Key': secret, 'Accept': 'application/json', 'User-Agent': 'context-gate-router-quota/1.0'}
        parser = _parse_backboard
    elif pid == 'amd_tokenfactory':
        url = override_url or (base + '/usage' if base.endswith('/v1') else base + '/v1/usage')
        headers = {'Authorization': 'Bearer ' + secret, 'Accept': 'application/json'}
        parser = _parse_amd
    elif pid == 'kiro':
        host = urllib.parse.urlsplit(base).hostname
        url = override_url or f'https://{host}/getUsageLimits?origin=AI_EDITOR&resourceType=AGENTIC_REQUEST'
        headers = {'Authorization': 'Bearer ' + secret.strip(), 'TokenType': 'API_KEY', 'Accept': 'application/json'}
        parser = lambda data: _parse_kiro(data, base_quota_only=base_quota_only)
    else:
        raise ValueError('该供应商暂不支持查询密钥额度')
    return url, headers, parser


def _fetch_one_key(http, provider, profile, secret, balance_urls=None, timeout=None, connect_timeout=None):
    url, headers, parser = _build_key_request(provider, profile, secret, balance_urls=balance_urls)
    data = _get_json(http, url, headers, timeout=timeout, connect_timeout=connect_timeout)
    return parser(data)


def _format_http_error(err):
    code = getattr(err, 'code', None)
    detail = _read_http_error(err)
    if code == 401:
        msg = '密钥无效或已停用（401）'
    elif code == 403:
        msg = '密钥被拒绝或已停用（403）'
    elif code == 429:
        msg = '已被限流（429）'
    else:
        msg = f'HTTP {code}'
    return code, (f'{msg} · {detail}' if detail and code not in (401, 403) else msg)


def _empty_key_row(key_row, profile, message='', latency_ms=None):
    return {
        'id': key_row['id'],
        'label': str(key_row.get('label') or ''),
        'enabled': bool(key_row.get('enabled')),
        'priority': key_row.get('priority'),
        'quotaKind': profile['kind'],
        'unit': profile['unit'],
        'ok': False,
        'status': None,
        'remaining': None,
        'limit': None,
        'used': None,
        'extraFree': 0.0,
        'extraBonusCredits': 0.0,
        'baseRemaining': key_row.get('baseRemaining'),
        'bonusRemaining': key_row.get('bonusRemaining'),
        'paused': bool(key_row.get('paused')),
        'pauseReason': key_row.get('pauseReason'),
        'accountId': None,
        'duplicateAccount': False,
        'latencyMs': latency_ms,
        'message': message,
    }


def _probe_key_task(http, provider, profile, key_row, secret, balance_urls, force=False, use_circuit=True):
    base_row = _empty_key_row(key_row, profile)
    started = time.monotonic()
    url, headers, parser = _build_key_request(provider, profile, secret, balance_urls=balance_urls)
    provider_id = provider.get('id')
    sec_hash = _secret_digest(secret)
    if use_circuit and not force:
        cached_neg = _key_circuit_get(provider_id, key_row['id'], sec_hash, url)
        if cached_neg is not None:
            base_row['status'], base_row['message'] = cached_neg
            base_row['latencyMs'] = 0
            base_row['cached'] = True
            base_row['circuitOpen'] = True
            return base_row
        if _host_circuit_check(url):
            base_row['message'] = '上游短时熔断（刚连续超时，点强制刷新可重试）'
            base_row['latencyMs'] = 0
            base_row['cached'] = True
            base_row['circuitOpen'] = True
            return base_row
    try:
        data = _get_json(http, url, headers)
        parsed = parser(data)
        base_row.update(parsed)
        base_row['status'] = 200
        if use_circuit:
            _host_circuit_record_success(url)
            _key_circuit_clear(provider_id, key_row['id'], sec_hash, url)
    except urllib.error.HTTPError as err:
        code, msg = _format_http_error(err)
        base_row['status'] = code
        base_row['message'] = msg
        if use_circuit:
            _host_circuit_record_success(url)
            if code in (401, 403):
                _key_circuit_set(provider_id, key_row['id'], sec_hash, url, code, msg)
    except ValueError as err:
        base_row['message'] = scrub_secrets(str(err))
    except (OSError, urllib.error.URLError, RuntimeError, json.JSONDecodeError) as err:
        msg = '查询上游失败或超时：' + scrub_secrets(type(err).__name__)
        base_row['message'] = msg
        if use_circuit:
            _host_circuit_record_failure(url)
            _key_circuit_set(provider_id, key_row['id'], sec_hash, url, None, msg)
    base_row['latencyMs'] = round((time.monotonic() - started) * 1000)
    return base_row


def _aggregate_provider_quotas(provider, profile, all_keys, results):
    enabled_total = 0.0
    all_alive_total = 0.0
    extra_free_total = 0.0
    extra_bonus_total = 0.0
    seen_enabled_accounts = set()
    seen_all_accounts = set()
    duplicate_accounts = 0

    for row in results:
        if not row['ok'] or row['remaining'] is None:
            continue
        rem = row['remaining']
        acc = row.get('accountId')
        all_key = acc if acc else ('key:' + str(row['id']))
        if all_key not in seen_all_accounts:
            seen_all_accounts.add(all_key)
            all_alive_total += rem
        if row['enabled']:
            if acc and acc in seen_enabled_accounts:
                row['duplicateAccount'] = True
                duplicate_accounts += 1
            else:
                if acc:
                    seen_enabled_accounts.add(acc)
                enabled_total += rem
                extra_free_total += row.get('extraFree') or 0.0
                extra_bonus_total += row.get('extraBonusCredits') or 0.0

    ok_rows = [r for r in results if r['ok']]
    enabled_rows = [r for r in results if r['enabled']]
    usable_rows = [
        r for r in enabled_rows
        if r['ok'] and not r.get('paused') and (r['remaining'] or 0.0) > 0
    ]
    paused_count = sum(1 for r in enabled_rows if r.get('paused'))
    return {
        'providerId': provider['id'],
        'providerName': provider['name'],
        'providerEnabled': bool(provider.get('enabled')),
        'baseQuotaOnly': bool(provider.get('baseQuotaOnly')),
        'quotaKind': profile['kind'],
        'unit': profile['unit'],
        'checkedAt': int(time.time() * 1000),
        'totalKeys': len(all_keys),
        'checkedKeys': len(results),
        'enabledChecked': len(enabled_rows),
        'okCount': len(ok_rows),
        'usableCount': len(usable_rows),
        'pausedCount': paused_count,
        'enabledTotal': round(enabled_total, 6),
        'allAliveTotal': round(all_alive_total, 6),
        'extraFreeTotal': round(extra_free_total, 6),
        'extraBonusCredits': round(extra_bonus_total, 6),
        'duplicateAccounts': duplicate_accounts,
        'keys': results,
    }


def _fetch_shim_pool(http, provider, profile, balance_urls=None, default_name='Pool'):
    base = str(provider.get('baseUrl') or '').strip().rstrip('/')
    parts = urllib.parse.urlsplit(base)
    override_url = (balance_urls or {}).get(profile['id'])
    url = override_url or f'{parts.scheme}://{parts.netloc}/pool'
    started = time.monotonic()
    try:
        data = _get_json(http, url, {'Accept': 'application/json'}, timeout=LOOPBACK_READ_TIMEOUT, connect_timeout=LOOPBACK_CONNECT_TIMEOUT)
        raw_accounts = data.get('accounts')
        if not isinstance(raw_accounts, list):
            raise ValueError('号池返回缺少账号列表')
        return raw_accounts, round((time.monotonic() - started) * 1000), None
    except urllib.error.HTTPError as err:
        code, msg = _format_http_error(err)
        err_row = {
            'id': 1, 'label': provider.get('name') or default_name, 'enabled': True, 'priority': 1,
            'quotaKind': profile['kind'], 'unit': profile['unit'], 'ok': False, 'status': code,
            'remaining': None, 'limit': None, 'used': None, 'extraFree': 0.0, 'extraBonusCredits': 0.0,
            'paused': False, 'pauseReason': None, 'accountId': None, 'duplicateAccount': False,
            'latencyMs': round((time.monotonic() - started) * 1000), 'message': msg,
        }
        return None, 0, _aggregate_provider_quotas(provider, profile, [err_row], [err_row])
    except (OSError, ValueError, urllib.error.URLError, RuntimeError, json.JSONDecodeError) as err:
        msg = scrub_secrets(str(err)) if isinstance(err, ValueError) else ('查询号池失败或超时：' + scrub_secrets(type(err).__name__))
        err_row = {
            'id': 1, 'label': provider.get('name') or default_name, 'enabled': True, 'priority': 1,
            'quotaKind': profile['kind'], 'unit': profile['unit'], 'ok': False, 'status': None,
            'remaining': None, 'limit': None, 'used': None, 'extraFree': 0.0, 'extraBonusCredits': 0.0,
            'paused': False, 'pauseReason': None, 'accountId': None, 'duplicateAccount': False,
            'latencyMs': round((time.monotonic() - started) * 1000), 'message': msg,
        }
        return None, 0, _aggregate_provider_quotas(provider, profile, [err_row], [err_row])


def _query_quick_shim_pool(http, provider, profile, balance_urls=None):
    raw_accounts, latency, err_report = _fetch_shim_pool(
        http, provider, profile, balance_urls=balance_urls, default_name='AWS Quick',
    )
    if err_report is not None:
        return err_report

    rows = []
    for idx, acct in enumerate(raw_accounts, start=1):
        if not isinstance(acct, dict):
            continue
        healthy = bool(acct.get('healthy'))
        usage = acct.get('usage') if isinstance(acct.get('usage'), dict) else {}
        monthly = usage.get('monthly') or usage.get('overage_monthly')
        monthly = monthly if isinstance(monthly, dict) else {}
        stats = acct.get('stats') if isinstance(acct.get('stats'), dict) else {}
        pct = monthly.get('percent')
        cost = _as_float(stats.get('cost_usd'))
        if healthy:
            detail = '可用'
            if pct is not None:
                detail += f' · 月度已用 {round(float(pct))}%'
            elif cost > 0:
                detail += f' · 本机累计 ~${cost:.2f}'
            if acct.get('active'):
                detail += '（使用中）'
        else:
            reason = str(acct.get('cooldown_reason') or '不可用').strip()
            detail = f'冷却中（{reason}）'
        pid = acct.get('id')
        rows.append({
            'id': idx,
            'label': str(acct.get('email') or acct.get('display_name') or pid or f'账号 {idx}'),
            'enabled': True,
            'priority': idx,
            'quotaKind': profile['kind'],
            'unit': profile['unit'],
            'ok': True,
            'status': 200,
            'remaining': 1.0 if healthy else 0.0,
            'limit': 1.0,
            'used': 0.0 if healthy else 1.0,
            'extraFree': 0.0,
            'extraBonusCredits': 0.0,
            'paused': not healthy,
            'pauseReason': acct.get('cooldown_reason') if not healthy else None,
            'accountId': f'quick:{pid}' if pid else None,
            'duplicateAccount': False,
            'latencyMs': latency,
            'message': detail,
        })
    return _aggregate_provider_quotas(provider, profile, rows, rows)


def _format_reset_countdown(resets_at, weekly=False, now=None):
    """Format reset countdown: 5h window in hours/minutes, 7d window in days switching to h/m <= 1 day."""
    if not isinstance(resets_at, (int, float)) or isinstance(resets_at, bool):
        return ''
    cur = time.time() if now is None else float(now)
    sec = int(float(resets_at) - cur)
    if sec <= 0:
        return '即将重置'
    if weekly and sec > 86400:
        return f'{math.ceil(sec / 86400)}天后'
    mins = max(1, math.ceil(sec / 60))
    if mins >= 60:
        hours, rem_mins = divmod(mins, 60)
        return f'{hours}小时{rem_mins}分钟后' if rem_mins else f'{hours}小时后'
    return f'{mins}分钟后'


def _query_chatgpt_shim_pool(http, provider, profile, balance_urls=None):
    try:
        from console_chatgpt_shim import _compute_pool_summary, _is_account_usable
    except ImportError:
        return {'providerId': provider.get('id'), 'providerName': provider.get('name'), 'profile': profile['id'], 'unit': profile['unit'], 'label': profile['label'], 'enabledTotal': 0, 'allAliveTotal': 0, 'usableCount': 0, 'enabledChecked': 0, 'checkedKeys': 0, 'keys': [], 'error': 'Local pool shim is not installed.'}

    raw_accounts, latency, err_report = _fetch_shim_pool(
        http, provider, profile, balance_urls=balance_urls, default_name='ChatGPT 号池',
    )
    if err_report is not None:
        return err_report

    rows = []
    for idx, acct in enumerate(raw_accounts, start=1):
        if not isinstance(acct, dict):
            continue
        usable = _is_account_usable(acct)
        usage = acct.get('usage') if isinstance(acct.get('usage'), dict) else {}
        pri = usage.get('primary') if isinstance(usage.get('primary'), dict) else {}
        sec = usage.get('secondary') if isinstance(usage.get('secondary'), dict) else {}
        rc = usage.get('reset_credits') if isinstance(usage.get('reset_credits'), dict) else {}
        if usable:
            parts = ['可用']
            pause_reason = None
        elif acct.get('needs_reauth'):
            parts = ['需重新登录']
            pause_reason = 'needs_reauth'
        elif (acct.get('cooldown_sec') or 0) > 0:
            reason = str(acct.get('cooldown_reason') or '不可用').strip()
            parts = [f'冷却中（{reason}）']
            pause_reason = reason
        else:
            parts = ['当前周期额度已满']
            pause_reason = 'limit_reached'
        if pri.get('used_percent') is not None:
            p_rem = _format_reset_countdown(pri.get('resets_at'), weekly=False)
            p_txt = f"5h 已用 {round(float(pri['used_percent']))}%"
            parts.append(f'{p_txt}（{p_rem}重置）' if p_rem else p_txt)
        if sec.get('used_percent') is not None:
            s_rem = _format_reset_countdown(sec.get('resets_at'), weekly=True)
            s_txt = f"7d 已用 {round(float(sec['used_percent']))}%"
            parts.append(f'{s_txt}（{s_rem}重置）' if s_rem else s_txt)
        rc_count = rc.get('available_count') or 0
        if isinstance(rc_count, int) and rc_count > 0:
            parts.append(f'Reset券 {rc_count}张')
        detail = ' · '.join(parts)
        if acct.get('active'):
            detail += '（使用中）'
        pid = acct.get('id')
        rows.append({
            'id': idx,
            'label': str(acct.get('email') or acct.get('display_name') or pid or f'账号 {idx}'),
            'enabled': True,
            'priority': idx,
            'quotaKind': profile['kind'],
            'unit': profile['unit'],
            'ok': True,
            'status': 200,
            'remaining': 1.0 if usable else 0.0,
            'limit': 1.0,
            'used': 0.0 if usable else 1.0,
            'extraFree': 0.0,
            'extraBonusCredits': 0.0,
            'paused': not usable,
            'pauseReason': pause_reason,
            'accountId': f'chatgpt:{pid}' if pid else None,
            'duplicateAccount': False,
            'latencyMs': latency,
            'message': detail,
        })
    report = _aggregate_provider_quotas(provider, profile, rows, rows)
    pool_sum = _compute_pool_summary(raw_accounts)
    if pool_sum.get('total_accounts'):
        def _fmt_p(v):
            if v is None:
                return '--'
            return f'{v:.1f}%' if 0 < v < 1 else f'{round(v)}%'
        if pool_sum.get('exhausted_5h'):
            r5 = _format_reset_countdown(pool_sum.get('next_5h_reset_at'), weekly=False)
            p5 = f'5h 已耗尽（最快{r5}恢复）' if r5 else '5h 已耗尽'
        else:
            p5 = f"可用 5h {_fmt_p(pool_sum.get('available_5h_percent'))}"
        note_parts = [p5]
        if pool_sum.get('exhausted_7d'):
            r7 = _format_reset_countdown(pool_sum.get('next_7d_reset_at'), weekly=True)
            note_parts.append(f'周已耗尽（最快{r7}恢复）' if r7 else '周已耗尽')
        elif pool_sum.get('available_7d_percent') is not None:
            note_parts.append(f"周 {_fmt_p(pool_sum.get('available_7d_percent'))}")
        report['summaryNote'] = ' · '.join(note_parts)
    return report


def _trigger_kiro_sync_bg(router, provider_id, include_disabled):
    with _STATE_LOCK:
        if provider_id in _KIRO_SYNC_INFLIGHT:
            return
        _KIRO_SYNC_INFLIGHT.add(provider_id)

    def _run():
        try:
            router.call('check_kiro_quotas', {'providerId': provider_id, 'includeDisabled': bool(include_disabled)})
        except Exception:
            pass
        finally:
            with _STATE_LOCK:
                _KIRO_SYNC_INFLIGHT.discard(provider_id)

    threading.Thread(target=_run, name=f'kiro-sync-{provider_id}', daemon=True).start()


def query_provider_quotas(router, provider_id, include_disabled=True, balance_urls=None, provider=None, max_workers=8, force=False, use_circuit=True):
    """Query remaining quota/balance for one supported provider's keys concurrently."""
    if provider is None:
        provider = next((p for p in router.call('snapshot')['providers'] if p.get('id') == provider_id), None)
    if not provider:
        raise ValueError('找不到该供应商。')
    profile = quota_profile(provider)
    if not profile:
        raise ValueError('该供应商暂不支持查询密钥额度。')

    state_dir = getattr(router, 'state_dir', None)
    if profile['id'] == 'quick_shim':
        report = _query_quick_shim_pool(router.http, provider, profile, balance_urls=balance_urls)
        if not balance_urls:
            with _STATE_LOCK:
                _PROVIDER_QUOTA_CACHE[(provider_id, bool(include_disabled))] = (report['checkedAt'], copy.deepcopy(report))
            _save_disk_cache(state_dir)
        return report
    if profile['id'] == 'chatgpt_shim':
        report = _query_chatgpt_shim_pool(router.http, provider, profile, balance_urls=balance_urls)
        if not balance_urls:
            with _STATE_LOCK:
                _PROVIDER_QUOTA_CACHE[(provider_id, bool(include_disabled))] = (report['checkedAt'], copy.deepcopy(report))
            _save_disk_cache(state_dir)
        return report

    all_keys = router.call('list_provider_keys', {'providerId': provider_id})
    target_keys = all_keys if include_disabled else [k for k in all_keys if k.get('enabled')]

    def reveal_and_probe(key_row):
        if key_row.get('hasSecret') is False:
            return _empty_key_row(key_row, profile, message='待补密钥', latency_ms=0)
        try:
            with _BRIDGE_SEM:
                secret = router.call('reveal_provider_key', {'id': key_row['id']})
        except ValueError as err:
            return _empty_key_row(key_row, profile, message=scrub_secrets(str(err)), latency_ms=0)
        if not str(secret or '').strip():
            return _empty_key_row(key_row, profile, message='密钥为空', latency_ms=0)
        return _probe_key_task(
            router.http, provider, profile, key_row, secret, balance_urls,
            force=bool(force), use_circuit=bool(use_circuit),
        )

    probed = {}
    if len(target_keys) == 1 or max_workers <= 1:
        for key_row in target_keys:
            probed[key_row['id']] = reveal_and_probe(key_row)
    elif target_keys:
        workers = min(max(1, int(max_workers)), len(target_keys))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [(kr['id'], pool.submit(reveal_and_probe, kr)) for kr in target_keys]
            for kid, fut in futures:
                probed[kid] = fut.result()

    ordered_results = [probed[k['id']] for k in target_keys]
    if profile['id'] == 'kiro' and not balance_urls:
        base_quota_only = bool(provider.get('baseQuotaOnly'))
        key_by_id = {k['id']: k for k in target_keys}
        needs_sync = False
        for row in ordered_results:
            orig = key_by_id.get(row['id']) or {}
            if row.get('ok'):
                if bool(row.get('paused')) != bool(orig.get('paused')):
                    needs_sync = True
                    break
                total_rem = (row.get('baseRemaining') or 0.0) + (row.get('bonusRemaining') or 0.0)
                if orig.get('enabled') and not base_quota_only and total_rem <= 0.0:
                    needs_sync = True
                    break
            elif row.get('status') in (401, 403) and orig.get('enabled'):
                needs_sync = True
                break
        if needs_sync:
            _trigger_kiro_sync_bg(router, provider_id, include_disabled)

    report = _aggregate_provider_quotas(provider, profile, all_keys, ordered_results)
    if not balance_urls:
        with _STATE_LOCK:
            _PROVIDER_QUOTA_CACHE[(provider_id, bool(include_disabled))] = (report['checkedAt'], copy.deepcopy(report))
        _save_disk_cache(state_dir)
    return report


def query_all_quotas(router, include_disabled=False, balance_urls=None, max_workers=8, force=False, use_circuit=True):
    """Query all configured quota-capable providers concurrently and compute aggregate totals."""
    providers = router.call('snapshot').get('providers') or []
    supported_providers = []
    unsupported = []

    for provider in providers:
        prof = quota_profile(provider)
        if not prof:
            unsupported.append({'id': provider.get('id'), 'name': provider.get('name')})
            continue
        supported_providers.append(provider)

    if len(supported_providers) <= 1 or max_workers <= 1:
        supported_reports = [
            query_provider_quotas(
                router,
                provider.get('id'),
                include_disabled=include_disabled,
                balance_urls=balance_urls,
                provider=provider,
                max_workers=max_workers,
                force=force,
                use_circuit=use_circuit,
            )
            for provider in supported_providers
        ]
    else:
        prov_workers = min(len(supported_providers), max(2, int(max_workers)))
        with ThreadPoolExecutor(max_workers=prov_workers) as pool:
            futures = [
                pool.submit(
                    query_provider_quotas,
                    router,
                    provider.get('id'),
                    include_disabled=include_disabled,
                    balance_urls=balance_urls,
                    provider=provider,
                    max_workers=max_workers,
                    force=force,
                    use_circuit=use_circuit,
                )
                for provider in supported_providers
            ]
            supported_reports = [fut.result() for fut in futures]

    usd_balance = sum(r['enabledTotal'] for r in supported_reports if r['unit'] == 'USD' and r['quotaKind'] == 'balance')
    usd_daily = sum(r['enabledTotal'] for r in supported_reports if r['unit'] == 'USD' and r['quotaKind'] == 'daily')
    kiro_credits = sum(r['enabledTotal'] for r in supported_reports if r['quotaKind'] == 'credits')
    quick_accounts = sum(r['usableCount'] for r in supported_reports if r['quotaKind'] == 'pool')
    extra_free = sum(r['extraFreeTotal'] for r in supported_reports if r['unit'] == 'USD')
    extra_bonus_credits = sum(r.get('extraBonusCredits', 0.0) for r in supported_reports if r['quotaKind'] == 'credits')

    result = {
        'checkedAt': int(time.time() * 1000),
        'includeDisabled': bool(include_disabled),
        'providers': supported_reports,
        'unsupportedProviders': unsupported,
        'totals': {
            'usdAvailable': round(usd_balance + usd_daily, 6),
            'usdBalance': round(usd_balance, 6),
            'usdDaily': round(usd_daily, 6),
            'kiroCredits': round(kiro_credits, 6),
            'quickAccounts': quick_accounts,
            'extraFreeUsd': round(extra_free, 6),
            'extraBonusCredits': round(extra_bonus_credits, 6),
            'supportedProviders': len(supported_reports),
            'unsupportedProviders': len(unsupported),
            'checkedKeys': sum(r['checkedKeys'] for r in supported_reports),
            'usableKeys': sum(r['usableCount'] for r in supported_reports),
        },
    }
    if not balance_urls:
        with _STATE_LOCK:
            _ALL_QUOTA_CACHE[bool(include_disabled)] = (result['checkedAt'], copy.deepcopy(result))
        _save_disk_cache(getattr(router, 'state_dir', None))
    return result
