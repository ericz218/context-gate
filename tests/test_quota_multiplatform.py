import errno
import json
import os
import shlex
import signal
import socket
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.parse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import console_quota as q


AGY_TSV_LINE = 'Gemini Models\t5 hour\t19%\t2027-01-01T00:00:00Z'
DEVIN_SECRET = 'DEVIN_TEST_SECRET_KEY_12345'  # gitleaks:allow  (fake test value, not a real key; verified 12-03)
KIRO_SECRET = 'KIRO_TEST_ACCESS_TOKEN_12345'
KIRO_PROFILE_ARN = 'arn:test:kiro-profile'


def write_executable(path, text):
    path.write_text(text, encoding='utf-8')
    path.chmod(0o755)
    return str(path)


def pid_file_values(path):
    try:
        return [int(line.strip()) for line in Path(path).read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        return []


def kill_processes(pids):
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except (OSError, ProcessLookupError, PermissionError):
            pass


def assert_pid_dead(testcase, pid):
    deadline = time.monotonic()+2
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        except OSError as exc:
            if exc.errno == errno.ESRCH:
                return
        time.sleep(0.02)
    testcase.fail('process %s is still alive' % pid)


def agy_tsv_script(extra=''):
    return "#!/bin/sh\n%sprintf '%%s\\n' '%s'\n" % (extra, AGY_TSV_LINE)


class QuietHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


def send_json(handler, status, payload):
    body = json.dumps(payload).encode('utf-8')
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json')
    handler.send_header('Content-Length', str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


@contextmanager
def local_http_server(handler_class):
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler_class)
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True)
    thread.start()
    try:
        yield 'http://127.0.0.1:%d/' % server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)
        if thread.is_alive():
            raise RuntimeError('local test server did not stop')


def closed_local_http_url():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    finally:
        sock.close()
    return 'http://127.0.0.1:%d/' % port


def write_devin_credentials(path, key=DEVIN_SECRET, include_key=True):
    key_line = 'windsurf_api_key = "%s"  # trailing comment\n' % key if include_key else ''
    text = ('# synthetic test credentials\n'
            '[section]\n'
            'expires_at = 2026-12-31T00:00:00Z\n'
            'scopes = ["read", "write"]\n'
            + key_line)
    path.write_text(text, encoding='utf-8')
    return text


def make_kiro_db(path, token=KIRO_SECRET, include_token=True):
    connection = sqlite3.connect(str(path))
    try:
        connection.execute('CREATE TABLE auth_kv (key TEXT, value TEXT)')
        if include_token:
            payload = {'access_token': token, 'region': 'us-east-1', 'profileArn': KIRO_PROFILE_ARN}
            connection.execute('INSERT INTO auth_kv (key, value) VALUES (?, ?)',
                               ('kirocli:odic:token', json.dumps(payload)))
        connection.commit()
    finally:
        connection.close()


def wait_for_platform(manager, platform, predicate, timeout):
    started = time.monotonic()
    deadline = started+timeout
    state = manager.snapshot()['platforms'][platform]
    while time.monotonic() < deadline and not predicate(state):
        time.sleep(0.01)
        state = manager.snapshot()['platforms'][platform]
    return state, time.monotonic()-started


def complete_prefs():
    return {p: dict(q.DEFAULT) for p in q.PLATFORMS}


