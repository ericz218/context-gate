"""Console adapter to the router's authenticated in-process management bridge.

The Rust app remains the only owner of settings, SQLite writes, Keychain and
runtime key caches. The console never reads API credentials from the Keychain.
"""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import http.client
import io
from pathlib import Path
import json
import os
import socket
import ssl
import stat
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request

BEDROCK_RUNTIME = re.compile(r'^https://bedrock-runtime\.([a-z0-9-]+)\.amazonaws\.com(?:/|$)')
KIRO_HOSTS = frozenset(('q.us-east-1.amazonaws.com', 'q.eu-central-1.amazonaws.com'))
LOOPBACK_HOSTS = frozenset(('127.0.0.1', 'localhost', '::1'))
MUTATING_COMMANDS = frozenset((
    'start_server', 'stop_server', 'restart_server', 'reconcile_backboard_usage',
    'upsert_provider', 'set_provider_base_quota_only', 'check_kiro_quotas',
    'delete_provider', 'upsert_provider_key', 'delete_provider_key',
    'upsert_model', 'delete_model', 'clear_logs', 'regenerate_local_api_key',
    'update_settings', 'bedrock_sync_models', 'bedrock_sync_pricing',
    'set_bedrock_model_enabled',
))

COMMANDS = frozenset(('snapshot', 'start_server', 'stop_server', 'restart_server', 'reconcile_backboard_usage',
    'upsert_provider', 'set_provider_base_quota_only', 'check_kiro_quotas',
    'delete_provider', 'test_provider_connection',
    'list_provider_keys', 'upsert_provider_key', 'delete_provider_key', 'reveal_provider_key',
    'upsert_model', 'delete_model', 'clear_logs', 'get_local_api_key',
    'regenerate_local_api_key', 'export_config', 'update_settings',
    'bedrock_sync_models', 'bedrock_sync_pricing', 'bedrock_sync_status',
    'list_bedrock_models', 'set_bedrock_model_enabled'))


_SHARED_SSL_CTX_LOCK = threading.Lock()
_SHARED_SSL_CTX = None


def _shared_ssl_context():
    global _SHARED_SSL_CTX
    if _SHARED_SSL_CTX is None:
        with _SHARED_SSL_CTX_LOCK:
            if _SHARED_SSL_CTX is None:
                _SHARED_SSL_CTX = ssl.create_default_context()
    return _SHARED_SSL_CTX


class _PooledResponse:
    """File-like HTTP response backed by an already-read buffer so the socket returns to the pool immediately."""
    def __init__(self, status, reason, headers, body, url):
        self.status = status
        self.code = status
        self.reason = reason
        self.headers = headers
        self._url = url
        self._buf = io.BytesIO(body)

    def read(self, amt=-1):
        return self._buf.read(amt)

    def geturl(self):
        return self._url

    def close(self):
        self._buf.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
        return False


