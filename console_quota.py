"""Read subscription limits without model turns; credentials never leave readers."""
import base64
from bisect import bisect_left, bisect_right
import copy
import datetime
import json
import math
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import sqlite3
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    import tomllib
except ImportError:
    tomllib = None

INTERVALS = (5, 15, 30, 60, 180, 300, 600, 1800)
MIN_INTERVAL = {'claude': 60}  # Claude usage endpoint answers 429 to faster polling
PLATFORMS = ('codex', 'claude', 'agy-a', 'agy-b', 'agy-c', 'agy-d', 'devin', 'kiro')
READ_TIMEOUT = 20
DEFAULT = {'enabled': False, 'interval': 60, 'five_hour_threshold': 10, 'weekly_threshold': 5, 'notify': True, 'stop_all': False, 'resume_paused': False}
WINDOW_SECONDS = {'five_hour': 5*3600, 'weekly': 7*86400}
RANGES = ('day', 'week', 'month', 'year', 'all')
RANGE_SECONDS = {'week': 7*86400, 'month': 30*86400, 'year': 365*86400}
HISTORY_FILE = 'quota-history.jsonl'
HISTORY_ARCHIVE_FILE = 'quota-history.archive.jsonl'
HISTORY_KEEP = 5000
HISTORY_BYTES = 10*1024*1024


class QuotaError(Exception):
    def __init__(self, message, retry_after=0, unlinked=False):
        super().__init__(message)
        self.retry_after = retry_after
        self.unlinked = bool(unlinked)


def percent(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        return None
    return max(0, min(100, 100-value))


def parse_number(value):
    if type(value) in (int, float) and math.isfinite(value):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', text):
            try:
                number = float(text)
            except ValueError:
                return None
            if math.isfinite(number):
                return number
    return None


def reset_time(value):
    if type(value) in (int, float) and math.isfinite(value) and value > 0:
        return value
    if isinstance(value, dict):
        seconds = parse_number(value.get('seconds'))
        if seconds is not None and seconds > 0:
            return seconds
        return None
    if isinstance(value, str):
        try:
            dt = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
            if dt.tzinfo:
                ts = dt.timestamp()
                if ts > 0: return ts
        except (ValueError, OverflowError, OSError): pass
    return None


def has_numeric_quota(windows):
    return isinstance(windows, list) and bool(windows) and any(
        isinstance(w, dict) and type(w.get('remaining')) in (int, float) and math.isfinite(w['remaining'])
        for w in windows)


def parse_claude(data):
    if not isinstance(data, dict): raise QuotaError('Claude额度响应无效')
    return [{'bucket': 'claude', 'window': name, 'remaining': percent((data.get(key) or {}).get('utilization')), 'resets_at': reset_time((data.get(key) or {}).get('resets_at'))}
            for name, key in [('five_hour', 'five_hour'), ('weekly', 'seven_day')]
            if isinstance(data.get(key), dict)]


def parse_codex(data):
    if not isinstance(data, dict): raise QuotaError('Codex额度响应无效')
    buckets = data.get('rateLimitsByLimitId')
    if not isinstance(buckets, dict) or not buckets:
        single = data.get('rateLimits')
        buckets = {str(single.get('limitId') or 'codex'): single} if isinstance(single, dict) else {}
    windows = []
    for identifier, bucket in buckets.items():
        if not isinstance(bucket, dict): continue
        for key in ('primary', 'secondary'):
            w = bucket.get(key)
            if not isinstance(w, dict): continue
            duration = w.get('windowDurationMins')
            if duration not in (300, 10080): continue
            windows.append({'bucket': str(identifier)[:100], 'window': 'five_hour' if duration == 300 else 'weekly',
                            'remaining': percent(w.get('usedPercent')), 'resets_at': reset_time(w.get('resetsAt'))})
    return windows


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args): return None


_ORIG_BUILD_OPENER = urllib.request.build_opener
_QUOTA_HTTP_LOCK = threading.Lock()
_QUOTA_HTTP = None
_ACCOUNT_FILE_CACHE = {}  # path_str -> (stamp, value)
_ACCOUNT_CACHE_LOCK = threading.Lock()


def _open_quota_http(req, timeout=10, connect_timeout=3.5):
    """Use shared keep-alive PooledHttpClient unless tests patched urllib.request.build_opener."""
    if urllib.request.build_opener is not _ORIG_BUILD_OPENER:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        return opener.open(req, timeout=timeout)
    global _QUOTA_HTTP
    if _QUOTA_HTTP is None:
        with _QUOTA_HTTP_LOCK:
            if _QUOTA_HTTP is None:
                from console_router import PooledHttpClient
                _QUOTA_HTTP = PooledHttpClient(max_per_host=4, idle_ttl=45.0, max_body_bytes=512 * 1024)
    return _QUOTA_HTTP.open(req, timeout=timeout, connect_timeout=connect_timeout)


def _cached_file_stamp(path):
    try:
        st = Path(path).stat()
        return (st.st_ino, st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def read_claude():
    try:
        p = subprocess.run(['/usr/bin/security', 'find-generic-password', '-s', 'Claude Code-credentials', '-w'], capture_output=True, timeout=6)
        if p.returncode: raise QuotaError('未找到Claude Code登录；请先登录后刷新')
        token = json.loads(p.stdout).get('claudeAiOauth', {}).get('accessToken')
        if not isinstance(token, str) or not token: raise QuotaError('Claude Code未提供订阅登录令牌')
        req = urllib.request.Request('https://api.anthropic.com/api/oauth/usage', headers={
            'Authorization': 'Bearer '+token, 'anthropic-beta': 'oauth-2025-04-20', 'Accept': 'application/json'})
        # No redirects or inherited proxy: credentials go only to the fixed official endpoint.
        with _open_quota_http(req, timeout=10, connect_timeout=3.5) as response:
            raw = response.read(262145)
        if len(raw) > 262144: raise QuotaError('Claude额度响应超出预期')
        return parse_claude(json.loads(raw))
    except urllib.error.HTTPError as exc:
        if exc.code == 401: raise QuotaError('Claude登录已过期；请在Claude Code重新登录后刷新') from None
        if exc.code == 429:
            try: delay = max(60, float(exc.headers.get('Retry-After', 60)))
            except (ValueError, TypeError): delay = 60
            if not math.isfinite(delay): delay = 60
            raise QuotaError('Claude额度查询受限，正在等待重试', min(delay, 86400)) from None
        raise QuotaError('Claude额度接口不可用（HTTP %s）' % exc.code) from None
    except QuotaError: raise
    except (OSError, ValueError, subprocess.SubprocessError):
        raise QuotaError('Claude额度读取失败；请检查登录与网络后刷新') from None


def codex_executable():
    configured = os.environ.get('QUOTAGUARD_CODEX')
    if configured and Path(configured).is_file() and os.access(configured, os.X_OK): return configured
    executable = shutil.which('codex')
    if executable: return executable
    for bundled in (Path('/opt/homebrew/bin/codex'), Path('/usr/local/bin/codex'), Path('/Applications/Codex.app/Contents/Resources/codex')):
        if bundled.is_file() and os.access(bundled, os.X_OK): return str(bundled)
    raise QuotaError('未找到Codex CLI；请安装或设置QUOTAGUARD_CODEX')


def read_codex():
    p = None
    try:
        p = subprocess.Popen([codex_executable(), 'app-server', '--stdio'], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=Path.home())
        def send(message):
            p.stdin.write((json.dumps(message)+'\n').encode()); p.stdin.flush()
        send({'id': 1, 'method': 'initialize', 'params': {'clientInfo': {'name': 'quota_guard', 'title': 'QuotaGuard', 'version': '1.0.0'}}})
        buffer = b''; total = 0; deadline = time.monotonic()+READ_TIMEOUT
        account = None; windows = None
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout, selectors.EVENT_READ)
            while time.monotonic() < deadline:
                if not sel.select(max(0, deadline-time.monotonic())): break
                chunk = os.read(p.stdout.fileno(), 65536)
                if not chunk: raise QuotaError('Codex额度服务提前退出；请检查登录')
                total += len(chunk); buffer += chunk
                if total > 262144: raise QuotaError('Codex额度响应超出预期')
                while b'\n' in buffer:
                    line, buffer = buffer.split(b'\n', 1)
                    msg = json.loads(line)
                    if msg.get('id') not in (1, 2, 3, 4): continue
                    if 'error' in msg: raise QuotaError('无法读取Codex额度；请检查ChatGPT登录')
                    if msg['id'] == 1:
                        send({'method': 'initialized', 'params': {}})
                        send({'id': 2, 'method': 'account/read', 'params': {'refreshToken': False}})
                    elif msg['id'] == 2:
                        current = (msg.get('result') or {}).get('account') or {}
                        account = current.get('email') if current.get('type') == 'chatgpt' else None
                        if not isinstance(account, str) or not account: account = None
                        send({'id': 3, 'method': 'account/rateLimits/read'})
                    elif msg['id'] == 3:
                        windows = parse_codex(msg.get('result'))
                        send({'id': 4, 'method': 'account/read', 'params': {'refreshToken': False}})
                    else:
                        current = (msg.get('result') or {}).get('account') or {}
                        after = current.get('email') if current.get('type') == 'chatgpt' else None
                        if not isinstance(after, str) or not after: after = None
                        if after != account: raise QuotaError('Codex账号在检查期间切换，请重新检查')
                        return {'account': account, 'windows': windows}
        raise QuotaError('Codex额度读取超时；请检查网络')
    except QuotaError: raise
    except (OSError, ValueError, subprocess.SubprocessError):
        raise QuotaError('Codex额度读取失败；请检查登录与网络后刷新') from None
    finally:
        if p:
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=1)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
            if p.stdin: p.stdin.close()
            if p.stdout: p.stdout.close()


ANSI_RE = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-_]')
AGY_MISSING_VALUES = {'disabled', 'n/a', 'na', '-', '--', 'none', 'unavailable', 'unknown'}
AGY_LOGIN_HINTS = ('sign in', 'log in', 'please login', 'login required', 'open the following url',
                   'https://accounts.google.com', 'please authorize', 'authorization required', 'oauth login',
                   'visit this url', 'paste the code', 'not logged in', 'unauthenticated',
                   'authentication required', 'please authenticate', '未登录', '请登录', '授权链接')


def strip_ansi(text):
    return ANSI_RE.sub('', text).replace('\r', '')


def agy_window_name(label):
    lower = re.sub(r'\s+', ' ', str(label).lower()).strip()
    if 'five hour' in lower or '5h' in lower or '5 hour' in lower:
        return 'five_hour'
    if 'weekly' in lower or 'week' in lower or '7d' in lower or 'seven day' in lower:
        return 'weekly'
    return None


def agy_value(raw):
    text = str(raw).strip()
    if text.lower() in AGY_MISSING_VALUES:
        return None, True
    number_text = text[:-1].strip() if text.endswith('%') else text
    try:
        number = float(number_text)
    except (TypeError, ValueError):
        return None, False
    if not math.isfinite(number):
        return None, False
    number = max(0.0, min(100.0, number))
    return int(number) if number.is_integer() else number, True


def parse_agy(text):
    if not isinstance(text, str):
        return []
    windows = []
    for raw_line in strip_ansi(text).splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if '\t' in line:
            parts = [part.strip() for part in line.split('\t')]
        else:
            parts = [part.strip() for part in re.split(r'\s{2,}', line) if part.strip()]
        bucket = label = value_text = reset_text = None
        window = None
        if len(parts) >= 3 and agy_window_name(parts[1]):
            bucket, label, value_text = parts[0], parts[1], parts[2]
            reset_text = parts[3] if len(parts) >= 4 else ''
            window = agy_window_name(label)
        if window is None:
            match = re.search(r'(?i)(five\s*hour|5\s*hour|5h|weekly|week|7d|seven\s*day)', line)
            if not match:
                continue
            bucket = line[:match.start()].strip(' \t:-')
            tokens = line[match.start():].strip().split()
            value_index = None
            for index, token in enumerate(tokens):
                if agy_value(token)[1]:
                    value_index = index
                    break
            if value_index is None:
                continue
            label = ' '.join(tokens[:value_index])
            window = agy_window_name(label)
            if window is None:
                continue
            value_text = tokens[value_index]
            reset_text = tokens[value_index+1] if value_index+1 < len(tokens) else ''
        remaining, recognized = agy_value(value_text)
        if not recognized or not bucket:
            continue
        windows.append({'bucket': bucket[:100], 'window': window, 'remaining': remaining,
                        'resets_at': reset_time(reset_text)})
    return windows