class AgyParseTests(unittest.TestCase):
    def test_real_tsv_rows_and_epoch_reset(self):
        text = (
            'Gemini Models\t5 hour\t19%\t1970-01-01T00:00:00Z\n'
            'Gemini Models\tweekly\t68%\t2027-01-01T00:00:00Z\n'
            'Claude and GPT models\t5 hour\t38%\t1970-01-01T00:00:00Z\n'
            'Claude and GPT models\tweekly\t100%\t2027-01-01T00:00:00Z\n'
        )
        windows = q.parse_agy(text)
        self.assertEqual(len(windows), 4)
        by_key = {(w['bucket'], w['window']): w for w in windows}
        self.assertEqual(by_key[('Gemini Models', 'five_hour')]['remaining'], 19)
        self.assertEqual(by_key[('Gemini Models', 'weekly')]['remaining'], 68)
        self.assertEqual(by_key[('Claude and GPT models', 'five_hour')]['remaining'], 38)
        self.assertEqual(by_key[('Claude and GPT models', 'weekly')]['remaining'], 100)
        self.assertIsNone(by_key[('Gemini Models', 'five_hour')]['resets_at'])
        self.assertIsNone(by_key[('Claude and GPT models', 'five_hour')]['resets_at'])
        self.assertGreater(by_key[('Gemini Models', 'weekly')]['resets_at'], 0)
        self.assertGreater(by_key[('Claude and GPT models', 'weekly')]['resets_at'], 0)

    def test_ansi_missing_values_and_spacing_variants(self):
        text = (
            'ANSI Bucket  five hour   \x1b[32m19%\x1b[0m   2027-01-01T00:00:00Z\n'
            'Disabled Bucket weekly disabled 1970-01-01T00:00:00Z\n'
            'NA Bucket  weekly   n/a   2027-01-01T00:00:00Z\n'
            'Dash Bucket weekly - 2027-01-01T00:00:00Z\n'
        )
        windows = q.parse_agy(text)
        self.assertEqual(len(windows), 4)
        self.assertEqual(windows[0]['remaining'], 19)
        self.assertEqual(windows[0]['window'], 'five_hour')
        self.assertGreater(windows[0]['resets_at'], 0)
        for window in windows[1:]:
            self.assertEqual(window['window'], 'weekly')
            self.assertIsNone(window['remaining'])
        self.assertIsNone(windows[1]['resets_at'])
        self.assertGreater(windows[2]['resets_at'], 0)
        self.assertGreater(windows[3]['resets_at'], 0)


class AgyReadTests(unittest.TestCase):
    def test_missing_binary_is_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp)/'missing-agy')
            with self.assertRaises(q.QuotaError) as caught:
                q.read_agy('a', binary=missing, timeout=0.3)
            self.assertTrue(caught.exception.unlinked)

    def test_exit_code_three_is_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp)/'agy-a'
            write_executable(binary, '#!/bin/sh\nexit 3\n')
            with self.assertRaises(q.QuotaError) as caught:
                q.read_agy('a', binary=str(binary), timeout=0.3)
            self.assertTrue(caught.exception.unlinked)

    def test_login_prompt_terminates_process_group_quickly(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp)/'pids'
            binary = Path(tmp)/'agy-a'
            script = (
                '#!/bin/sh\n'
                'sleep 60 &\n'
                'printf \'%s\\n%s\\n\' "$$" "$!" > '+shlex.quote(str(pid_file))+'\n'
                'printf \'%s\\n\' \'Please sign in: https://accounts.google.com/test-login\'\n'
                'sleep 60\n'
            )
            write_executable(binary, script)
            started = time.monotonic()
            try:
                with self.assertRaises(q.QuotaError) as caught:
                    q.read_agy('a', binary=str(binary), timeout=2)
                elapsed = time.monotonic()-started
                self.assertLess(elapsed, 2)
                self.assertTrue(caught.exception.unlinked)
                pids = pid_file_values(pid_file)
                self.assertEqual(len(pids), 2)
                self.assertNotEqual(pids[0], pids[1])
                for pid in pids:
                    assert_pid_dead(self, pid)
            finally:
                kill_processes(pid_file_values(pid_file))

    def test_stderr_debug_output_does_not_corrupt_stdout_tsv(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp)/'agy-a'
            script = ("#!/bin/sh\n"
                      "printf '%s\\n' 'debug: refreshing oauth token' >&2\n"
                      + agy_tsv_script()[len('#!/bin/sh\n'):])
            write_executable(binary, script)
            windows = q.read_agy('a', binary=str(binary), timeout=1)
            self.assertEqual(len(windows), 1)
            self.assertEqual(windows[0]['bucket'], 'Gemini Models')
            self.assertEqual(windows[0]['window'], 'five_hour')
            self.assertEqual(windows[0]['remaining'], 19)

    def test_timeout_terminates_process_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp)/'pids'
            binary = Path(tmp)/'agy-a'
            script = (
                '#!/bin/sh\n'
                'sleep 60 &\n'
                'printf \'%s\\n%s\\n\' "$$" "$!" > '+shlex.quote(str(pid_file))+'\n'
                'sleep 60\n'
            )
            write_executable(binary, script)
            started = time.monotonic()
            try:
                with self.assertRaises(q.QuotaError) as caught:
                    q.read_agy('a', binary=str(binary), timeout=0.3)
                self.assertLess(time.monotonic()-started, 2)
                self.assertTrue(caught.exception.unlinked)
                self.assertIn('超时', str(caught.exception))
                pids = pid_file_values(pid_file)
                self.assertEqual(len(pids), 2)
                for pid in pids:
                    assert_pid_dead(self, pid)
            finally:
                kill_processes(pid_file_values(pid_file))

    def test_no_open_environment_is_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp)/'agy-a'
            script = (
                '#!/bin/sh\n'
                'if [ "$AGISO_NO_OPEN" = "1" ]; then\n'
                "printf '%s\\n' '"+AGY_TSV_LINE+"'\n"
                'else\n'
                'exit 7\n'
                'fi\n'
            )
            write_executable(binary, script)
            windows = q.read_agy('a', binary=str(binary), timeout=1)
            self.assertEqual(len(windows), 1)
            self.assertEqual(windows[0]['remaining'], 19)