class PooledHttpClient:
    """Thread-safe HTTP/HTTPS keep-alive pool with NoRedirect, no-proxy, and graded connect/read timeouts."""
    def __init__(self, max_per_host=12, idle_ttl=45.0, max_body_bytes=9 * 1024 * 1024):
        self._max_per_host = max(1, int(max_per_host))
        self._idle_ttl = float(idle_ttl)
        self._max_body_bytes = int(max_body_bytes)
        self._lock = threading.Lock()
        self._pools = {}

    def _acquire(self, key):
        now = time.monotonic()
        stale = []
        chosen = None
        with self._lock:
            q = self._pools.get(key)
            while q:
                conn, ts = q.pop()
                if now - ts <= self._idle_ttl and conn.sock is not None:
                    chosen = conn
                    break
                stale.append(conn)
        for conn in stale:
            try:
                conn.close()
            except Exception:
                pass
        return chosen

    def _release(self, key, conn):
        if conn is None or conn.sock is None:
            return
        now = time.monotonic()
        evicted = None
        with self._lock:
            q = self._pools.setdefault(key, deque())
            if len(q) >= self._max_per_host:
                evicted, _ = q.popleft()
            q.append((conn, now))
        if evicted is not None:
            try:
                evicted.close()
            except Exception:
                pass

    def close_all(self):
        with self._lock:
            conns = [c for q in self._pools.values() for c, _ in q]
            self._pools.clear()
        for conn in conns:
            try:
                conn.close()
            except Exception:
                pass

    def _new_conn(self, scheme, host, port, connect_timeout):
        if scheme == 'https':
            return http.client.HTTPSConnection(host, port, timeout=connect_timeout, context=_shared_ssl_context())
        return http.client.HTTPConnection(host, port, timeout=connect_timeout)

    def open(self, request, timeout=12, connect_timeout=None):
        if isinstance(request, str):
            request = urllib.request.Request(request)
        url = request.full_url
        parts = urllib.parse.urlsplit(url)
        scheme = (parts.scheme or '').lower()
        if scheme not in ('http', 'https') or not parts.hostname:
            raise urllib.error.URLError(f'unsupported URL scheme: {scheme}')
        host = parts.hostname
        port = parts.port or (443 if scheme == 'https' else 80)
        path = parts.path or '/'
        if parts.query:
            path += '?' + parts.query
        method = request.get_method()
        headers = {k: v for k, v in request.header_items()}
        lower_keys = {k.lower() for k in headers}
        if 'connection' not in lower_keys:
            headers['Connection'] = 'keep-alive'
        if 'accept-encoding' not in lower_keys:
            headers['Accept-Encoding'] = 'identity'
        body = request.data

        read_timeout = float(timeout) if timeout is not None else 12.0
        if connect_timeout is None:
            default_ct = 1.5 if host.lower() in LOOPBACK_HOSTS else 3.5
            eff_connect = min(read_timeout, default_ct)
        else:
            eff_connect = min(read_timeout, float(connect_timeout))

        pool_key = (scheme, host.lower(), port)
        last_err = None
        for attempt in range(2):
            conn = self._acquire(pool_key)
            reused = conn is not None
            if conn is None:
                conn = self._new_conn(scheme, host, port, eff_connect)
            try:
                if conn.sock is None:
                    conn.timeout = eff_connect
                    conn.connect()
                if conn.sock is not None:
                    conn.sock.settimeout(read_timeout)
                conn.timeout = read_timeout
                conn.request(method, path, body=body, headers=headers)
                resp = conn.getresponse()
                status = resp.status
                reason = resp.reason
                resp_headers = resp.headers
                will_close = bool(resp.will_close)
                raw = resp.read(self._max_body_bytes + 1)
                if len(raw) > self._max_body_bytes:
                    will_close = True
                if will_close:
                    try:
                        conn.close()
                    except Exception:
                        pass
                else:
                    self._release(pool_key, conn)
                if 200 <= status < 300:
                    return _PooledResponse(status, reason, resp_headers, raw, url)
                raise urllib.error.HTTPError(url, status, reason, resp_headers, io.BytesIO(raw))
            except urllib.error.HTTPError:
                raise
            except (http.client.RemoteDisconnected, http.client.BadStatusLine, BrokenPipeError, ConnectionResetError, ConnectionAbortedError) as exc:
                try:
                    conn.close()
                except Exception:
                    pass
                last_err = exc
                if reused and attempt == 0:
                    continue
                raise urllib.error.URLError(exc) from exc
            except (http.client.HTTPException, socket.timeout, TimeoutError, OSError) as exc:
                try:
                    conn.close()
                except Exception:
                    pass
                raise urllib.error.URLError(exc) from exc
        raise urllib.error.URLError(last_err or OSError('connection failed'))


def kiro_host(base):
    """Return official Kiro hostname only for clean official Kiro endpoints."""
    try:
        parts = urllib.parse.urlsplit(str(base or '').strip())
    except ValueError:
        return None
    host = (parts.hostname or '').lower()
    if (
        parts.scheme == 'https'
        and parts.username is None
        and parts.password is None
        and parts.port is None
        and host in KIRO_HOSTS
        and parts.path in ('', '/')
        and not parts.query
        and not parts.fragment
    ):
        return host
    return None


def probe_url(base):
    """Models-list URL used to test a key. Bedrock's OpenAI-compatible host has no /models."""
    base = base.rstrip('/')
    match = BEDROCK_RUNTIME.match(base)
    if match:
        return 'https://bedrock.' + match.group(1) + '.amazonaws.com/foundation-models'
    return base + '/models'


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        # Never forward local or provider credentials to a redirected endpoint.
        return None