def kill_process_group(process):
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except OSError:
        pass
    try:
        process.wait(timeout=0.5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            pass
        try:
            process.wait(timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            pass
    except OSError:
        pass


def agy_executable(variant, binary=None):
    if binary is not None:
        candidate = Path(binary)
        if candidate.is_file() and os.access(str(candidate), os.X_OK):
            return str(candidate)
        raise QuotaError(f'未链接：未找到 agy-{variant} 命令', unlinked=True)
    configured = os.environ.get(f'QUOTAGUARD_AGY_{variant.upper()}')
    if configured and Path(configured).is_file() and os.access(configured, os.X_OK):
        return configured
    candidate = Path.home() / f'.local/bin/agy-{variant}'
    if candidate.is_file() and os.access(str(candidate), os.X_OK):
        return str(candidate)
    executable = shutil.which(f'agy-{variant}')
    if executable:
        return executable
    candidate = Path.home() / '.local' / 'bin' / f'agy-{variant}'
    if candidate.is_file() and os.access(str(candidate), os.X_OK):
        return str(candidate)
    raise QuotaError(f'未链接：未找到 agy-{variant} 命令', unlinked=True)


def read_agy(variant, binary=None, timeout=READ_TIMEOUT):
    variant = str(variant).lower()
    if variant not in ('a', 'b', 'c', 'd'):
        raise QuotaError(f'未链接：未知 agy 变体 {variant}', unlinked=True)
    command = agy_executable(variant, binary)
    env = dict(os.environ)
    env['AGISO_NO_OPEN'] = '1'
    process = None
    try:
        try:
            process = subprocess.Popen([command, '/quota'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, env=env, start_new_session=True)
        except (OSError, subprocess.SubprocessError):
            raise QuotaError(f'未链接：未找到 agy-{variant} 命令', unlinked=True) from None
        stdout_bytes = bytearray()
        stderr_bytes = bytearray()
        total = 0
        effective_timeout = min(timeout, READ_TIMEOUT)
        deadline = time.monotonic()+effective_timeout
        timed_out = False
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            selector.register(process.stderr, selectors.EVENT_READ)
            while True:
                remaining_time = deadline-time.monotonic()
                if remaining_time <= 0:
                    timed_out = True
                    break
                if process.poll() is not None and not selector.get_map():
                    break
                events = selector.select(min(0.1, remaining_time)) if selector.get_map() else []
                if not events:
                    if not selector.get_map() and process.poll() is None:
                        try:
                            process.wait(timeout=min(0.2, max(0, deadline-time.monotonic())))
                        except (OSError, subprocess.TimeoutExpired):
                            pass
                    continue
                for key, _ in events:
                    stream = key.fileobj
                    try:
                        chunk = os.read(stream.fileno(), 65536)
                    except (OSError, ValueError):
                        chunk = b''
                    if not chunk:
                        try:
                            selector.unregister(stream)
                        except (KeyError, ValueError):
                            pass
                        continue
                    total += len(chunk)
                    if stream is process.stdout:
                        stdout_bytes.extend(chunk)
                    else:
                        stderr_bytes.extend(chunk)
                    if total > 262144:
                        raise QuotaError('agy 额度响应超出预期')
                    stdout_text = stdout_bytes.decode('utf-8', 'replace')
                    probe = strip_ansi((bytes(stdout_bytes)+bytes(stderr_bytes)).decode('utf-8', 'replace')).lower()
                    if any(hint in probe for hint in AGY_LOGIN_HINTS) and not has_numeric_quota(parse_agy(stdout_text)):
                        raise QuotaError('未链接：尚未登录', unlinked=True)
        if timed_out:
            raise QuotaError('未链接：读取超时或等待登录', unlinked=True)
        try:
            process.wait(timeout=0.2)
        except (OSError, subprocess.TimeoutExpired):
            pass
        rc = process.poll()
        if rc is None:
            raise QuotaError('未链接：读取超时或等待登录', unlinked=True)
        stdout_text = stdout_bytes.decode('utf-8', 'replace')
        stderr_text = stderr_bytes.decode('utf-8', 'replace')
        if rc == 3:
            raise QuotaError('未链接：尚未登录', unlinked=True)
        windows = parse_agy(stdout_text)
        if not has_numeric_quota(windows):
            windows = parse_agy(stdout_text+'\n'+stderr_text)
        if rc != 0 and not has_numeric_quota(windows):
            raise QuotaError(f'未链接：agy-{variant} 执行失败（退出码 {rc}）', unlinked=True)
        if not has_numeric_quota(windows):
            raise QuotaError('未获取到具体额度数字', unlinked=True)
        return windows
    except QuotaError:
        raise
    except (OSError, ValueError, subprocess.SubprocessError):
        raise QuotaError('未链接：agy 额度读取失败', unlinked=True) from None
    finally:
        if process is not None:
            kill_process_group(process)
            try:
                if process.stdout: process.stdout.close()
            except OSError:
                pass
            try:
                if process.stderr: process.stderr.close()
            except OSError:
                pass


def strip_toml_comment(line):
    in_single = False
    in_double = False
    escaped = False
    out = []
    for char in line:
        if in_double and escaped:
            out.append(char)
            escaped = False
            continue
        if in_double and char == '\\':
            out.append(char)
            escaped = True
            continue
        if char == '"' and not in_single:
            in_double = not in_double
        elif char == "'" and not in_double:
            in_single = not in_single
        if char == '#' and not in_single and not in_double:
            break
        out.append(char)
    return ''.join(out).strip()


def decode_toml_basic(content, multiline=False):
    escapes = {'b': '\b', 't': '\t', 'n': '\n', 'f': '\f', 'r': '\r', '"': '"', '\\': '\\'}
    out = []
    index = 0
    while index < len(content):
        char = content[index]
        if char != '\\':
            out.append(char)
            index += 1
            continue
        index += 1
        if index >= len(content):
            raise ValueError('invalid basic string')
        escaped = content[index]
        if multiline and escaped in ('\n', '\r'):
            if escaped == '\r' and index+1 < len(content) and content[index+1] == '\n':
                index += 1
            index += 1
            while index < len(content) and content[index] in ' \t\r\n':
                index += 1
            continue
        if escaped in escapes:
            out.append(escapes[escaped])
            index += 1
            continue
        if escaped in ('u', 'U'):
            width = 4 if escaped == 'u' else 8
            digits = content[index+1:index+1+width]
            if len(digits) != width or not re.fullmatch(r'[0-9A-Fa-f]+', digits):
                raise ValueError('invalid basic string')
            out.append(chr(int(digits, 16)))
            index += 1+width
            continue
        raise ValueError('invalid basic string')
    return ''.join(out)


def parse_toml_key_part(part):
    part = part.strip()
    if not part:
        raise ValueError('invalid TOML key')
    if len(part) >= 2 and part[0] == '"' and part[-1] == '"':
        return decode_toml_basic(part[1:-1])
    if len(part) >= 2 and part[0] == "'" and part[-1] == "'":
        return part[1:-1]
    if re.fullmatch(r'[A-Za-z0-9_-]+', part):
        return part
    raise ValueError('invalid TOML key')


def split_toml_key(text):
    parts = []
    buf = []
    in_single = False
    in_double = False
    escaped = False
    for char in text:
        if in_double:
            buf.append(char)
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_double = False
            continue
        if in_single:
            buf.append(char)
            if char == "'":
                in_single = False
            continue
        if char == '"':
            in_double = True
            buf.append(char)
        elif char == "'":
            in_single = True
            buf.append(char)
        elif char == '.':
            parts.append(''.join(buf))
            buf = []
        else:
            buf.append(char)
    if in_single or in_double:
        raise ValueError('invalid TOML key')
    parts.append(''.join(buf))
    return [parse_toml_key_part(part) for part in parts]


def parse_toml_scalar(raw):
    if raw == 'true':
        return True
    if raw == 'false':
        return False
    cleaned = raw.replace('_', '')
    if re.fullmatch(r'[+-]?\d(?:_?\d)*', raw):
        return int(cleaned, 10)
    if re.fullmatch(r'[+-]?0x[0-9A-Fa-f](?:_?[0-9A-Fa-f])*', raw):
        return int(cleaned, 0)
    if re.fullmatch(r'[+-]?0o[0-7](?:_?[0-7])*', raw):
        return int(cleaned, 0)
    if re.fullmatch(r'[+-]?0b[01](?:_?[01])*', raw):
        return int(cleaned, 0)
    if re.fullmatch(r'[+-]?(?:inf|nan)', raw):
        return float(cleaned)
    if re.fullmatch(r'[+-]?(?:(?:\d(?:_?\d)*)(?:\.(?:\d(?:_?\d)*)?)?|\.\d(?:_?\d)*)(?:[eE][+-]?\d(?:_?\d)*)?', raw):
        return float(cleaned)
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})?', raw):
        return None
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw):
        return None
    if re.fullmatch(r'\d{2}:\d{2}:\d{2}(?:\.\d+)?', raw):
        return None
    raise ValueError('unsupported TOML value')


def assign_toml_value(root, key_path, value):
    current = root
    for part in key_path[:-1]:
        existing = current.get(part)
        if not isinstance(existing, dict):
            existing = {}
            current[part] = existing
        current = existing
    current[key_path[-1]] = value