class DevinQuotaTests(unittest.TestCase):
    def test_python39_toml_fallback_reads_nested_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            credentials = Path(tmp)/'credentials.toml'
            text = write_devin_credentials(credentials)
            parsed = q.parse_toml_fallback(text)
            self.assertEqual(parsed['section']['scopes'], ['read', 'write'])
            self.assertIsNone(parsed['section']['expires_at'])
            with patch.object(q, 'tomllib', None):
                self.assertEqual(q.read_devin_key(credentials), DEVIN_SECRET)

    def test_read_devin_posts_connect_json_to_local_server(self):
        captured = {}
        response = {'userStatus': {'email': 'devin@example.test', 'planStatus': {
            'planEnd': '2027-01-01T00:00:00Z',
            'fiveHourQuotaRemainingPercent': 55,
            'weeklyQuotaRemainingPercent': 80,
        }}}

        class Handler(QuietHandler):
            def do_POST(self):
                length = int(self.headers.get('Content-Length') or 0)
                captured['method'] = self.command
                captured['connect_version'] = self.headers.get('Connect-Protocol-Version')
                captured['json'] = json.loads(self.rfile.read(length).decode('utf-8'))
                send_json(self, 200, response)

        with tempfile.TemporaryDirectory() as tmp:
            credentials = Path(tmp)/'credentials.toml'
            write_devin_credentials(credentials)
            with local_http_server(Handler) as url:
                result = q.read_devin(credentials_path=credentials, endpoint=url, timeout=2)
        self.assertEqual(captured['method'], 'POST')
        self.assertEqual(captured['connect_version'], '1')
        self.assertEqual(captured['json']['metadata']['apiKey'], DEVIN_SECRET)
        self.assertEqual(result['account'], 'devin@example.test')
        self.assertEqual(len(result['windows']), 2)

    def test_parse_devin_numeric_values_and_credit_buckets(self):
        data = {'email': 'devin@example.test', 'planStatus': {
            'planEnd': '2027-01-01T00:00:00Z',
            'fiveHourQuotaRemainingPercent': 61,
            'weeklyQuotaRemainingPercent': 72,
            'availablePromptCredits': '50000',
            'usedPromptCredits': 10000,
            'availableFlexCredits': 200,
            'usedFlexCredits': 50,
            'availableFlowCredits': '400',
            'usedFlowCredits': '100',
        }}
        result = q.parse_devin(data, secret=DEVIN_SECRET)
        self.assertEqual(result['account'], 'devin@example.test')
        by_pair = {(w['bucket'], w['window']): w for w in result['windows']}
        self.assertEqual(len(result['windows']), 5)
        self.assertEqual(by_pair[('Devin', 'five_hour')]['remaining'], 61)
        self.assertEqual(by_pair[('Devin', 'weekly')]['remaining'], 72)
        self.assertEqual(by_pair[('Prompt Credits', 'monthly')]['remaining'], 80)
        self.assertEqual(by_pair[('Flex Credits', 'monthly')]['remaining'], 75)
        self.assertEqual(by_pair[('Flow Credits', 'monthly')]['remaining'], 75)
        self.assertGreater(by_pair[('Prompt Credits', 'monthly')]['resets_at'], 0)

    def test_parse_devin_proto3_string_numbers_aliases_and_seconds_plan_end(self):
        aliases = ('fiveHourQuotaRemainingPercent', 'fiveHourQuotaRemainingPercentage',
                   'dailyQuotaRemainingPercent', 'dailyQuotaRemainingPercentage')
        for alias in aliases:
            with self.subTest(alias=alias):
                data = {'userStatus': {'email': 'devin@example.test', 'planStatus': {
                    'planEnd': {'seconds': '1893456000'},
                    alias: '33',
                    'weeklyQuotaRemainingPercentage': '44',
                    'availablePromptCredits': '50000',
                    'usedPromptCredits': '25000',
                }}}
                result = q.parse_devin(data, secret=DEVIN_SECRET)
                by_window = {w['window']: w for w in result['windows'] if w['bucket'] == 'Devin'}
                self.assertEqual(by_window['five_hour']['remaining'], 33)
                self.assertEqual(by_window['weekly']['remaining'], 44)
                self.assertEqual(by_window['five_hour']['resets_at'], 1893456000.0)
                prompt = [w for w in result['windows'] if w['bucket'] == 'Prompt Credits'][0]
                self.assertEqual(prompt['remaining'], 50)

    def test_missing_file_and_missing_key_are_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp)/'missing.toml'
            with self.assertRaises(q.QuotaError) as caught:
                q.read_devin_key(missing)
            self.assertTrue(caught.exception.unlinked)
            credentials = Path(tmp)/'credentials.toml'
            write_devin_credentials(credentials, include_key=False)
            with self.assertRaises(q.QuotaError) as caught:
                q.read_devin_key(credentials)
            self.assertTrue(caught.exception.unlinked)

    def test_http_401_is_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            credentials = Path(tmp)/'credentials.toml'
            write_devin_credentials(credentials)
            error = q.urllib.error.HTTPError('http://127.0.0.1/', 401, 'unauthorized', {}, None)
            with patch.object(q.urllib.request, 'build_opener') as build_opener:
                build_opener.return_value.open.side_effect = error
                with self.assertRaises(q.QuotaError) as caught:
                    q.read_devin(credentials_path=credentials, endpoint='http://127.0.0.1:1/', timeout=0.2)
            self.assertTrue(caught.exception.unlinked)
            self.assertNotIn(DEVIN_SECRET, str(caught.exception))

    def test_http_500_hides_key_from_error_and_manager_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            credentials = Path(tmp)/'credentials.toml'
            write_devin_credentials(credentials)
            errors = [q.urllib.error.HTTPError('http://127.0.0.1/', 500, 'server error', {}, None),
                      q.urllib.error.HTTPError('http://127.0.0.1/', 500, 'server error', {}, None)]
            with patch.object(q.urllib.request, 'build_opener') as build_opener:
                build_opener.return_value.open.side_effect = errors
                with self.assertRaises(q.QuotaError) as caught:
                    q.read_devin(credentials_path=credentials, endpoint='http://127.0.0.1:1/', timeout=0.2)
                manager = q.Quotas(tmp, readers={'devin': lambda: q.read_devin(
                    credentials_path=credentials, endpoint='http://127.0.0.1:1/', timeout=0.2)},
                    account_readers={}, read_timeout=0.3)
                manager.refresh('devin')
            exposed = [str(caught.exception), json.dumps(manager.states, ensure_ascii=False),
                       json.dumps(manager.snapshot(), ensure_ascii=False)]
            self.assertIn('HTTP 500', manager.states['devin']['error'])
            for text in exposed:
                self.assertNotIn(DEVIN_SECRET, text)
            manager.close()

    def test_connection_failure_hides_key_from_error_and_manager_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            credentials = Path(tmp)/'credentials.toml'
            write_devin_credentials(credentials)
            endpoint = closed_local_http_url()
            with self.assertRaises(q.QuotaError) as caught:
                q.read_devin(credentials_path=credentials, endpoint=endpoint, timeout=0.2)
            manager = q.Quotas(tmp, readers={'devin': lambda: q.read_devin(
                credentials_path=credentials, endpoint=endpoint, timeout=0.2)},
                account_readers={}, read_timeout=0.3)
            manager.refresh('devin')
            exposed = [str(caught.exception), json.dumps(manager.states, ensure_ascii=False),
                       json.dumps(manager.snapshot(), ensure_ascii=False)]
            self.assertIn('额度读取失败', manager.states['devin']['error'])
            for text in exposed:
                self.assertNotIn(DEVIN_SECRET, text)
            manager.close()