class RouterManager:
    def __init__(self, connection_path=None, state_dir=None):
        default = Path.home() / 'Library' / 'Application Support' / 'com.localmodelrouter.desktop' / 'console-bridge.json'
        self.connection_path = Path(connection_path or os.environ.get('LMR_CONSOLE_CONNECTION', default))
        self.state_dir = Path(state_dir) if state_dir is not None else None
        self.http = PooledHttpClient()
        self._conn_lock = threading.Lock()
        self._conn_cache = None  # (stamp, port, token)
        self._snap_lock = threading.Lock()
        self._snap_cache = {}  # (period, provider) -> (monotonic_ts, data)
        self._snap_inflight = set()

    def _connection(self):
        # Never follow a symlink or accept a connection file readable by others.
        linfo = os.lstat(self.connection_path)
        if stat.S_ISLNK(linfo.st_mode):
            raise OSError('symlink not permitted')
        if not stat.S_ISREG(linfo.st_mode) or linfo.st_uid != os.getuid() or linfo.st_mode & 0o077 or linfo.st_size > 4096:
            raise ValueError('模型路由连接文件权限无效，请重新打开 Local Model Router。')
        stamp = (linfo.st_ino, linfo.st_mtime_ns, linfo.st_ctime_ns, linfo.st_size, linfo.st_mode, linfo.st_uid)
        with self._conn_lock:
            cached = self._conn_cache
            if cached is not None and cached[0] == stamp:
                return cached[1], cached[2]
        fd = os.open(self.connection_path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 4096:
                raise ValueError('模型路由连接文件权限无效，请重新打开 Local Model Router。')
            with os.fdopen(fd, 'rb', closefd=False) as file:
                data = json.loads(file.read(4097))
        finally:
            os.close(fd)
        if not isinstance(data, dict):
            raise ValueError('模型路由连接信息无效，请重新打开 Local Model Router。')
        port, token = data.get('port'), data.get('token')
        if data.get('version') != 1 or type(port) is not int or not 1 <= port <= 65535 or not isinstance(token, str) or not 32 <= len(token) <= 128 or not token.isascii() or not token.isalnum():
            raise ValueError('模型路由连接信息无效，请重新打开 Local Model Router。')
        fstamp = (info.st_ino, info.st_mtime_ns, info.st_ctime_ns, info.st_size, info.st_mode, info.st_uid)
        with self._conn_lock:
            self._conn_cache = (fstamp, port, token)
        return port, token

    def _http_open(self, request, timeout=12, connect_timeout=None):
        if isinstance(self.http, PooledHttpClient):
            return self.http.open(request, timeout=timeout, connect_timeout=connect_timeout)
        return self.http.open(request, timeout=timeout)

    def call(self, command, args=None):
        if not isinstance(command, str) or command not in COMMANDS:
            raise ValueError('未知的模型路由操作。')
        if args is not None and not isinstance(args, dict):
            raise ValueError('模型路由参数应为对象。')
        try:
            port, token = self._connection()
            payload = json.dumps({'command': command, 'args': args or {}}, ensure_ascii=False).encode()
            if len(payload) > 30000:
                raise ValueError('模型路由参数过长。')
            request = urllib.request.Request(f'http://127.0.0.1:{port}/call', data=payload,
                headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}, method='POST')
            try:
                response = self._http_open(request, timeout=50 if command == 'test_provider_connection' else 20, connect_timeout=1.5)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                raw = response.read(8 * 1024 * 1024 + 1)
                if len(raw) > 8 * 1024 * 1024:
                    raise ValueError('模型路由返回超出窗口，未发送不完整数据。')
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError('模型路由返回格式无效。')
                if response.status != 200 or 'result' not in data:
                    # Bridge errors have already passed the router's scrubber.
                    raise ValueError(data.get('error') or '模型路由操作失败。')
                return data['result']
        except (OSError, urllib.error.URLError, json.JSONDecodeError, KeyError, TypeError) as error:
            raise ValueError('模型路由尚未连接，请打开支持控制台集成的 Local Model Router。') from error

    def invalidate_snapshot_cache(self):
        with self._snap_lock:
            self._snap_cache.clear()

    def snapshot(self, period='all', provider='all'):
        if not isinstance(period, str) or period not in ('all', 'today', 'week', 'month'):
            raise ValueError('时间范围无效。')
        if not isinstance(provider, str) or not provider or len(provider.encode('utf-8')) > 200:
            raise ValueError('供应商筛选无效。')
        try:
            from console_router_quota import attach_quota_support
            selected = None if provider == 'all' else provider
            out = attach_quota_support({'connected': True, **self.call('snapshot', {'period': period, 'provider': selected})})
            with self._snap_lock:
                self._snap_cache[(period, provider)] = (time.monotonic(), out)
                if len(self._snap_cache) > 64:
                    self._snap_cache.pop(next(iter(self._snap_cache)))
            return out
        except ValueError as error:
            return {'connected': False, 'message': str(error)}

    def snapshot_cached(self, period='all', provider='all', force=False, fresh_ttl=2.0, stale_ttl=30.0):
        """Stale-While-Revalidate wrapper for /v1/router GETs: returns warm cache in <1ms and refreshes in background."""
        if not isinstance(period, str) or period not in ('all', 'today', 'week', 'month'):
            raise ValueError('时间范围无效。')
        if not isinstance(provider, str) or not provider or len(provider.encode('utf-8')) > 200:
            raise ValueError('供应商筛选无效。')
        if force:
            return self.snapshot(period, provider), 'miss'
        key = (period, provider)
        now = time.monotonic()
        with self._snap_lock:
            cached = self._snap_cache.get(key)
            if cached is not None:
                age = now - cached[0]
                if age <= fresh_ttl:
                    return cached[1], 'hit'
                if age <= stale_ttl and cached[1].get('connected'):
                    if key not in self._snap_inflight:
                        self._snap_inflight.add(key)
                        threading.Thread(
                            target=self._refresh_snapshot_bg,
                            args=(period, provider),
                            name='router-snap-swr',
                            daemon=True,
                        ).start()
                    return cached[1], 'stale'
        return self.snapshot(period, provider), 'miss'

    def _refresh_snapshot_bg(self, period, provider):
        try:
            self.snapshot(period, provider)
        except Exception:
            pass
        finally:
            with self._snap_lock:
                self._snap_inflight.discard((period, provider))

    def query_provider_quotas(self, provider_id, include_disabled=True, **kwargs):
        from console_router_quota import query_provider_quotas
        return query_provider_quotas(self, provider_id, include_disabled=include_disabled, **kwargs)

    def query_all_quotas(self, include_disabled=False, **kwargs):
        from console_router_quota import query_all_quotas
        return query_all_quotas(self, include_disabled=include_disabled, **kwargs)

    def action(self, body):
        command = body.get('command')
        args = body.get('args', {})
        if not isinstance(args, dict):
            raise ValueError('模型路由参数应为对象。')
        if command in ('open_app', 'launch_app'):
            try:
                subprocess.run(['open', *(['-gj'] if command == 'launch_app' else []), '-a', 'Local Model Router'], check=True, timeout=10,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError) as error:
                raise ValueError('Local Model Router 未能打开，请检查应用是否安装。') from error
            return {'ok': True}
        if command == 'test_keys':
            return {'result': self.test_keys(args.get('providerId'))}
        if command == 'query_provider_quotas':
            extra = {}
            if 'force' in args:
                extra['force'] = bool(args.get('force'))
            return {'result': self.query_provider_quotas(args.get('providerId'), include_disabled=bool(args.get('includeDisabled', True)), **extra)}
        if command == 'query_all_quotas':
            extra = {}
            if 'force' in args:
                extra['force'] = bool(args.get('force'))
            return {'result': self.query_all_quotas(include_disabled=bool(args.get('includeDisabled', False)), **extra)}
        if command == 'get_cached_quotas':
            from console_router_quota import get_cached_all_quotas, get_cached_provider_quotas
            pid = args.get('providerId')
            if pid is not None:
                return {'result': get_cached_provider_quotas(pid, include_disabled=bool(args.get('includeDisabled', True)), state_dir=self.state_dir)}
            return {'result': get_cached_all_quotas(include_disabled=bool(args.get('includeDisabled', False)), state_dir=self.state_dir)}
        res = self.call(command, body.get('args'))
        if command in MUTATING_COMMANDS:
            self.invalidate_snapshot_cache()
            if command in ('upsert_provider', 'delete_provider', 'upsert_provider_key', 'delete_provider_key', 'set_provider_base_quota_only'):
                try:
                    from console_router_quota import invalidate_quota_cache
                    invalidate_quota_cache(state_dir=self.state_dir)
                except Exception:
                    pass
        return {'result': res}

    def test_keys(self, provider_id, max_workers=6):
        """Probe every key of a provider concurrently; secrets stay in this process and never reach the page."""
        provider = next((p for p in self.call('snapshot')['providers'] if p.get('id') == provider_id), None)
        if not provider:
            raise ValueError('找不到该供应商。')
        khost = kiro_host(provider['baseUrl'])
        base_quota_only = bool(provider.get('baseQuotaOnly'))
        url = (
            f'https://{khost}/getUsageLimits?origin=AI_EDITOR&resourceType=AGENTIC_REQUEST'
            if khost
            else probe_url(provider['baseUrl'])
        )
        host = (urllib.parse.urlsplit(url).hostname or '').lower()
        is_loopback = host in LOOPBACK_HOSTS
        connect_timeout = 1.5 if is_loopback else 3.5
        read_timeout = 4.0 if is_loopback else 8.0
        keys = self.call('list_provider_keys', {'providerId': provider_id})

        def probe_one(key):
            row = {'id': key['id'], 'label': key['label'], 'enabled': key['enabled'], 'paused': bool(key.get('paused')), 'ok': False, 'status': None, 'latencyMs': None, 'message': ''}
            if key.get('hasSecret') is False:
                row['message'] = '待补密钥'
                return row, False
            started = time.monotonic()
            sync_needed = False
            try:
                secret = self.call('reveal_provider_key', {'id': key['id']})
                request = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + secret, 'Accept': 'application/json'})
                try:
                    response = self._http_open(request, timeout=read_timeout, connect_timeout=connect_timeout)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    raw = response.read(1024 * 1024)
                    row['status'] = response.status
                if khost and row['status'] == 200:
                    from console_router_quota import _parse_kiro
                    parsed = _parse_kiro(json.loads(raw.decode('utf-8')), base_quota_only=base_quota_only)
                    total_rem = (parsed.get('baseRemaining') or 0.0) + (parsed.get('bonusRemaining') or 0.0)
                    row['paused'] = bool(parsed.get('paused'))
                    if parsed.get('paused'):
                        row['ok'] = False
                        row['message'] = '后台已暂停（基础额度用完）'
                        if key.get('enabled') and not key.get('paused'):
                            sync_needed = True
                    elif total_rem <= 0.0:
                        row['ok'] = False
                        row['message'] = '余额已耗尽'
                        if key.get('enabled') and not base_quota_only:
                            sync_needed = True
                    else:
                        row['ok'] = True
                        row['message'] = '可用'
                else:
                    row['ok'] = row['status'] == 200
                    row['message'] = '可用' if row['ok'] else {401: '密钥无效或已过期', 403: '密钥被拒绝', 429: '已被限流'}.get(row['status'], 'HTTP %s' % row['status'])
                    if khost and row['status'] in (401, 403) and key.get('enabled'):
                        sync_needed = True
            except ValueError as error:
                row['message'] = str(error)
            except (OSError, urllib.error.URLError):
                row['message'] = '连接上游失败或超时'
            row['latencyMs'] = round((time.monotonic() - started) * 1000)
            return row, sync_needed

        results = []
        needs_kiro_sync = False
        # Preserve sequential execution when tests inject a custom non-pooled mock http opener.
        if len(keys) <= 1 or max_workers <= 1 or not isinstance(self.http, PooledHttpClient):
            for key in keys:
                row, sync_flag = probe_one(key)
                results.append(row)
                if sync_flag:
                    needs_kiro_sync = True
        else:
            workers = min(max(1, int(max_workers)), len(keys))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [pool.submit(probe_one, key) for key in keys]
                for fut in futures:
                    row, sync_flag = fut.result()
                    results.append(row)
                    if sync_flag:
                        needs_kiro_sync = True
        if khost and needs_kiro_sync:
            try:
                synced = {r['id']: r for r in self.call('check_kiro_quotas', {'providerId': provider_id, 'includeDisabled': True})}
                for row in results:
                    if row['id'] in synced:
                        row['enabled'] = bool(synced[row['id']].get('enabled'))
                        row['paused'] = bool(synced[row['id']].get('paused'))
            except ValueError:
                pass
        return results