class _FallbackTOMLParser:
    def __init__(self, text):
        self.text = text
        self.length = len(text)
        self.pos = 0
        self.root = {}
        self.current = self.root

    def at_end(self):
        return self.pos >= self.length

    def skip_spaces(self):
        while self.pos < self.length and self.text[self.pos] in ' \t':
            self.pos += 1

    def skip_ws_comments(self):
        while self.pos < self.length:
            char = self.text[self.pos]
            if char in ' \t\r\n':
                self.pos += 1
            elif char == '#':
                while self.pos < self.length and self.text[self.pos] not in '\r\n':
                    self.pos += 1
            else:
                break

    def finish_line(self):
        self.skip_spaces()
        if self.pos < self.length and self.text[self.pos] == '#':
            while self.pos < self.length and self.text[self.pos] not in '\r\n':
                self.pos += 1
        if self.pos >= self.length or self.text[self.pos] in '\r\n':
            return
        raise ValueError('invalid TOML line')

    def parse_document(self):
        while True:
            self.skip_ws_comments()
            if self.at_end():
                break
            if self.text[self.pos] == '[':
                self.parse_header()
            else:
                self.parse_keyval()
        return self.root

    def navigate_table(self, names):
        current = self.root
        for name in names:
            if name not in current:
                current[name] = {}
            existing = current[name]
            if isinstance(existing, list):
                if not existing or not isinstance(existing[-1], dict):
                    raise ValueError('invalid TOML table')
                current = existing[-1]
            elif isinstance(existing, dict):
                current = existing
            else:
                raise ValueError('invalid TOML table')
        return current

    def add_array_table(self, names):
        parent = self.navigate_table(names[:-1]) if len(names) > 1 else self.root
        name = names[-1]
        if name not in parent:
            parent[name] = []
        items = parent[name]
        if not isinstance(items, list):
            raise ValueError('invalid TOML table')
        item = {}
        items.append(item)
        return item

    def parse_header(self):
        array_table = False
        self.pos += 1
        if self.pos < self.length and self.text[self.pos] == '[':
            array_table = True
            self.pos += 1
        start = self.pos
        in_single = False
        in_double = False
        escaped = False
        while self.pos < self.length:
            char = self.text[self.pos]
            if in_double:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == '"':
                    in_double = False
            elif in_single:
                if char == "'":
                    in_single = False
            else:
                if char in '\r\n':
                    raise ValueError('invalid TOML table')
                if char == '"':
                    in_double = True
                elif char == "'":
                    in_single = True
                elif char == ']':
                    break
            self.pos += 1
        if self.pos >= self.length or in_single or in_double:
            raise ValueError('invalid TOML table')
        inner = self.text[start:self.pos].strip()
        if array_table:
            if self.pos+1 >= self.length or self.text[self.pos+1] != ']':
                raise ValueError('invalid TOML table')
            self.pos += 2
        else:
            self.pos += 1
        names = split_toml_key(inner)
        self.finish_line()
        self.current = self.add_array_table(names) if array_table else self.navigate_table(names)

    def scan_key(self):
        start = self.pos
        in_single = False
        in_double = False
        escaped = False
        while self.pos < self.length:
            char = self.text[self.pos]
            if in_double:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == '"':
                    in_double = False
            elif in_single:
                if char == "'":
                    in_single = False
            else:
                if char == '=':
                    key_text = self.text[start:self.pos]
                    self.pos += 1
                    return split_toml_key(key_text)
                if char in '\r\n,}':
                    raise ValueError('invalid TOML key')
                if char == '"':
                    in_double = True
                elif char == "'":
                    in_single = True
            self.pos += 1
        raise ValueError('invalid TOML key')

    def parse_keyval(self):
        names = self.scan_key()
        self.skip_spaces()
        value = self.parse_value()
        assign_toml_value(self.current, names, value)
        self.finish_line()

    def parse_value(self):
        if self.at_end():
            raise ValueError('unsupported TOML value')
        if self.text.startswith('"""', self.pos):
            return self.parse_multiline_string('"""', True)
        if self.text.startswith("'''", self.pos):
            return self.parse_multiline_string("'''", False)
        char = self.text[self.pos]
        if char == '"':
            return self.parse_basic_string()
        if char == "'":
            return self.parse_literal_string()
        if char == '[':
            return self.parse_array()
        if char == '{':
            return self.parse_inline_table()
        return self.parse_scalar()

    def parse_basic_string(self):
        self.pos += 1
        start = self.pos
        index = self.pos
        while index < self.length:
            char = self.text[index]
            if char in '\r\n':
                raise ValueError('invalid basic string')
            if char == '\\':
                index += 2
                continue
            if char == '"':
                raw = self.text[start:index]
                self.pos = index+1
                return decode_toml_basic(raw)
            index += 1
        raise ValueError('invalid basic string')

    def parse_literal_string(self):
        self.pos += 1
        start = self.pos
        index = self.pos
        while index < self.length:
            char = self.text[index]
            if char in '\r\n':
                raise ValueError('invalid literal string')
            if char == "'":
                raw = self.text[start:index]
                self.pos = index+1
                return raw
            index += 1
        raise ValueError('invalid literal string')

    def parse_multiline_string(self, delimiter, basic):
        self.pos += 3
        start = self.pos
        index = self.pos
        while index < self.length:
            if self.text.startswith(delimiter, index):
                raw = self.text[start:index]
                self.pos = index+3
                if raw.startswith('\r\n'):
                    raw = raw[2:]
                elif raw.startswith('\n') or raw.startswith('\r'):
                    raw = raw[1:]
                return decode_toml_basic(raw, multiline=True) if basic else raw
            if basic and self.text[index] == '\\':
                index += 2
            else:
                index += 1
        raise ValueError('invalid multiline string')

    def parse_array(self):
        self.pos += 1
        values = []
        while True:
            self.skip_ws_comments()
            if self.at_end():
                raise ValueError('invalid TOML array')
            if self.text[self.pos] == ']':
                self.pos += 1
                return values
            values.append(self.parse_value())
            self.skip_ws_comments()
            if self.at_end():
                raise ValueError('invalid TOML array')
            if self.text[self.pos] == ',':
                self.pos += 1
                continue
            if self.text[self.pos] == ']':
                self.pos += 1
                return values
            raise ValueError('invalid TOML array')

    def parse_inline_table(self):
        self.pos += 1
        table = {}
        while True:
            self.skip_ws_comments()
            if self.at_end():
                raise ValueError('invalid TOML inline table')
            if self.text[self.pos] == '}':
                self.pos += 1
                return table
            names = self.scan_key()
            self.skip_ws_comments()
            value = self.parse_value()
            assign_toml_value(table, names, value)
            self.skip_ws_comments()
            if self.at_end():
                raise ValueError('invalid TOML inline table')
            if self.text[self.pos] == ',':
                self.pos += 1
                continue
            if self.text[self.pos] == '}':
                self.pos += 1
                return table
            raise ValueError('invalid TOML inline table')

    def parse_scalar(self):
        start = self.pos
        while self.pos < self.length and self.text[self.pos] not in ',]}#\r\n':
            self.pos += 1
        raw = self.text[start:self.pos].strip()
        if not raw:
            raise ValueError('unsupported TOML value')
        return parse_toml_scalar(raw)


def parse_toml_value(raw):
    parser = _FallbackTOMLParser(raw)
    parser.skip_ws_comments()
    value = parser.parse_value()
    parser.skip_ws_comments()
    if not parser.at_end():
        raise ValueError('unsupported TOML value')
    return value


def parse_toml_fallback(text):
    if not isinstance(text, str):
        raise ValueError('invalid TOML document')
    return _FallbackTOMLParser(text).parse_document()


def find_toml_key(data, wanted):
    if isinstance(data, list):
        for item in data:
            found = find_toml_key(item, wanted)
            if found:
                return found
        return None
    if not isinstance(data, dict):
        return None
    value = data.get(wanted)
    if isinstance(value, str) and value:
        return value
    for child in data.values():
        if isinstance(child, (dict, list)):
            found = find_toml_key(child, wanted)
            if found:
                return found
    return None


def read_devin_key(path=None):
    if path is not None:
        credential_path = Path(path)
    else:
        configured = os.environ.get('DEVIN_CREDENTIALS')
        credential_path = Path(configured) if configured else Path.home()/'.local/share/devin/credentials.toml'
    try:
        if not credential_path.is_file():
            raise OSError('missing credentials')
        text = credential_path.read_text(encoding='utf-8')
        if len(text) > 262144:
            raise ValueError('credentials too large')
        data = tomllib.loads(text) if tomllib is not None else parse_toml_fallback(text)
        key = find_toml_key(data, 'windsurf_api_key')
        if not isinstance(key, str) or not key:
            raise ValueError('missing key')
        return key
    except Exception:
        raise QuotaError('未链接：未找到 Devin 凭证', unlinked=True) from None


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def clean_account_value(value, secret=None):
    if not isinstance(value, str) or not value:
        return None
    if isinstance(secret, str) and secret and secret in value:
        return None
    return value


def clamp_percent(value):
    return round(max(0.0, min(100.0, float(value))), 2)


def parse_devin(data, secret=None):
    if not isinstance(data, dict):
        raise QuotaError('Devin 额度响应无效', unlinked=True)
    root = data.get('userStatus') if isinstance(data.get('userStatus'), dict) else data
    account = None
    for key in ('email', 'name'):
        account = clean_account_value(root.get(key), secret)
        if account:
            break
    plan_status = root.get('planStatus') if isinstance(root.get('planStatus'), dict) else {}
    plan_info = root.get('planInfo') if isinstance(root.get('planInfo'), dict) else (
        plan_status.get('planInfo') if isinstance(plan_status.get('planInfo'), dict) else {})
    resets_at = reset_time(plan_status.get('planEnd'))
    windows = []

    def direct_percent(names):
        for name in names:
            for source in (plan_status, root):
                value = parse_number(source.get(name))
                if value is not None:
                    return value
        return None

    five_hour = direct_percent(('fiveHourQuotaRemainingPercent', 'fiveHourQuotaRemainingPercentage',
                                'dailyQuotaRemainingPercent', 'dailyQuotaRemainingPercentage'))
    if five_hour is not None:
        windows.append({'bucket': 'Devin', 'window': 'five_hour', 'remaining': clamp_percent(five_hour), 'resets_at': resets_at})
    weekly = direct_percent(('weeklyQuotaRemainingPercent', 'weeklyQuotaRemainingPercentage'))
    if weekly is not None:
        windows.append({'bucket': 'Devin', 'window': 'weekly', 'remaining': clamp_percent(weekly), 'resets_at': resets_at})

    total = parse_number(plan_status.get('availablePromptCredits'))
    if total is None or total <= 0:
        total = parse_number(plan_info.get('monthlyPromptCredits'))
    if total is not None and total > 0:
        used = parse_number(plan_status.get('usedPromptCredits'))
        if used is None:
            used = 0.0
        windows.append({'bucket': 'Prompt Credits', 'window': 'monthly',
                        'remaining': round(max(0.0, min(100.0, (total-used)/total*100.0)), 2),
                        'resets_at': resets_at})
    flex_total = parse_number(plan_status.get('availableFlexCredits'))
    if flex_total is not None and flex_total > 0:
        flex_used = parse_number(plan_status.get('usedFlexCredits'))
        if flex_used is None:
            flex_used = 0.0
        windows.append({'bucket': 'Flex Credits', 'window': 'monthly',
                        'remaining': round(max(0.0, min(100.0, (flex_total-flex_used)/flex_total*100.0)), 2),
                        'resets_at': resets_at})
    flow_total = parse_number(plan_status.get('availableFlowCredits'))
    if flow_total is None or flow_total <= 0:
        flow_total = parse_number(plan_info.get('monthlyFlowCredits'))
    if flow_total is not None and flow_total > 0:
        flow_used = parse_number(plan_status.get('usedFlowCredits'))
        if flow_used is None:
            flow_used = 0.0
        windows.append({'bucket': 'Flow Credits', 'window': 'monthly',
                        'remaining': round(max(0.0, min(100.0, (flow_total-flow_used)/flow_total*100.0)), 2),
                        'resets_at': resets_at})
    if not has_numeric_quota(windows):
        raise QuotaError('未获取到 Devin 具体额度数字', unlinked=True)
    return {'account': account, 'windows': windows}


def retry_after_seconds(exc):
    try:
        delay = max(60, float(exc.headers.get('Retry-After', 60)))
    except (ValueError, TypeError):
        delay = 60
    if not math.isfinite(delay):
        delay = 60
    return min(delay, 86400)


def read_devin(credentials_path=None, endpoint=None, timeout=15):
    key = read_devin_key(credentials_path)
    url = endpoint or os.environ.get('DEVIN_QUOTA_URL') or 'https://server.codeium.com/exa.seat_management_pb.SeatManagementService/GetUserStatus'
    body = {'metadata': {'apiKey': key, 'ideName': 'devin-cli', 'ideVersion': '1.0.0',
                         'extensionName': 'devin-cli', 'extensionVersion': '1.0.0'}}
    try:
        payload = json.dumps(body).encode('utf-8')
        req = urllib.request.Request(url, data=payload, headers={
            'Content-Type': 'application/json', 'Connect-Protocol-Version': '1', 'Accept': 'application/json'})
        with _open_quota_http(req, timeout=min(timeout, 10, READ_TIMEOUT), connect_timeout=3.5) as response:
            raw = response.read(262145)
        if len(raw) > 262144:
            raise QuotaError('Devin 额度响应超出预期')
        return parse_devin(json.loads(raw), secret=key)
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 401, 403):
            raise QuotaError('未链接：Devin 凭证无效或已过期', unlinked=True) from None
        if exc.code == 429:
            raise QuotaError('Devin 额度查询受限，正在等待重试', retry_after_seconds(exc)) from None
        raise QuotaError('Devin 额度接口不可用（HTTP %s）' % exc.code) from None
    except QuotaError:
        raise
    except (urllib.error.URLError, OSError, ValueError):
        raise QuotaError('Devin 额度读取失败；请检查登录与网络后刷新') from None