class KiroQuotaTests(unittest.TestCase):
    def test_missing_binary_and_database_are_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(q.QuotaError) as caught:
                q.read_kiro(binary=str(Path(tmp)/'missing-kiro'), db_path=Path(tmp)/'missing.sqlite3',
                            endpoint='http://127.0.0.1:1/', timeout=0.2)
            self.assertTrue(caught.exception.unlinked)

    def test_read_only_database_local_server_and_bonus_filtering(self):
        captured = {}
        response = {
            'userInfo': {'email': 'kiro@example.test'},
            'nextDateReset': '2027-01-01T00:00:00Z',
            'usageBreakdownList': [{
                'displayName': 'Agentic Requests',
                'usageLimitWithPrecision': 500,
                'currentUsageWithPrecision': 125,
                'nextDateReset': '2027-02-01T00:00:00Z',
                'bonuses': [
                    {'status': 'ACTIVE', 'displayName': 'Active Bonus',
                     'usageLimitWithPrecision': 100, 'currentUsageWithPrecision': 10,
                     'expiresAt': '2027-03-01T00:00:00Z'},
                    {'status': 'INACTIVE', 'displayName': 'Inactive Bonus',
                     'usageLimitWithPrecision': 100, 'currentUsageWithPrecision': 0,
                     'expiresAt': '2027-04-01T00:00:00Z'},
                ],
            }],
        }

        class Handler(QuietHandler):
            def do_GET(self):
                captured['authorization'] = self.headers.get('Authorization')
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                captured['profileArn'] = query.get('profileArn', [None])[0]
                send_json(self, 200, response)

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp)/'data.sqlite3'
            make_kiro_db(db_path)
            before_bytes = db_path.read_bytes()
            before_mtime = db_path.stat().st_mtime_ns
            with local_http_server(Handler) as url:
                result = q.read_kiro(binary=str(Path(tmp)/'missing-kiro'), db_path=db_path,
                                     endpoint=url, timeout=2)
            self.assertEqual(db_path.read_bytes(), before_bytes)
            self.assertEqual(db_path.stat().st_mtime_ns, before_mtime)
        self.assertEqual(captured['authorization'], 'Bearer '+KIRO_SECRET)
        self.assertEqual(captured['profileArn'], KIRO_PROFILE_ARN)
        self.assertEqual(result['account'], 'kiro@example.test')
        self.assertEqual(len(result['windows']), 2)
        windows = {w['bucket']: w for w in result['windows']}
        self.assertEqual(windows['Agentic Requests']['remaining'], 75)
        self.assertEqual(windows['Active Bonus']['remaining'], 90)
        self.assertNotIn('Inactive Bonus', windows)
        self.assertGreater(windows['Agentic Requests']['resets_at'], 0)
        self.assertGreater(windows['Active Bonus']['resets_at'], 0)

    def test_database_without_token_is_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp)/'data.sqlite3'
            make_kiro_db(db_path, include_token=False)
            with self.assertRaises(q.QuotaError) as caught:
                q.read_kiro(binary=str(Path(tmp)/'missing-kiro'), db_path=db_path,
                            endpoint='http://127.0.0.1:1/', timeout=0.2)
            self.assertTrue(caught.exception.unlinked)

    def test_http_401_is_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp)/'data.sqlite3'
            make_kiro_db(db_path)
            error = q.urllib.error.HTTPError('http://127.0.0.1/', 401, 'unauthorized', {}, None)
            with patch.object(q.urllib.request, 'build_opener') as build_opener:
                build_opener.return_value.open.side_effect = error
                with self.assertRaises(q.QuotaError) as caught:
                    q.read_kiro(binary=str(Path(tmp)/'missing-kiro'), db_path=db_path,
                                endpoint='http://127.0.0.1:1/', timeout=0.2)
            self.assertTrue(caught.exception.unlinked)
            self.assertNotIn(KIRO_SECRET, str(caught.exception))

    def test_http_500_hides_token_from_error_and_manager_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp)/'data.sqlite3'
            make_kiro_db(db_path)
            errors = [q.urllib.error.HTTPError('http://127.0.0.1/', 500, 'server error', {}, None),
                      q.urllib.error.HTTPError('http://127.0.0.1/', 500, 'server error', {}, None)]
            with patch.object(q.urllib.request, 'build_opener') as build_opener:
                build_opener.return_value.open.side_effect = errors
                with self.assertRaises(q.QuotaError) as caught:
                    q.read_kiro(binary=str(Path(tmp)/'missing-kiro'), db_path=db_path,
                                endpoint='http://127.0.0.1:1/', timeout=0.2)
                manager = q.Quotas(tmp, readers={'kiro': lambda: q.read_kiro(
                    binary=str(Path(tmp)/'missing-kiro'), db_path=db_path,
                    endpoint='http://127.0.0.1:1/', timeout=0.2)},
                    account_readers={}, read_timeout=0.3)
                manager.refresh('kiro')
            exposed = [str(caught.exception), json.dumps(manager.states, ensure_ascii=False),
                       json.dumps(manager.snapshot(), ensure_ascii=False)]
            self.assertIn('HTTP 500', manager.states['kiro']['error'])
            for text in exposed:
                self.assertNotIn(KIRO_SECRET, text)
            manager.close()

    def test_connection_failure_hides_token_from_error_and_manager_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp)/'data.sqlite3'
            make_kiro_db(db_path)
            endpoint = closed_local_http_url()
            with self.assertRaises(q.QuotaError) as caught:
                q.read_kiro(binary=str(Path(tmp)/'missing-kiro'), db_path=db_path,
                            endpoint=endpoint, timeout=0.2)
            manager = q.Quotas(tmp, readers={'kiro': lambda: q.read_kiro(
                binary=str(Path(tmp)/'missing-kiro'), db_path=db_path, endpoint=endpoint, timeout=0.2)},
                account_readers={}, read_timeout=0.3)
            manager.refresh('kiro')
            exposed = [str(caught.exception), json.dumps(manager.states, ensure_ascii=False),
                       json.dumps(manager.snapshot(), ensure_ascii=False)]
            self.assertIn('额度读取失败', manager.states['kiro']['error'])
            for text in exposed:
                self.assertNotIn(KIRO_SECRET, text)
            manager.close()