def _resolve_provider_id(snap, selector):
    providers = snap.get('providers') or []
    text = str(selector).strip()
    if text.isdigit():
        pid = int(text)
        if any(p.get('id') == pid for p in providers):
            return pid
    lowered = text.lower()
    exact = [p for p in providers if str(p.get('name') or '').strip().lower() == lowered]
    if len(exact) == 1:
        return exact[0]['id']
    matches = [p for p in providers if lowered in str(p.get('name') or '').strip().lower()]
    if len(matches) == 1:
        return matches[0]['id']
    raise ValueError(f'无法唯一匹配供应商：{selector}')


def _format_quota_cli(data, single=False):
    def fmt_amt(val, unit):
        if val is None:
            return '—'
        return f'${val:.4f}' if unit == 'USD' else f'{val:.2f} {unit}'

    lines = []
    if single:
        reports = [data]
        unsupported = []
    else:
        t = data['totals']
        lines.append(
            f"总额度: 可用 ${t['usdAvailable']:.4f} USD"
            f" (余额 ${t['usdBalance']:.4f} + 日额 ${t['usdDaily']:.4f})"
            f" | Kiro {t['kiroCredits']:.2f} credits"
            + (f" | 不可用免费额 ${t['extraFreeUsd']:.2f}" if t['extraFreeUsd'] > 0 else '')
            + f" | 已配置 {t['supportedProviders']} / 跳过未配置 {t['unsupportedProviders']}"
        )
        reports = data.get('providers') or []
        unsupported = data.get('unsupportedProviders') or []

    for rep in reports:
        unit = rep['unit']
        dup = f" (去重 {rep['duplicateAccounts']} 个重复账户)" if rep.get('duplicateAccounts') else ''
        lines.append(
            f"\n[{rep['providerId']}] {rep['providerName']} | "
            f"启用合计 {fmt_amt(rep['enabledTotal'], unit)} | "
            f"存活去重 {fmt_amt(rep['allAliveTotal'], unit)} | "
            f"可用 {rep['usableCount']}/{rep['enabledChecked']} 启用 (共检查 {rep['checkedKeys']}/{rep['totalKeys']}){dup}"
        )
        for k in rep.get('keys') or []:
            state = 'ON' if k['enabled'] else 'OFF'
            label = k.get('label') or f"key#{k['id']}"
            dup_tag = ' [重复账户]' if k.get('duplicateAccount') else ''
            ms = f" ({k['latencyMs']}ms)" if k.get('latencyMs') is not None else ''
            lines.append(f"  #{k['id']} {label} [{state}] -> {k['message']}{dup_tag}{ms}")

    if unsupported:
        names = ', '.join(str(p.get('name') or p.get('id')) for p in unsupported)
        lines.append(f"\n未配置（不支持查余额）: {names}")
    return '\n'.join(lines)


def _cli(argv=None):
    import argparse
    import json
    import sys

    parser = argparse.ArgumentParser(prog='console_router.py', description='Local Model Router 控制台工具')
    sub = parser.add_subparsers(dest='cmd')
    q = sub.add_parser('quota', help='一键查询已配置供应商的每个 Key 额度与总额度')
    q.add_argument('-p', '--provider', help='只查询指定供应商（ID 或名称）')
    q.add_argument('-a', '--all-keys', action='store_true', help='包含已停用的密钥（查询全部供应商时默认仅查启用密钥）')
    q.add_argument('--json', action='store_true', help='以 JSON 输出')

    args = parser.parse_args(argv)
    if args.cmd != 'quota':
        parser.print_help()
        return 2

    router = RouterManager()
    try:
        if args.provider:
            snap = router.call('snapshot', {'period': 'all', 'provider': None})
            pid = _resolve_provider_id(snap, args.provider)
            data = router.query_provider_quotas(pid, include_disabled=True)
            single = True
        else:
            data = router.query_all_quotas(include_disabled=bool(args.all_keys))
            single = False
    except ValueError as err:
        print(f'错误: {err}', file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(_format_quota_cli(data, single=single))
    return 0


if __name__ == '__main__':
    raise SystemExit(_cli())