def parse_kiro_usage(data, secret=None):
    if not isinstance(data, dict):
        raise QuotaError('Kiro 额度响应无效', unlinked=True)
    user_info = data.get('userInfo') if isinstance(data.get('userInfo'), dict) else {}
    account = None
    for key in ('email', 'userId'):
        account = clean_account_value(user_info.get(key), secret)
        if account:
            break
    default_reset = reset_time(data.get('nextDateReset'))
    windows = []
    breakdown = data.get('usageBreakdownList')
    if isinstance(breakdown, list):
        for item in breakdown:
            if not isinstance(item, dict):
                continue
            bucket = str(item.get('displayName') or item.get('resourceType') or 'Kiro')[:100]
            limit = item.get('usageLimitWithPrecision')
            if limit is None:
                limit = item.get('usageLimit')
            used = item.get('currentUsageWithPrecision')
            if used is None:
                used = item.get('currentUsage', 0)
            item_reset = reset_time(item.get('nextDateReset')) or default_reset
            if finite_number(limit) and limit > 0:
                used_val = used if finite_number(used) else 0.0
                remaining = round(max(0.0, min(100.0, (limit-used_val)/limit*100.0)), 2)
                windows.append({'bucket': bucket, 'window': 'monthly', 'remaining': remaining, 'resets_at': item_reset})
            bonuses = item.get('bonuses')
            if isinstance(bonuses, list):
                for bonus in bonuses:
                    if not isinstance(bonus, dict) or str(bonus.get('status') or '').upper() != 'ACTIVE':
                        continue
                    bonus_limit = bonus.get('usageLimitWithPrecision')
                    if bonus_limit is None:
                        bonus_limit = bonus.get('usageLimit')
                    bonus_used = bonus.get('currentUsageWithPrecision')
                    if bonus_used is None:
                        bonus_used = bonus.get('currentUsage', 0)
                    if finite_number(bonus_limit) and bonus_limit > 0:
                        bonus_used_val = bonus_used if finite_number(bonus_used) else 0.0
                        bonus_remaining = round(max(0.0, min(100.0, (bonus_limit-bonus_used_val)/bonus_limit*100.0)), 2)
                        bonus_bucket = str(bonus.get('displayName') or bonus.get('bonusCode') or (bucket+' Bonus'))[:100]
                        bonus_reset = reset_time(bonus.get('expiresAt')) or item_reset
                        windows.append({'bucket': bonus_bucket, 'window': 'monthly', 'remaining': bonus_remaining,
                                        'resets_at': bonus_reset})
    if not has_numeric_quota(windows):
        raise QuotaError('未获取到 Kiro 具体额度数字', unlinked=True)
    return {'account': account, 'windows': windows}


def executable_file(path):
    return bool(path) and Path(path).is_file() and os.access(str(path), os.X_OK)


def kiro_command(binary=None):
    if binary is not None:
        return str(binary) if executable_file(binary) else None
    configured = os.environ.get('QUOTAGUARD_KIRO')
    if executable_file(configured):
        return configured
    candidate = Path.home() / '.local/bin/kiro-cli'
    if executable_file(candidate):
        return str(candidate)
    executable = shutil.which('kiro-cli')
    if executable:
        return executable
    bundled = str(Path.home() / '.local' / 'bin' / 'kiro-cli')
    if executable_file(bundled):
        return bundled
    return None


def read_kiro_token(db_file):
    quoted = urllib.parse.quote(str(db_file), safe='/')
    connection = None
    try:
        connection = sqlite3.connect('file:'+quoted+'?mode=ro', uri=True, timeout=2)
        rows = connection.execute('SELECT key, value FROM auth_kv').fetchall()
    except (OSError, sqlite3.Error):
        raise QuotaError('未链接：未找到 Kiro 登录凭证或无非交互额度接口', unlinked=True) from None
    finally:
        if connection is not None:
            try:
                connection.close()
            except sqlite3.Error:
                pass
    by_key = {}
    ordered = []
    for key, value in rows:
        key_text = key if isinstance(key, str) else str(key)
        by_key.setdefault(key_text, value)
    for wanted in ('kirocli:odic:token', 'kirocli:social:token', 'kirocli:external-idp:token'):
        if wanted in by_key:
            ordered.append((wanted, by_key[wanted]))
    for key, value in rows:
        key_text = key if isinstance(key, str) else str(key)
        if 'token' in key_text.lower() and key_text not in {item[0] for item in ordered}:
            ordered.append((key_text, value))
    for _, value in ordered:
        try:
            if isinstance(value, bytes):
                value = value.decode('utf-8')
            payload = json.loads(value)
        except (TypeError, ValueError, UnicodeDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        token = payload.get('access_token') or payload.get('accessToken')
        if not isinstance(token, str) or not token:
            continue
        region = payload.get('region')
        if not isinstance(region, str) or not re.fullmatch(r'[a-z0-9-]+', region):
            region = 'us-east-1'
        profile_arn = payload.get('profile_arn') or payload.get('profileArn')
        if not isinstance(profile_arn, str) or not profile_arn:
            profile_arn = None
        return token, region, profile_arn
    raise QuotaError('未链接：未找到 Kiro 登录凭证或无非交互额度接口', unlinked=True)


def read_kiro(binary=None, db_path=None, endpoint=None, timeout=15):
    command = kiro_command(binary)
    if db_path is not None:
        db_file = Path(db_path)
    else:
        configured = os.environ.get('KIRO_STATE_DB')
        db_file = Path(configured) if configured else Path.home()/'Library/Application Support/kiro-cli/data.sqlite3'
    db_exists = db_file.is_file()
    if command is None and not db_exists:
        raise QuotaError('未链接：未找到 kiro-cli', unlinked=True)
    if not db_exists:
        raise QuotaError('未链接：未找到 Kiro 登录凭证或无非交互额度接口', unlinked=True)
    token, region, profile_arn = read_kiro_token(db_file)
    if endpoint:
        url = endpoint
    else:
        url = 'https://q.%s.amazonaws.com/getUsageLimits?origin=AI_EDITOR&resourceType=AGENTIC_REQUEST' % region
    if profile_arn and 'profileArn=' not in url:
        url += ('&' if '?' in url else '?')+urllib.parse.urlencode({'profileArn': profile_arn})
    try:
        req = urllib.request.Request(url, headers={'Authorization': 'Bearer '+token, 'Accept': 'application/json'})
        with _open_quota_http(req, timeout=min(timeout, 10, READ_TIMEOUT), connect_timeout=3.5) as response:
            raw = response.read(262145)
        if len(raw) > 262144:
            raise QuotaError('Kiro 额度响应超出预期')
        return parse_kiro_usage(json.loads(raw), secret=token)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise QuotaError('未链接：Kiro 登录已过期', unlinked=True) from None
        if exc.code == 429:
            raise QuotaError('Kiro 额度查询受限，正在等待重试', retry_after_seconds(exc)) from None
        raise QuotaError('Kiro 额度接口不可用（HTTP %s）' % exc.code) from None
    except QuotaError:
        raise
    except (urllib.error.URLError, OSError, ValueError):
        raise QuotaError('Kiro 额度读取失败；请检查登录与网络后刷新') from None


CONSOLE_APP = Path('/Applications/Context Gate 控制台.app/Contents/MacOS/ContextGateConsole')


def post_notice(platform):
    # Only fixed strings; no credentials, process names or browser text in AppleScript.
    scripts = {
        'codex': 'display notification "Codex订阅额度已达到提醒门槛，请查看控制台。" with title "订阅额度提醒"',
        'claude': 'display notification "Claude订阅额度已达到提醒门槛，请查看控制台。" with title "订阅额度提醒"',
        'agy-a': 'display notification "agy-A订阅额度已达到提醒门槛，请查看控制台。" with title "订阅额度提醒"',
        'agy-b': 'display notification "agy-B订阅额度已达到提醒门槛，请查看控制台。" with title "订阅额度提醒"',
        'agy-c': 'display notification "agy-C订阅额度已达到提醒门槛，请查看控制台。" with title "订阅额度提醒"',
        'agy-d': 'display notification "agy-D订阅额度已达到提醒门槛，请查看控制台。" with title "订阅额度提醒"',
        'devin': 'display notification "Devin订阅额度已达到提醒门槛，请查看控制台。" with title "订阅额度提醒"',
        'kiro': 'display notification "Kiro订阅额度已达到提醒门槛，请查看控制台。" with title "订阅额度提醒"',
    }
    if platform not in scripts: return False
    # The resident console app posts the alert under its own name (and falls back itself when not yet
    # authorized). A non-zero exit means no resident instance took it, so use AppleScript here.
    try:
        if CONSOLE_APP.is_file() and subprocess.run([str(CONSOLE_APP), '--notify', platform], stdout=subprocess.DEVNULL,
                                                    stderr=subprocess.DEVNULL, timeout=5).returncode == 0: return True
    except (OSError, subprocess.SubprocessError): pass
    try:
        return subprocess.run(['/usr/bin/osascript', '-e', scripts[platform]], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError): return False


notify_native = post_notice  # default notifier; test runners replace this name, never post_notice


def read_claude_account():
    """Current Claude Code account label (email preferred); None when unknown."""
    path = Path.home() / '.claude.json'
    stamp = _cached_file_stamp(path)
    if stamp is None:
        return None
    key = ('claude', str(path))
    with _ACCOUNT_CACHE_LOCK:
        hit = _ACCOUNT_FILE_CACHE.get(key)
        if hit is not None and hit[0] == stamp:
            return hit[1]
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    oauth = data.get('oauthAccount') if isinstance(data.get('oauthAccount'), dict) else {}
    val = None
    for k in ('emailAddress', 'email'):
        value = oauth.get(k)
        if isinstance(value, str) and '@' in value:
            val = value
            break
    if val is None:
        user = data.get('userID')
        val = str(user) if isinstance(user, (str, int)) and user else None
    with _ACCOUNT_CACHE_LOCK:
        _ACCOUNT_FILE_CACHE[key] = (stamp, val)
    return val


def read_codex_account():
    """Current Codex CLI account label from the local auth file; never a token value."""
    auth_home = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))).expanduser()
    path = auth_home / 'auth.json'
    stamp = _cached_file_stamp(path)
    if stamp is None:
        return None
    key = ('codex', str(path))
    with _ACCOUNT_CACHE_LOCK:
        hit = _ACCOUNT_FILE_CACHE.get(key)
        if hit is not None and hit[0] == stamp:
            return hit[1]
    try:
        tokens = json.loads(path.read_text()).get('tokens')
    except (OSError, ValueError):
        return None
    if not isinstance(tokens, dict):
        with _ACCOUNT_CACHE_LOCK:
            _ACCOUNT_FILE_CACHE[key] = (stamp, None)
        return None
    val = None
    id_token = tokens.get('id_token')
    if isinstance(id_token, str) and id_token.count('.') >= 2:
        try:
            payload = id_token.split('.')[1]
            payload += '=' * (-len(payload) % 4)
            claims = json.loads(base64.urlsafe_b64decode(payload))
            for k in ('email', 'preferred_username'):
                value = claims.get(k)
                if isinstance(value, str) and value:
                    val = value
                    break
        except ValueError:
            pass
    if val is None:
        for k in ('account_id', 'email'):
            value = tokens.get(k)
            if isinstance(value, str) and value:
                val = value
                break
    with _ACCOUNT_CACHE_LOCK:
        _ACCOUNT_FILE_CACHE[key] = (stamp, val)
    return val