class QuotaConcurrencyTests(unittest.TestCase):
    def test_devin_refresh_is_not_blocked_by_timed_out_agy_reader(self):
        release = threading.Event()
        reader_started = threading.Event()
        reader_done = threading.Event()

        def slow_agy_reader():
            reader_started.set()
            try:
                release.wait(5)
            finally:
                reader_done.set()
            return [{'bucket': 'agy', 'window': 'five_hour', 'remaining': 90, 'resets_at': 2000000000}]

        def fast_devin_reader():
            time.sleep(0.01)
            return {'account': 'devin@example.test', 'windows': [
                {'bucket': 'Devin', 'window': 'five_hour', 'remaining': 88, 'resets_at': 2000000000}]}

        with tempfile.TemporaryDirectory() as tmp:
            manager = q.Quotas(tmp, readers={'agy-a': slow_agy_reader, 'devin': fast_devin_reader},
                               account_readers={}, read_timeout=0.3)

            def wait_for_blocked_reader():
                if reader_started.is_set() and not reader_done.wait(1):
                    raise AssertionError('blocked agy reader did not exit')

            self.addCleanup(manager.close)
            self.addCleanup(wait_for_blocked_reader)
            self.addCleanup(release.set)
            manager.start()
            manager.request('agy-a')
            manager.request('devin')
            devin_state, devin_elapsed = wait_for_platform(
                manager, 'devin', lambda state: state['status'] == 'ok' and not state['refreshing'], 1)
            self.assertEqual(devin_state['status'], 'ok')
            self.assertTrue(devin_state['linked'])
            self.assertLess(devin_elapsed, 0.3)
            agy_state, _ = wait_for_platform(
                manager, 'agy-a', lambda state: state['status'] == 'error' and not state['refreshing'], 1.5)
            self.assertFalse(agy_state['linked'])
            self.assertFalse(agy_state['refreshing'])
            self.assertIn('超时', agy_state['unlinked_reason'])
            release.set()
            self.assertTrue(reader_done.wait(1))
            close_started = time.monotonic()
            manager.close()
            self.assertLess(time.monotonic()-close_started, 1)


class SnapshotNoticeTests(unittest.TestCase):
    def test_snapshot_linked_and_unlinked_reason_for_all_platforms_and_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = q.Quotas(tmp, readers={}, account_readers={})
            try:
                numeric_window = {'bucket': 'bucket', 'window': 'five_hour', 'remaining': 42, 'resets_at': 2000000000}
                empty_window = {'bucket': 'bucket', 'window': 'five_hour', 'remaining': None, 'resets_at': 2000000000}
                for platform in q.PLATFORMS:
                    with self.subTest(platform=platform):
                        state = manager.snapshot()['platforms'][platform]
                        self.assertEqual(state['status'], 'not_checked')
                        self.assertFalse(state['linked'])
                        self.assertEqual(state['unlinked_reason'], '尚未检查')

                        manager.states[platform].update(status='ok', error='', windows=[dict(numeric_window)])
                        state = manager.snapshot()['platforms'][platform]
                        self.assertTrue(state['linked'])
                        self.assertEqual(state['unlinked_reason'], '')

                        manager.states[platform].update(status='ok', error='', windows=[dict(empty_window)])
                        state = manager.snapshot()['platforms'][platform]
                        self.assertFalse(state['linked'])
                        self.assertEqual(state['unlinked_reason'], '未获取到具体额度数字')

                        manager.states[platform].update(status='unlinked', error='未链接：测试', windows=[])
                        state = manager.snapshot()['platforms'][platform]
                        self.assertFalse(state['linked'])
                        self.assertEqual(state['unlinked_reason'], '未链接：测试')

                        manager.states[platform].update(status='error', error='读取失败：测试', windows=[])
                        state = manager.snapshot()['platforms'][platform]
                        self.assertFalse(state['linked'])
                        self.assertEqual(state['unlinked_reason'], '读取失败：测试')
            finally:
                manager.close()

    def test_post_notice_supports_new_platforms_and_ignores_unknown(self):
        new_platforms = ('agy-a', 'agy-b', 'agy-c', 'agy-d', 'devin', 'kiro')
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp)/'ContextGateConsole'
            app.write_text('', encoding='utf-8')
            calls = []

            def fake_run(command, **kwargs):
                calls.append(list(command))
                return type('Result', (), {'returncode': 0})()

            with patch.object(q, 'CONSOLE_APP', app), patch.object(q.subprocess, 'run', fake_run):
                for platform in new_platforms:
                    with self.subTest(platform=platform):
                        self.assertTrue(q.post_notice(platform))
            self.assertEqual(calls, [[str(app), '--notify', platform] for platform in new_platforms])
        with patch.object(q.subprocess, 'run') as run:
            self.assertFalse(q.post_notice('unknown-platform'))
            run.assert_not_called()