def claude_login_osascript():
    # Fixed script: no user input is ever interpolated; the CLI owns the login.
    script = 'tell application "Terminal"\nactivate\ndo script "claude /login"\nend tell'
    return subprocess.run(['/usr/bin/osascript', '-e', script],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5).returncode == 0


def local_midnight(clock):
    now = datetime.datetime.fromtimestamp(clock())
    return now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def prices_rules(state_dir):
    """Billing-page price rules (prices.py) in the console's persisted cost
    mode; None-priced models contribute no money."""
    import prices
    return prices.load_rules(state_dir, prices.load_mode(state_dir))


def notice_window_key(w):
    # An exhausted quota is one ongoing state; reset metadata is not a recovery.
    return (w['bucket'], w['window'], 'zero' if w['remaining'] == 0 else w['resets_at'])


class Quotas:
    """One quota reader and one serialized action worker; no AI or task dispatch."""
    def __init__(self, state_dir, readers=None, clock=time.time, stop_handler=None, notifier=None,
                 ledger=None, account_readers=None, login_runner=None, rules_loader=None, protection=None,
                 read_timeout=READ_TIMEOUT):
        self.path = Path(state_dir)/'quota-settings.json'
        self.read_timeout = read_timeout
        self.readers = dict(readers) if readers is not None else {
            'codex': read_codex,
            'claude': read_claude,
            'agy-a': lambda: read_agy('a'),
            'agy-b': lambda: read_agy('b'),
            'agy-c': lambda: read_agy('c'),
            'agy-d': lambda: read_agy('d'),
            'devin': read_devin,
            'kiro': read_kiro,
        }
        self.clock = clock
        self.stop_handler = stop_handler
        # Owned-pause protection (console_quota_stop.Protection). None keeps the legacy stop_handler path.
        self.protection = protection
        self.notifier = notifier or notify_native
        self.ledger = Path(ledger) if ledger else Path(state_dir)/'tokens.sqlite3'
        self.state_dir = Path(state_dir)
        self.account_readers = dict(account_readers) if account_readers is not None else {'codex': read_codex_account, 'claude': read_claude_account}
        self.login_runner = login_runner or claude_login_osascript
        self.rules_loader = rules_loader or (lambda: prices_rules(self.state_dir))
        self._custom_rules_loader = rules_loader is not None
        self.usage_cache = {}
        self._history_cache = None  # (stamp, by_plat, by_plat_ts, by_plat_mono, total_lines)
        self._usage_ledger_cache = {}
        self._usage_log_cache = {}
        self._rules_cache = None
        self._usage_sync_cache = None  # (stamp, parsed_dict)
        self.claude_login_at = 0
        self.lock = threading.RLock(); self.wake = threading.Event(); self.closed = threading.Event()
        self._inflight = set()
        self._refresh_threads = set()
        self.prefs = {p: dict(DEFAULT) for p in PLATFORMS}
        try: self.prefs = self.validate(json.loads(self.path.read_text()))
        except (OSError, ValueError): pass
        self.states = {p: {'windows': [], 'status': 'not_checked', 'error': '', 'checked_at': None,
                           'updated_at': None, 'next_at': None, 'failures': 0, 'refreshing': False, 'stop_result': None, 'notification_sent': None, 'stop_attempted_at': None, 'account': None, 'read_duration_ms': None} for p in PLATFORMS}
        self.pending = set()
        self.account_epochs = {p: 0 for p in PLATFORMS}
        self.stop_seen = {p: set() for p in PLATFORMS}
        self.notify_seen = {p: set() for p in PLATFORMS}
        self.thread = None
        self.action_thread = None
        self.action_wake = threading.Event()
        self.actions = {}  # at most one queued action per platform
        self.action_lock = threading.Lock()  # pause/reconcile never overlap; Protection is called outside self.lock
        self.notice_path = Path(state_dir)/'quota-notices.json'
        self.cooldown_path = Path(state_dir)/'quota-cooldown.json'
        self._restore_notices()
        self._restore_recent()
        self._restore_cooldown()

    def _restore_notices(self):
        try:
            data = json.loads(self.notice_path.read_text())
            if not isinstance(data, dict) or data.get('version') != 1: return
            for p in PLATFORMS:
                self.notify_seen[p] = {tuple(k) for k in data.get(p, []) if isinstance(k, list) and len(k) == 4
                                       and isinstance(k[0], (str, type(None))) and all(isinstance(v, (str, int, float, type(None))) for v in k)}
        except (OSError, ValueError, TypeError): pass

    def _save_notices(self):
        """Caller holds self.lock. Persist only notification dedupe, never stop retries."""
        try:
            self.notice_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            temporary = self.notice_path.with_suffix('.tmp')
            fd = os.open(temporary, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
            with os.fdopen(fd, 'w') as stream:
                os.fchmod(stream.fileno(), 0o600)
                json.dump(dict(version=1, **{p: list(self.notify_seen[p]) for p in PLATFORMS}), stream)
            os.replace(temporary, self.notice_path)
        except OSError: pass

    def _restore_recent(self):
        """Restart continuity: a backend restart used to blank cards back to
        未检查 until the next read; with auto-checks off that meant forever. Reuse
        the newest history snapshot when it is fresh. Display only:
        checked_at stays unset, so the page keeps saying when the last real check
        happened, resume evaluation keeps demanding a real post-restart check, and
        the first real refresh still re-decides alerts and stops."""
        for p in PLATFORMS:
            try:
                needs_account = self._has_account_reader(p)
                for entry in reversed(self._history_windows(p)):
                    ts = entry.get('ts')
                    if not isinstance(ts, (int, float)) or self.clock()-ts > 3600: break
                    account = entry.get('account'); windows = entry.get('windows')
                    if (account or not needs_account) and isinstance(windows, list) and windows and all(
                            isinstance(w, dict) and w.get('window') in ('five_hour', 'weekly', 'monthly') and 'remaining' in w
                            for w in windows):
                        self.states[p].update(windows=windows, status='ok', updated_at=ts, account=account)
                        break
            except Exception:
                pass

    def _restore_cooldown(self):
        """Only a failed last read keeps its 429 backoff across restarts; success restarts still read at once."""
        try:
            data = json.loads(self.cooldown_path.read_text())
            if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('platforms'), dict): return
            now = self.clock()
            for p in PLATFORMS:
                try:
                    entry = data['platforms'].get(p)
                    if not isinstance(entry, dict): continue
                    account, next_at, failures = entry.get('account'), entry.get('next_at'), entry.get('failures')
                    if not isinstance(account, str) or not account or account != self._account(p): continue
                    if type(next_at) not in (int, float) or not math.isfinite(next_at) or not now < next_at <= now+1800: continue
                    if type(failures) is not int or not 1 <= failures <= 64: continue
                    error = entry.get('error')
                    error = error[:200] if isinstance(error, str) and error else '额度读取失败，请稍后重试'
                    retry_at = entry.get('retry_at')
                    retry_at = retry_at if type(retry_at) in (int, float) and math.isfinite(retry_at) else now
                    self.states[p].update(account=account, status='error', error=error, failures=failures, next_at=next_at,
                                          retry_at=min(max(retry_at, now), now+60))
                except Exception: continue
        except Exception: pass

    def _save_cooldown(self):
        """Caller holds self.lock. Persist backoff only for platforms whose last read failed."""
        try:
            platforms = {}
            for p in PLATFORMS:
                state = self.states[p]
                account, next_at = state.get('account'), state.get('next_at')
                if state['status'] != 'error' or not isinstance(account, str) or not account or type(next_at) not in (int, float): continue
                platforms[p] = dict(account=account, next_at=next_at, retry_at=state.get('retry_at'), failures=state['failures'], error=str(state['error'])[:200])
            self.cooldown_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            temporary = self.cooldown_path.with_suffix('.tmp')
            fd = os.open(temporary, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
            with os.fdopen(fd, 'w') as stream:
                os.fchmod(stream.fileno(), 0o600)
                json.dump(dict(version=1, platforms=platforms), stream)
            os.replace(temporary, self.cooldown_path)
        except Exception: pass

    @staticmethod
    def validate(data):
        if (not isinstance(data, dict) or not set(data).issubset(set(PLATFORMS))
                or not {'codex', 'claude'}.issubset(set(data))):
            raise ValueError('请提供有效平台额度设置')
        out = {}
        for platform in PLATFORMS:
            if platform not in data:
                out[platform] = dict(DEFAULT)
                continue
            prefs = data[platform]
            if not isinstance(prefs, dict): raise ValueError('额度设置字段无效')
            prefs = dict(prefs); prefs.setdefault('resume_paused', False)  # old clients omit it: off (D13)
            if set(prefs) != set(DEFAULT): raise ValueError('额度设置字段无效')
            if type(prefs['enabled']) is not bool or type(prefs['interval']) is not int or prefs['interval'] not in INTERVALS: raise ValueError('额度检查间隔无效')
            for key in ('five_hour_threshold', 'weekly_threshold'):
                if type(prefs[key]) not in (int, float) or not math.isfinite(prefs[key]) or not 1 <= prefs[key] <= 100: raise ValueError('提醒门槛须为1至100的剩余百分比')
            if type(prefs['notify']) is not bool or type(prefs['stop_all']) is not bool or type(prefs['resume_paused']) is not bool: raise ValueError('额度开关须为布尔值')
            if prefs['resume_paused'] and not (prefs['enabled'] and prefs['stop_all']): raise ValueError('额度恢复后自动继续需同时开启自动检查与报警后停止')
            prefs['interval'] = max(prefs['interval'], MIN_INTERVAL.get(platform, 0))
            out[platform] = dict(prefs)
        return out

    def settings(self, body=None):
        revoked = []
        with self.lock:
            if body is not None:
                prefs = self.validate(body)
                self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                temporary = self.path.with_suffix('.tmp')
                fd = os.open(temporary, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
                with os.fdopen(fd, 'w') as stream:
                    os.fchmod(stream.fileno(), 0o600); json.dump(prefs, stream)
                os.replace(temporary, self.path)
                # Turning auto-continue off (or its dependencies off, which validate forces through this path) revokes owned pauses (D8).
                revoked = [p for p in PLATFORMS if self.prefs[p]['resume_paused'] and not prefs[p]['resume_paused']]
                self.prefs = prefs
                for p in PLATFORMS:
                    if prefs[p]['enabled']: self.states[p]['next_at'] = max(self.clock(), self.states[p].get('retry_at', 0))
                    if not prefs[p]['stop_all']: self.stop_seen[p].clear()
                    if not prefs[p]['notify']: self.notify_seen[p].clear()
                self._save_notices()
                self.wake.set()
            current = copy.deepcopy(self.prefs)
        # Protection takes its own locks; never call it while holding self.lock (D10).
        if revoked and self.protection is not None:
            try: self.protection.revoke(revoked)
            except Exception: pass
        return current

    def _observe_account(self, platform):
        """Caller holds self.lock; account switches do not inherit old cooldowns."""
        if not self._has_account_reader(platform):
            return
        current = self._account(platform)
        state = self.states[platform]
        if current == state['account']: return
        self.account_epochs[platform] += 1
        state.update(account=current, windows=[], status='not_checked', error='',
                     checked_at=None, updated_at=None, failures=0, retry_at=0,
                     stop_result=None, stop_attempted_at=None, notification_sent=None,
                     next_at=self.clock() if self.prefs[platform]['enabled'] else None)
        self.usage_cache.clear()
        self.stop_seen[platform].clear()
        self.actions.pop(platform, None)
        self._save_cooldown()  # drop the old account's backoff from disk right away
        if self.prefs[platform]['enabled']: self.wake.set()

    def snapshot(self):
        with self.lock:
            for p in PLATFORMS:
                self._observe_account(p)
            platforms = copy.deepcopy(self.states)
            raw_states = copy.deepcopy(self.states); prefs_copy = copy.deepcopy(self.prefs)
            for p, state in platforms.items():
                state['settings'] = dict(self.prefs[p])
                state['alerts'] = [w['window'] for w in state['windows'] if state['status']=='ok' and w['remaining'] is not None and
                                   w['remaining'] <= self._threshold_for(p, w['window'])]
                for w in state['windows']:
                    w['usage'] = self._window_usage(p, w, state['account'])
                linked = bool(state['status'] == 'ok' and has_numeric_quota(state['windows']))
                state['linked'] = linked
                state['unlinked_reason'] = '' if linked else (
                    state['error'] or ('尚未检查' if state['status'] == 'not_checked' else '未获取到具体额度数字'))
        # Read-only journal summary, outside self.lock (D9/D10).
        summary = self._protection_summary(raw_states, prefs_copy)
        for p, state in platforms.items(): state['protection'] = summary[p]
        return {'platforms': platforms, 'intervals': list(INTERVALS), 'usage_sync': self._usage_sync()}

    def _usage_sync(self):
        """Read importer metadata only; never run/import or infer completion from file mtime."""
        path = self.state_dir/'usage-import-status.json'
        stamp = self._file_stamp(path)
        if stamp is None:
            self._usage_sync_cache = None
            return {}
        cached = self._usage_sync_cache
        if cached is not None and cached[0] == stamp:
            return dict(cached[1])
        try:
            if stamp[2] > 4096: return {}
            data = json.loads(path.read_text())
            if not isinstance(data, dict): return {}
            out = {}
            for key in ('last_started', 'last_completed', 'next_due'):
                value = data.get(key)
                if key not in data: continue
                if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or value < 0): return {}
                out[key] = value
            for key in ('imported', 'skipped'):
                if key not in data: continue
                value = data[key]
                if value is not None and (type(value) is not int or value < 0): return {}
                out[key] = value
            if 'error' in data:
                if data['error'] not in (None, 'database_busy', 'database_error', 'io_error', 'import_error'): return {}
                out['error'] = data['error']
            self._usage_sync_cache = (stamp, out)
            return dict(out)
        except (OSError, ValueError, TypeError, OverflowError): return {}

    def _protection_summary(self, states, prefs):
        idle = {p: {'status': 'idle', 'paused_count': 0, 'resumed_count': 0, 'attention_count': 0, 'blocked_by': [], 'external_resume_supported': False} for p in PLATFORMS}
        if self.protection is None: return idle
        try:
            result = self.protection.snapshot(states, prefs)
        except Exception:
            return {p: dict(idle[p], status='attention', attention_count=1) for p in PLATFORMS}
        merged = dict(idle)
        if isinstance(result, dict):
            merged.update(result)
        return merged

    def _pause_payload(self, platform):
        """Blockers of this platform's low windows; caller holds self.lock."""
        state = self.states[platform]
        blockers = [{'platform': platform, 'account': state['account'], 'bucket': w['bucket'], 'window': w['window'],
                     'threshold': self._threshold_for(platform, w['window']), 'reset': w['resets_at'], 'observed_at': state['updated_at']}
                    for w in state['windows'] if w['remaining'] is not None and w['remaining'] <= self._threshold_for(platform, w['window'])]
        return {'platform': platform, 'blockers': blockers, 'accounts': {p: self.states[p]['account'] for p in PLATFORMS},
                'auto_resume': bool(self.prefs[platform]['resume_paused'])}

    def _reconcile_now(self):
        """Evaluate owned pauses against fresh state copies; never under self.lock (D10)."""
        if self.protection is None: return
        with self.lock:
            for p in PLATFORMS:
                self._observe_account(p)
            states = copy.deepcopy(self.states); prefs = copy.deepcopy(self.prefs)
        def live():
            with self.lock:
                for p in PLATFORMS:
                    self._observe_account(p)
                return copy.deepcopy(self.states), copy.deepcopy(self.prefs)
        if not self.action_lock.acquire(blocking=False): return
        try:
            if not self.closed.is_set(): self.protection.reconcile(states, prefs, live=live)
        except Exception: pass
        finally: self.action_lock.release()

    def _has_account_reader(self, platform):
        return callable(self.account_readers.get(platform))

    def _threshold_for(self, platform, window_name):
        return self.prefs[platform].get(window_name+'_threshold', self.prefs[platform]['weekly_threshold'])

    def _account(self, platform, expect_present=None):
        """Current local account label; never cache across sign-in changes."""
        if not self._has_account_reader(platform):
            return None
        if expect_present is None:
            expect_present = bool(self.states.get(platform, {}).get('account'))
        attempts = 2 if expect_present else 1
        for attempt in range(attempts):
            try: account = self.account_readers[platform]()
            except Exception: account = None
            if isinstance(account, str) and account: return account
            if not attempt and attempts > 1: time.sleep(.02)  # atomic rewrite gap; confirmed logout still clears immediately
        return None

    def _window_usage(self, platform, window, account):
        """Tokens and reference cost of one account inside one quota window.

        Only rows stamped with that platform account count; unattributed
        (pre-feature) rows and other accounts never enter the sum.
        """
        resets = window.get('resets_at')
        if not resets or not account: return None
        duration = WINDOW_SECONDS.get(window.get('window'))
        if not duration: return None
        ledger_fp, idx_entry = self._platform_ledger_index(platform)
        if idx_entry is None:
            return None
        rules_stamp, rules = self._cached_rules()
        cache_key = None if self._custom_rules_loader else (ledger_fp, rules_stamp, platform, account, window['window'], resets)
        if cache_key is not None:
            cached = self.usage_cache.get(cache_key)
            if cached is not None:
                return cached
        _, _, _, _, by_acct_rows, by_acct_ats = idx_entry
        acct_rows = by_acct_rows.get(account)
        if not acct_rows:
            usage = {'tokens': None, 'cost': None, 'reason': 'not_recorded'}
            if cache_key is not None:
                self.usage_cache[cache_key] = usage
            return usage
        acct_ats = by_acct_ats[account]
        lo = bisect_left(acct_ats, resets - duration)
        hi = bisect_left(acct_ats, resets)
        if lo >= hi:
            usage = {'tokens': None, 'cost': None, 'reason': 'not_recorded'}
            if cache_key is not None:
                self.usage_cache[cache_key] = usage
            return usage
        by_model = {}
        for idx in range(lo, hi):
            _, model, inp, out, cached_tok, creation = acct_rows[idx]
            sums = by_model.get(model)
            if sums is None:
                by_model[model] = [inp or 0, out or 0, cached_tok or 0, creation or 0]
            else:
                sums[0] += inp or 0
                sums[1] += out or 0
                sums[2] += cached_tok or 0
                sums[3] += creation or 0
        tokens = 0; cost = 0.0; priced = False
        for model, (total_input, total_output, total_cached, creation) in by_model.items():
            tokens += total_input + total_output
            value = None
            try:
                value = self._row_cost(model, total_input, total_output, total_cached, creation, rules)
            except Exception:
                value = None
            if value is not None: priced = True; cost += value
        usage = {'tokens': tokens, 'cost': round(cost, 6) if priced else None}
        if cache_key is not None:
            self.usage_cache[cache_key] = usage
            if len(self.usage_cache) > 256:
                self.usage_cache.pop(next(iter(self.usage_cache)))
        return usage

    def _row_cost(self, model, total_input, total_output, total_cached, creation, rules):
        import prices
        return prices.row_cost(model, total_input, total_output, total_cached, rules=rules,
                               state_dir=self.state_dir, cache_creation=creation, platform=None)

    def _append_history(self, platform, windows, account=None):
        """One JSONL line per successful check; archive overflow instead of deleting."""
        try:
            path = self.state_dir/HISTORY_FILE
            self.state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            now_ts = self.clock()
            entry_obj = {'platform': platform, 'account': account, 'ts': now_ts, 'windows': windows}
            entry = json.dumps(entry_obj, ensure_ascii=False)
            pre_stamp = self._file_stamp(path)
            cached = self._history_cache
            if pre_stamp is not None and cached is not None and cached[0] == pre_stamp:
                oversized = pre_stamp[2] > HISTORY_BYTES or cached[4] >= HISTORY_KEEP
            else:
                oversized = pre_stamp is not None and pre_stamp[2] > HISTORY_BYTES
                if pre_stamp is not None and not oversized:
                    with path.open(errors='replace') as stream:
                        oversized = sum(1 for _ in stream) >= HISTORY_KEEP
            if oversized:
                all_lines = [line for line in path.read_text(errors='replace').splitlines() if line.strip()]
                keep = max(1, HISTORY_KEEP-1)
                if len(all_lines) > keep:
                    archived = all_lines[:-keep]
                    archive_path = self.state_dir/HISTORY_ARCHIVE_FILE
                    with archive_path.open('a') as archive_stream:
                        archive_stream.write('\n'.join(archived)+'\n')
                    lines = all_lines[-keep:]
                else:
                    lines = all_lines
                lines.append(entry)
                temporary = path.with_suffix('.tmp')
                temporary.write_text('\n'.join(lines)+'\n')
                os.replace(temporary, path)
                self._history_cache = None
            else:
                with path.open('a') as stream: stream.write(entry+'\n')
                post_stamp = self._file_stamp(path)
                if post_stamp is not None and cached is not None and (pre_stamp is None or cached[0] == pre_stamp):
                    _, by_plat, by_plat_ts, by_plat_mono, total_lines = cached
                    plist = by_plat.setdefault(platform, [])
                    tlist = by_plat_ts.setdefault(platform, [])
                    ts_val = float(now_ts) if isinstance(now_ts, (int, float)) else float('-inf')
                    if tlist and ts_val < tlist[-1]:
                        by_plat_mono[platform] = False
                    elif platform not in by_plat_mono:
                        by_plat_mono[platform] = True
                    plist.append(entry_obj)
                    tlist.append(ts_val)
                    self._history_cache = (post_stamp, by_plat, by_plat_ts, by_plat_mono, total_lines + 1)
                else:
                    self._history_cache = None
        except OSError:
            pass

    @staticmethod
    def _file_stamp(path):
        try:
            st = Path(path).stat()
            return (st.st_ino, st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    @staticmethod
    def _ledger_fingerprint(db_path):
        db = Path(db_path)
        try:
            st = db.stat()
        except OSError:
            return None
        hdr = b''
        try:
            with open(db, 'rb') as f:
                f.seek(24); hdr = f.read(24)
        except OSError:
            pass
        wal_fp = None
        wal = Path(str(db) + '-wal')
        try:
            wst = wal.stat()
            whdr = wtail = b''
            with open(wal, 'rb') as f:
                whdr = f.read(32)
                if wst.st_size > 32:
                    f.seek(max(32, wst.st_size - 32)); wtail = f.read(32)
            wal_fp = (wst.st_ino, wst.st_mtime_ns, wst.st_size, whdr, wtail)
        except OSError:
            pass
        shm_fp = None
        shm = Path(str(db) + '-shm')
        try:
            sst = shm.stat()
            shdr = b''
            with open(shm, 'rb') as f:
                shdr = f.read(48)
            shm_fp = (sst.st_ino, sst.st_mtime_ns, sst.st_size, shdr)
        except OSError:
            pass
        return (st.st_ino, st.st_mtime_ns, st.st_size, hdr, wal_fp, shm_fp)

    def _load_history_index(self):
        path = self.state_dir/HISTORY_FILE
        stamp = self._file_stamp(path)
        if stamp is None:
            return None
        cached = self._history_cache
        if cached is not None and cached[0] == stamp:
            return cached
        by_plat = {}
        by_plat_ts = {}
        by_plat_mono = {}
        total_lines = 0
        try:
            for line in path.read_text(errors='replace').splitlines():
                total_lines += 1
                if not line.strip(): continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                plat = entry.get('platform')
                if plat and isinstance(entry.get('windows'), list):
                    plist = by_plat.setdefault(plat, [])
                    tlist = by_plat_ts.setdefault(plat, [])
                    ts = entry.get('ts')
                    ts_val = float(ts) if isinstance(ts, (int, float)) else float('-inf')
                    if tlist and ts_val < tlist[-1]:
                        by_plat_mono[plat] = False
                    elif plat not in by_plat_mono:
                        by_plat_mono[plat] = True
                    plist.append(entry)
                    tlist.append(ts_val)
        except OSError:
            pass
        self._history_cache = (stamp, by_plat, by_plat_ts, by_plat_mono, total_lines)
        return self._history_cache

    def _history_windows(self, platform):
        """Snapshot entries for a platform, oldest first; broken lines skipped."""
        idx = self._load_history_index()
        if idx is None:
            return []
        return idx[1].get(platform, [])

    def _window_percent(self, platform, window_name, start, end, account, history_entries=None, history_ts=None):
        """Only an attributed snapshot can supply one account's used percent."""
        if account == 'all': return None, 'multiple_accounts'
        if not account: return None, 'unknown_account'
        best = None; reason = 'no_snapshot'
        if history_entries is None:
            idx = self._load_history_index()
            if idx is None:
                return None, 'no_snapshot'
            entries = idx[1].get(platform, ())
            ts_list = idx[2].get(platform) if idx[3].get(platform, False) else None
        else:
            entries = history_entries
            ts_list = history_ts
        if ts_list is not None and len(ts_list) == len(entries):
            lo = bisect_left(ts_list, start)
            hi = bisect_left(ts_list, end)
            scan = entries[lo:hi]
        else:
            scan = entries
        for entry in scan:
            if not isinstance(entry.get('ts'), (int, float)) or not start <= entry['ts'] < end: continue
            if not entry.get('account'):
                reason = 'unattributed_snapshot'; continue
            if entry['account'] != account: continue
            reason = 'window_mismatch'
            for window in entry['windows']:
                if not isinstance(window, dict) or window.get('window') != window_name: continue
                resets = window.get('resets_at')
                # The log window is estimated from ledger rows and can sit minutes off the platform's
                # real window; accept a snapshot whose real window mostly overlaps it.
                if not isinstance(resets, (int, float)) or abs(resets-end) > (end-start)/2: continue
                remaining = window.get('remaining')
                if type(remaining) in (int, float) and math.isfinite(remaining):
                    best = max(0, min(100, 100-remaining))
        return best, None if best is not None else reason

    def _platform_ledger_index(self, platform):
        """Versioned in-memory index of one platform's attributed turns, invalidated on any DB write."""
        fp = self._ledger_fingerprint(self.ledger)
        if fp is None:
            return None, None
        cached = self._usage_ledger_cache.get(platform)
        if cached is not None and cached[0] == fp:
            return fp, cached
        try:
            with sqlite3.connect(f'file:{self.ledger}?mode=ro', uri=True, timeout=2) as db:
                accounts = sorted(row[0] for row in db.execute(
                    'SELECT DISTINCT account FROM turns WHERE platform=? AND account IS NOT NULL', (platform,)))
                raw = db.execute(
                    'SELECT at, account, model, actual_input, actual_output, cached, cache_creation FROM turns '
                    'WHERE platform=? AND sent=1 AND account IS NOT NULL '
                    'AND at IS NOT NULL AND actual_input IS NOT NULL AND actual_output IS NOT NULL '
                    'ORDER BY at', (platform,)).fetchall()
        except sqlite3.Error:
            return None, None
        all_rows = []
        all_ats = []
        by_acct_rows = {}
        by_acct_ats = {}
        for at, acct, model, inp, out, cached_tok, creation in raw:
            rec = (at, model, inp, out, cached_tok, creation)
            all_rows.append(rec)
            all_ats.append(at)
            ar = by_acct_rows.get(acct)
            if ar is None:
                by_acct_rows[acct] = [rec]
                by_acct_ats[acct] = [at]
            else:
                ar.append(rec)
                by_acct_ats[acct].append(at)
        entry = (fp, accounts, all_rows, all_ats, by_acct_rows, by_acct_ats)
        self._usage_ledger_cache[platform] = entry
        return fp, entry

    def _cached_rules(self):
        if self._custom_rules_loader:
            return None, self.rules_loader()
        stamp = self._file_stamp(self.state_dir/'prices.json')
        if self._rules_cache is not None and self._rules_cache[0] == stamp:
            return stamp, self._rules_cache[1]
        rules = self.rules_loader()
        self._rules_cache = (stamp, rules)
        return stamp, rules

    def usage_version_token(self):
        fp = self._ledger_fingerprint(self.ledger)
        hist = self._file_stamp(self.state_dir/HISTORY_FILE)
        rules = self._file_stamp(self.state_dir/'prices.json')
        import hashlib
        return hashlib.sha256(repr((fp, hist, rules)).encode('utf-8')).hexdigest()[:16]

    def usage(self, platform, account='all', range_name='all', tier='5h', detail=False, start=None, end=None):
        """Per-window usage rows for the log section; read-only ledger access."""
        if platform not in PLATFORMS: raise ValueError('未知额度平台')
        if tier not in ('5h', 'week'): raise ValueError('额度档位无效')
        if range_name not in RANGES: raise ValueError('时间区间无效')
        detail_at = None
        if detail:
            try: detail_at = (float(start), float(end))
            except (TypeError, ValueError): raise ValueError('明细窗口时间无效') from None
            if not 0 < detail_at[0] < detail_at[1] or detail_at[1]-detail_at[0] > WINDOW_SECONDS['weekly']:
                raise ValueError('明细窗口时间无效')
        now = self.clock()
        range_start = local_midnight(self.clock) if range_name == 'day' else (
            now-RANGE_SECONDS[range_name] if range_name != 'all' else None)
        ledger_fp, idx_entry = self._platform_ledger_index(platform)
        if idx_entry is None:
            return {'accounts': [], 'windows': []}
        _, accounts, all_rows, all_ats, by_acct_rows, by_acct_ats = idx_entry
        if account != 'all' and account not in accounts: raise ValueError('未知账号')
        if account == 'all':
            src_rows, src_ats = all_rows, all_ats
        else:
            src_rows = by_acct_rows.get(account, ())
            src_ats = by_acct_ats.get(account, ())
        cut_idx = bisect_left(src_ats, range_start) if range_start is not None else 0

        hist_stamp = self._file_stamp(self.state_dir/HISTORY_FILE)
        rules_stamp, rules = self._cached_rules()
        anchor = None
        window_basis = 'estimated'
        anchored = True
        if tier == 'week':
            anchor = self._weekly_anchor(platform, account)
            if account != 'all' and anchor is not None: window_basis = 'account_snapshot'
            if anchor is None: anchor = self._weekly_anchor(platform)
            anchored = anchor is not None

        # Cache hit check for non-detail requests (invalidates immediately on any DB/history/price/anchor/boundary change)
        cache_key = None
        if not detail and not self._custom_rules_loader:
            week_bound = None
            if tier == 'week' and anchor and anchor > 0:
                # Exact step index of the latest weekly window whose start < now
                week_bound = math.floor((anchor - now) / WINDOW_SECONDS['weekly'])
            cache_key = (ledger_fp, hist_stamp, rules_stamp, platform, account, range_name, tier,
                         cut_idx, anchor, window_basis, week_bound)
            cached_out = self._usage_log_cache.get(cache_key)
            if cached_out is not None:
                return cached_out

        rows = src_rows[cut_idx:] if cut_idx else src_rows
        ats = src_ats[cut_idx:] if cut_idx else src_ats
        if tier == '5h':
            windows = self._rolling_windows(rows)
        else:
            windows = self._weekly_windows(rows, platform, range_start, now, anchor, ats=ats)
        if account != 'all':
            hidx = self._load_history_index()
            history_entries = hidx[1].get(platform, ()) if hidx is not None else ()
            history_ts = hidx[2].get(platform) if (hidx is not None and hidx[3].get(platform, False)) else None
        else:
            history_entries = ()
            history_ts = None
        out = []
        for start_at, end_at, group in windows:
            tokens = sum((input_total or 0)+(output or 0) for _, _, input_total, output, _, _ in group)
            cost = 0.0; priced = False
            by_model = {}
            for _, model, input_total, output, cached, creation in group:
                key = str(model)
                sums = by_model.setdefault(key, [0, 0, 0, 0])
                sums[0] += input_total or 0; sums[1] += output or 0
                sums[2] += cached or 0; sums[3] += creation or 0
            for model, (model_input, model_output, model_cached, creation) in by_model.items():
                try: value = self._row_cost(model, model_input, model_output, model_cached, creation, rules)
                except Exception: value = None
                if value is not None: priced = True; cost += value
            percent, percent_reason = self._window_percent(platform, 'five_hour' if tier == '5h' else 'weekly', start_at, end_at, account, history_entries=history_entries, history_ts=history_ts)
            entry = {'start': start_at, 'end': end_at, 'percent': percent, 'percent_reason': percent_reason, 'window_basis': window_basis,
                     'tokens': tokens, 'cost': round(cost, 6) if priced else None}
            if detail and detail_at and abs(start_at-detail_at[0]) < 1 and abs(end_at-detail_at[1]) < 1:
                models = []
                for model, sums in by_model.items():
                    models.append({'model': model, 'input': sums[0], 'output': sums[1], 'cache_read': sums[2],
                                   'cache_creation': sums[3], 'tokens': sums[0]+sums[1],
                                   'cost': self._safe_cost(model, sums, rules)})
                models.sort(key=lambda item: -(item['cost'] or 0))
                entry['models'] = models
            out.append(entry)
        result = {'accounts': list(accounts), 'windows': out, 'anchored': anchored}
        if cache_key is not None:
            self._usage_log_cache[cache_key] = result
            if len(self._usage_log_cache) > 128:
                self._usage_log_cache.pop(next(iter(self._usage_log_cache)))
        return result

    def _safe_cost(self, model, sums, rules):
        try: return self._row_cost(model, sums[0], sums[1], sums[2], sums[3], rules)
        except Exception: return None

    @staticmethod
    def _rolling_windows(rows):
        """5h windows: a window opens at the first request when none is open
        and covers [start, start+5h); the first later request opens the next."""
        windows = []
        open_start = None; group = []
        for at, model, input_total, output, cached, creation in rows:
            if open_start is None or at >= open_start+WINDOW_SECONDS['five_hour']:
                if group: windows.append((open_start, open_start+WINDOW_SECONDS['five_hour'], group))
                open_start = at; group = []
            group.append((at, model, input_total, output, cached, creation))
        if group: windows.append((open_start, open_start+WINDOW_SECONDS['five_hour'], group))
        return windows

    def _weekly_anchor(self, platform, account='all'):
        """Known weekly reset; platform fallback only supplies estimated grouping."""
        anchor = None
        state = self.states.get(platform) or {}
        for window in state.get('windows') or []:
            if account != 'all' and state.get('account') != account: continue
            if window.get('window') == 'weekly' and isinstance(window.get('resets_at'), (int, float)):
                anchor = window['resets_at']
        for entry in reversed(self._history_windows(platform)):
            if account != 'all' and entry.get('account') != account: continue
            for window in entry.get('windows') or []:
                if isinstance(window, dict) and window.get('window') == 'weekly' and isinstance(window.get('resets_at'), (int, float)):
                    anchor = window['resets_at'] if anchor is None else max(anchor, window['resets_at'])
        return anchor

    def _weekly_windows(self, rows, platform, range_start, now, anchor=None, ats=None):
        """Weekly windows anchored at the latest known weekly reset, 7d each,
        walking backwards until before the earliest request."""
        if not rows: return []
        if anchor is None: anchor = self._weekly_anchor(platform)
        if anchor is None or anchor <= 0: return []
        duration = WINDOW_SECONDS['weekly']
        earliest = rows[0][0]
        if ats is None:
            ats = [row[0] for row in rows]
        windows = []
        end = anchor
        while True:
            start = end-duration
            if start >= now:
                end = start; continue
            lo = bisect_left(ats, start)
            hi = bisect_left(ats, end)
            if lo < hi and (range_start is None or end > range_start):
                windows.append((start, end, rows[lo:hi]))
            if start <= earliest: break
            end = start
        windows.reverse()
        return windows

    def claude_login(self):
        """Pop a Terminal running `claude /login`; the CLI owns all credentials."""
        with self.lock:
            now = self.clock()
            if now-self.claude_login_at < 30:
                return {'spawned': False, 'error': '已弹出过登录窗口；请在浏览器完成授权并按终端提示粘贴码'}
            self.claude_login_at = now
        try:
            spawned = bool(self.login_runner())
        except Exception:
            return {'spawned': False, 'error': '无法打开终端；请手动打开终端运行 claude /login'}
        return {'spawned': spawned, 'error': None if spawned else '终端启动失败；请手动运行 claude /login'}

    def request(self, platform):
        if platform not in PLATFORMS: raise ValueError('未知额度平台')
        with self.lock:
            self._observe_account(platform)
            state = self.states[platform]
            # Manual clicks respect cooldown and never queue behind a running read.
            if platform not in self._inflight and not state['refreshing'] and self.clock() >= state.get('retry_at', 0):
                self.pending.add(platform); self.wake.set()
        return self.snapshot()

    def refresh(self, platform):
        with self.lock:
            self._observe_account(platform)
            state = self.states[platform]
            if state['refreshing'] or self.clock() < state.get('retry_at', 0): return
            state['refreshing'] = True
            started_at = self.clock()
            epoch = self.account_epochs[platform]
            delay = self.prefs[platform]['interval']
        read_started = time.monotonic(); read_finished = None
        try:
            has_account_reader = self._has_account_reader(platform)
            before = self._account(platform) if has_account_reader else None
            reader = self.readers.get(platform)
            if not callable(reader):
                raise QuotaError('未链接：未配置额度读取器', unlinked=True)
            done = threading.Event()
            outcome = {}
            def call_reader():
                try:
                    outcome['result'] = reader()
                except BaseException as exc:
                    outcome['error'] = exc
                finally:
                    done.set()
            worker = threading.Thread(target=call_reader, name='quota-read-'+platform, daemon=True)
            worker.start()
            if not done.wait(self.read_timeout):
                try:
                    timeout_number = float(self.read_timeout)
                except (TypeError, ValueError):
                    timeout_number = float(READ_TIMEOUT)
                timeout_text = '%g' % timeout_number
                raise QuotaError(f'额度读取超时（>{timeout_text}s）')
            if 'error' in outcome:
                raise outcome['error']
            result = outcome.get('result')
            if isinstance(result, dict):
                windows = result.get('windows'); account = result.get('account')
                if not isinstance(account, str) or not account: account = None
            else:
                windows = result
                account = self._account(platform) if has_account_reader else None
                if has_account_reader and account != before: raise QuotaError('账号在检查期间切换，请重新检查')
            if not has_numeric_quota(windows): raise QuotaError('平台未提供可用额度；不会按0%处理')
            read_finished = time.monotonic()
            with self.lock:
                if self.closed.is_set() or epoch != self.account_epochs[platform]: return
                if has_account_reader:
                    current = self._account(platform)
                    if current != account:
                        raise QuotaError('账号在检查期间切换，请重新检查')
                state.update(windows=windows, status='ok', error='', updated_at=self.clock(), failures=0)
                if state['account'] != account:
                    self.account_epochs[platform] += 1
                    epoch = self.account_epochs[platform]
                    state['stop_attempted_at'] = None
                state['account'] = account
                self.usage_cache.clear()
                self._usage_log_cache.clear()
                self._append_history(platform, windows, account)
                delay = self.prefs[platform]['interval']
                low_keys = {(w['bucket'], w['window'], w['resets_at']) for w in windows if w['remaining'] is not None and w['remaining'] <= self._threshold_for(platform, w['window'])}
                self.stop_seen[platform].intersection_update(low_keys)
                notice_keys = {(account, *notice_window_key(w)) for w in windows if w['remaining'] is not None and w['remaining'] <= self._threshold_for(platform, w['window'])}
                recovered = {(account, w['bucket'], w['window'], 'zero') for w in windows if w['remaining'] is not None and w['remaining'] > 0}
                retained_notices = {k for k in self.notify_seen[platform] if k[0] != account or k in notice_keys or (k[3] == 'zero' and k not in recovered)}
                if retained_notices != self.notify_seen[platform]:
                    self.notify_seen[platform] = retained_notices
                    self._save_notices()
                should_notify = bool(notice_keys-self.notify_seen[platform]) and self.prefs[platform]['notify']
                should_stop = bool(low_keys) and self.prefs[platform]['stop_all'] and (state['stop_attempted_at'] is None or self.clock()-state['stop_attempted_at'] >= 30)
                if should_stop: self.stop_seen[platform].update(low_keys)
            if should_stop or should_notify:
                action = (account, epoch, should_stop, should_notify, notice_keys)
                if self.action_thread is not None:
                    with self.lock:
                        self.actions[platform] = action
                        self.action_wake.set()
                else:
                    self._act(platform, action)  # direct callers/tests retain synchronous completion
        except Exception as exc:
            with self.lock:
                if self.closed.is_set() or epoch != self.account_epochs[platform]: return
                state['failures'] += 1
                # Retry-After up to a day froze a card for a day and disabled the manual
                # button with it; the 429 handler's value is a request hint, not a lock-out.
                delay = min(1800, max(self.prefs[platform]['interval'], min(1800, 60*2**min(state['failures']-1, 5)), getattr(exc, 'retry_after', 0)))
                if isinstance(exc, QuotaError) and exc.unlinked:
                    state.update(status='unlinked', error=str(exc), windows=[], updated_at=None)
                else:
                    state.update(status='error', error=str(exc) if isinstance(exc, QuotaError) else '额度读取失败，请稍后重试')
        finally:
            with self.lock:
                if self.closed.is_set() or epoch != self.account_epochs[platform]:
                    state['refreshing'] = False
                    return
                now = self.clock()
                is_failed = state['status'] in ('error', 'unlinked')
                next_at = now+delay if is_failed else max(now, started_at+delay)
                # Manual re-check stays usable during long platform backoffs: at most a minute of cooldown.
                retry_at = now+min(delay, 60) if is_failed else max(now, started_at+5)
                state.update(refreshing=False, checked_at=now, next_at=next_at, retry_at=retry_at,
                             read_duration_ms=round(((read_finished or time.monotonic())-read_started)*1000, 1))
                self._save_cooldown()
        # Resume evaluation happens after every attempt, success or failure, outside self.lock (D10).
        self._reconcile_now()

    def _act(self, platform, action):
        account, epoch, stop, notify, notice_keys = action
        has_account_reader = self._has_account_reader(platform)
        with self.action_lock:
            with self.lock:
                state = self.states[platform]
                if self.closed.is_set() or epoch != self.account_epochs[platform] or (has_account_reader and self._account(platform) != account) or state['account'] != account or state['status'] != 'ok': return
                low = {(account, *notice_window_key(w)) for w in state['windows']
                       if w['remaining'] is not None and w['remaining'] <= self._threshold_for(platform, w['window'])}
                if not low or not low.intersection(notice_keys): return
                stop = stop and self.prefs[platform]['stop_all'] and (state['stop_attempted_at'] is None or self.clock()-state['stop_attempted_at'] >= 30)
                notify = notify and self.prefs[platform]['notify'] and bool(low-self.notify_seen[platform])
                payload = self._pause_payload(platform) if stop and self.protection is not None else None
                if stop: state['stop_attempted_at'] = self.clock()  # reserve before releasing lock
            if stop:
                try:
                    result = self.protection.pause(payload) if self.protection is not None else (
                        self.stop_handler(platform) if self.stop_handler else {'ok': False, 'error': '本机停止控制尚未接入，未停止会话'})
                except Exception: result = {'ok': False, 'error': '本机停止控制失败，未确认会话停止'}
                with self.lock:
                    if not self.closed.is_set() and epoch == self.account_epochs[platform] and state['account'] == account and (not has_account_reader or self._account(platform) == account):
                        state['stop_result'] = result
            if notify:
                with self.lock:
                    # A slow stop may cross account/window/settings changes. Re-check before notice.
                    if self.closed.is_set() or epoch != self.account_epochs[platform] or state['account'] != account or (has_account_reader and self._account(platform) != account) or not self.prefs[platform]['notify']: return
                    current_low = {(account, *notice_window_key(w)) for w in state['windows']
                                   if state['status'] == 'ok' and w['remaining'] is not None and w['remaining'] <= self._threshold_for(platform, w['window'])}
                    keys = current_low.intersection(notice_keys)-self.notify_seen[platform]
                    if not keys: return
                try: sent = bool(self.notifier(platform))
                except Exception: sent = False
                with self.lock:
                    if not self.closed.is_set() and epoch == self.account_epochs[platform] and state['account'] == account and (not has_account_reader or self._account(platform) == account):
                        state['notification_sent'] = sent
                        if sent:
                            self.notify_seen[platform].update(keys)
                            self._save_notices()

    def _run_actions(self):
        while not self.closed.is_set():
            with self.lock:
                actions = self.actions; self.actions = {}
            for p, action in actions.items():
                if self.closed.is_set(): break
                self._act(p, action)
            self._reconcile_now()
            self.action_wake.wait(1); self.action_wake.clear()

    def prewarm(self, stop_event=None):
        """Warm ledger indexes, history index, and default usage views for instant first open."""
        try:
            self._load_history_index()
        except Exception:
            pass
        for plat in ('codex', 'claude'):
            if stop_event is not None and stop_event.is_set():
                return
            try:
                self._platform_ledger_index(plat)
                for tier in ('5h', 'week'):
                    if stop_event is not None and stop_event.is_set():
                        return
                    self.usage(plat, account='all', range_name='all', tier=tier)
            except Exception:
                pass
        if stop_event is None or not stop_event.is_set():
            try:
                self.snapshot()
            except Exception:
                pass

    def start(self):
        if self.thread: return
        self.action_thread = threading.Thread(target=self._run_actions, name='quota-actions', daemon=True)
        self.action_thread.start()
        self.thread = threading.Thread(target=self.run, name='quota-reader', daemon=True); self.thread.start()

    def _run_refresh(self, platform):
        try:
            self.refresh(platform)
        finally:
            with self.lock:
                self._inflight.discard(platform)
                self._refresh_threads.discard(threading.current_thread())

    def run(self):
        self._reconcile_now()  # restart: owned pauses are re-evaluated from the journal, never assumed
        while not self.closed.is_set():
            with self.lock:
                for p in PLATFORMS:
                    self._observe_account(p)
                due = [p for p in PLATFORMS if p not in self._inflight and not self.states[p]['refreshing'] and
                       (p in self.pending or (self.prefs[p]['enabled'] and self.clock() >= (self.states[p]['next_at'] or 0)))]
                self.pending.difference_update(due)
                for p in due:
                    self._inflight.add(p)
                    thread = threading.Thread(target=self._run_refresh, args=(p,), name='quota-refresh-'+p, daemon=True)
                    self._refresh_threads.add(thread)
                    thread.start()
            self.wake.wait(1); self.wake.clear()

    def close(self):
        self.closed.set(); self.wake.set(); self.action_wake.set()
        with self.lock:
            self.actions.clear()
            refresh_threads = list(self._refresh_threads)
        if self.thread: self.thread.join(timeout=2)
        if self.action_thread: self.action_thread.join(timeout=2)
        deadline = time.monotonic()+1
        current = threading.current_thread()
        for thread in refresh_threads:
            if thread is current:
                continue
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                break
            thread.join(timeout=remaining)