class QuotasValidationTests(unittest.TestCase):
    def test_legacy_two_platform_config_is_completed_with_defaults(self):
        legacy = {'codex': dict(q.DEFAULT), 'claude': dict(q.DEFAULT)}
        validated = q.Quotas.validate(legacy)
        self.assertEqual(set(validated), set(q.PLATFORMS))
        for platform in q.PLATFORMS:
            self.assertEqual(validated[platform], q.DEFAULT)

    def test_complete_eight_platform_config_passes(self):
        prefs = complete_prefs()
        validated = q.Quotas.validate(prefs)
        self.assertEqual(set(validated), set(q.PLATFORMS))
        for platform in q.PLATFORMS:
            self.assertEqual(validated[platform], prefs[platform])

    def test_unknown_or_missing_required_platforms_are_rejected(self):
        prefs = complete_prefs()
        prefs['unknown'] = dict(q.DEFAULT)
        with self.assertRaises(ValueError):
            q.Quotas.validate(prefs)
        incomplete_configs = [
            {},
            {'codex': dict(q.DEFAULT)},
            {'claude': dict(q.DEFAULT)},
            {'codex': dict(q.DEFAULT), 'agy-a': dict(q.DEFAULT)},
        ]
        for config in incomplete_configs:
            with self.subTest(config=config):
                with self.assertRaises(ValueError):
                    q.Quotas.validate(config)

    def test_invalid_thresholds_and_intervals_are_rejected(self):
        invalid_values = {
            'five_hour_threshold': (0, 101, float('nan'), True, '12'),
            'weekly_threshold': (0, 101, float('nan'), True, '12'),
            'interval': (0, 7, 1801, True, 60.0, '60'),
        }
        for key, values in invalid_values.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    prefs = complete_prefs()
                    prefs['claude'][key] = value
                    with self.assertRaises(ValueError):
                        q.Quotas.validate(prefs)


if __name__ == '__main__':
    unittest.main()
