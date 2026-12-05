#!/usr/bin/env python3
"""Import per-request model/usage from local app logs into the shared ledger.

Covers traffic that cannot be intercepted:
- Claude Code CLI + Desktop: ~/.claude/projects/*/*.jsonl assistant entries
  carry message.model, full token usage and durationMs per API call. Subagent
  transcripts live one level deeper (projects/<proj>/<session>/subagents/
  agent-*.jsonl) and are imported too — they bypass the watch proxy exactly
  like the main session does.
- ZCode app: its own ledger ~/.zcode/cli/db/db.sqlite (model_usage) keeps one
  row per model request since 2026-09-15, including provider_id and duration_ms; the app's
  rollout model-io files are pruned after days, so the DB is the source.
- Codex CLI: ~/.codex/sessions/**/rollout-*.jsonl token_usage_record entries
  carry usage per response; the model comes from turn_context payloads.
  A session DeepAI Code launched is billed to DeepAI Code (Codex access),
  except turns whose provider is an explicit other upstream such as the
  built-in openai provider (api.openai.com), which stay on Codex.
- DeepAI Code direct calls: pi session jsonl under
  ~/.deepai-code/userdata/deepai/pi/deepai/sessions. Assistant usage is the
  measured call. Embedded cost fields are ignored; prices come from the
  shared rules.
- Cursor through DeepAI Code: provider event logs
  ~/.deepai-code/userdata/logs/provider/events*.log, run.completed usage
  only. There is no separate Cursor platform.
- Local Model Router: the read-only requests table in router.db, including
  requests whose measured usage is still NULL.
- Devin (desktop + CLI): ~/.local/share/devin/cli/sessions.db (message_nodes
  assistant rows carry generation_model, metadata.metrics with plain/output/
  cache_read/cache_creation tokens + total_time_ms, and metadata.request_id).
  Forest compactions repeat historical nodes at higher row_ids, so calls are
  deduplicated by request_id and scanned incrementally via a row_id watermark.
- Antigravity (desktop + agy CLI): brain/<conversation>/.system_generated/
  logs/transcript.jsonl is authoritative once it has produced usage rows;
  otherwise per-conversation SQLite DBs under ~/.gemini/antigravity*/
  conversations/ supply legacy transcript JSON or protobuf gen_metadata.
  Isolated instances under ~/AntigravityIsolated/instances.noindex/*/home/
  .gemini/antigravity* are discovered automatically and stamped agy-<instance>.
  Token rows are imported as-is, never estimated; live SQLite snapshots include
  committed WAL frames when present.

Accounting-only, like the watch proxies. Self-contained (no repository
imports) so the installed copy runs from ~/.local/state under LaunchAgents.
"""
import base64
import fcntl
import hashlib
from datetime import datetime, timezone
import json
import os
import re
import socket
import sqlite3
import sys
import time
import uuid
from itertools import chain
from pathlib import Path

STATE = Path(os.environ.get('CONTEXT_GATE_STATE', '~/.local/state/context-gate')).expanduser()
CLAUDE_PROJECTS = Path.home() / '.claude/projects'
ZCODE_DB = Path.home() / '.zcode/cli/db/db.sqlite'
ROUTER_DB = Path(os.environ.get(
    'ROUTER_DB', '~/Library/Application Support/com.localmodelrouter.desktop/router.db')).expanduser()
# Both connections are managed by console_zcode_sync and point at this router.
ROUTER_PROVIDER_IDS = ('local-model-router', 'lmr-claude')
CODEX_SESSIONS = Path.home() / '.codex/sessions'
_DEFAULT_ANTIGRAVITY_ROOTS = (Path.home() / '.gemini/antigravity',
                              Path.home() / '.gemini/antigravity-cli')
ANTIGRAVITY_ROOTS = _DEFAULT_ANTIGRAVITY_ROOTS
_DEFAULT_ANTIGRAVITY_ISOLATED_BASE = Path(os.environ.get(
    'ANTIGRAVITY_ISOLATED_BASE', '~/AntigravityIsolated/instances.noindex')).expanduser()
ANTIGRAVITY_ISOLATED_BASE = _DEFAULT_ANTIGRAVITY_ISOLATED_BASE
DEEPAI_PI_ROOT = Path.home() / '.deepai-code/userdata/deepai/pi/deepai/sessions'
DEEPAI_PROVIDER_LOGS = Path.home() / '.deepai-code/userdata/logs/provider'
DEVIN_DB = Path(os.environ.get('DEVIN_DB', '~/.local/share/devin/cli/sessions.db')).expanduser()
DEVIN_CACHE_DIR = Path(os.environ.get('DEVIN_CACHE_DIR', '~/.cache/devin/cli')).expanduser()
DEVIN_DB_KEY = 'devin-db-row-id'
# Muse keeps chats in the cloud; Muse appends its own usage export here (one JSON
# object per line: id, at, model, input_tokens, output_tokens). No cache data.
MUSE_USAGE = Path(os.environ['MUSE_USAGE']).expanduser() if 'MUSE_USAGE' in os.environ else None
# Codex's built-in "openai" provider is api.openai.com. openai_token_sharing
# is DeepAI Code's Codex subscription-sharing route.
FOREIGN_CODEX_PROVIDERS = {'openai'}
DEEPAI_CODEX_PROVIDERS = {'openai_token_sharing'}
DEEPAI_CODEX_RECLASS_KEY = 'deepai-codex-reclass-v1'
DEEPAI_ACCESS = ('codex', 'cursor', 'direct')
ANTIGRAVITY_DISPLAY_MODELS = {
    'Claude Opus 4.6 (Thinking)': 'claude-opus-4-6-thinking',
    'Claude Sonnet 4.6 (Thinking)': 'claude-sonnet-4-6',
    'Claude Sonnet 4.6': 'claude-sonnet-4-6',
    'Gemini 3.8 Flash (High)': 'gemini-3.8-flash-high',
    'Gemini 3.8 Flash (Medium)': 'gemini-3.8-flash-medium',
    'Gemini 3.8 Flash (Low)': 'gemini-3.8-flash-low',
    'Gemini 4 Neon (High)': 'gemini-4-neon-high',
    'Gemini 4 Neon (Medium)': 'gemini-4-neon-medium',
    'Gemini 4 Neon (Low)': 'gemini-4-neon-low',
    'Gemini 4 Carbon (High)': 'gemini-4-carbon-high',
    'Gemini 4 Carbon (Medium)': 'gemini-4-carbon-medium',
    'Gemini 4 Carbon (Low)': 'gemini-4-carbon-low',
    'Gemini 4 Argon (High)': 'gemini-4-argon-high',
    'Gemini 4 Argon (Medium)': 'gemini-4-argon-medium',
    'Gemini 4 Argon (Low)': 'gemini-4-argon-low',
    'Gemini 4 Hydrogen (High)': 'gemini-4-hydrogen-high',
    'Gemini 4 Hydrogen (Medium)': 'gemini-4-hydrogen-medium',
    'Gemini 4 Hydrogen (Low)': 'gemini-4-hydrogen-low',
    'GPT-OSS 120B (Medium)': 'gpt-oss-120b-medium',
}
# gen_metadata stores some model ids truncated with a trailing '-n' marker
# (e.g. 'gemini-3.8-flash-n'); the effort suffix only exists in the display
# name, so these normalize to the bare model id. Protobuf-era ids carry a
# '-tiered'/'-trial' serving suffix instead; both normalize to the public
# model id so pricing/display keep working.
ANTIGRAVITY_MODEL_ALIASES = {'gemini-3.8-flash-n': 'gemini-3.8-flash',
                             'gemini-3.8-flash-tiered': 'gemini-3.8-flash',
                             'gemini-4-neon-tiered': 'gemini-4-neon',
                             'gemini-4-neon-trial': 'gemini-4-neon',
                             'gemini-4-carbon-tiered': 'gemini-4-carbon',
                             'gemini-4-carbon-trial': 'gemini-4-carbon',
                             'gemini-4-argon-tiered': 'gemini-4-argon',
                             'gemini-4-argon-trial': 'gemini-4-argon',
                             'gemini-4-hydrogen-tiered': 'gemini-4-hydrogen',
                             'gemini-4-hydrogen-trial': 'gemini-4-hydrogen'}


def muse_usage_path():
    return MUSE_USAGE if MUSE_USAGE is not None else STATE / 'imports/muse-usage.jsonl'


def _normalize_antigravity_model(name):
    if not isinstance(name, str):
        return None
    cleaned = name.strip()
    if not cleaned:
        return None
    display = ANTIGRAVITY_DISPLAY_MODELS.get(cleaned)
    if display is not None:
        return display
    generic = re.fullmatch(
        r'Gemini\s+([0-9]+(?:\.[0-9]+)?)\s+([A-Za-z0-9][A-Za-z0-9 .-]*?)\s*\((High|Medium|Low|Thinking)\)',
        cleaned)
    if generic:
        version, model_name, effort = generic.groups()
        slug = re.sub(r'\s+', '-', model_name.strip().lower())
        return f'gemini-{version}-{slug}-{effort.lower()}'
    return ANTIGRAVITY_MODEL_ALIASES.get(cleaned, cleaned)


_ANTIGRAVITY_MODEL_ENUM = re.compile(r'model_enum\s*.{0,4}?(MODEL_[A-Z0-9_]+)', re.S)
_ANTIGRAVITY_LAST_STEP = re.compile(r'last_step_index\s*.{0,4}?(\d+)', re.S)
_ANTIGRAVITY_GEN_MODEL = re.compile(
    r'(claude-opus-[a-z0-9.\-]+|claude-sonnet-[a-z0-9.\-]+|gemini-[a-z0-9.\-]+|gpt-oss-[a-z0-9.\-]+)')
_ANTIGRAVITY_GEN_DISPLAY = re.compile(
    r'((?:Claude (?:Opus|Sonnet)|Gemini|GPT-OSS)[ -~]{0,40}?\((?:Thinking|High|Medium|Low)\))')
ZCODE_DB_KEY = 'zcode-db-completed-ms'
ZCODE_PROVIDER_BACKFILL_KEY = 'zcode-provider-id-backfill-v1'
# Completed rows can appear (running→completed) after started_at; re-scan a
# lookback window so late completions are not missed past the watermark.
ZCODE_DB_LOOKBACK_MS = 3_600_000


def load_rules():
    rules = []
    try:
        user = json.loads((STATE / 'prices.json').read_text()).get('rules')
        if isinstance(user, list):
            rules = [r for r in user if isinstance(r, dict) and isinstance(r.get('match'), str)]
    except (OSError, ValueError):
        pass
    for rule in rules:
        for key in ('input', 'output', 'cache_read', 'cache_write'):
            value = rule.get(key)
            rule[key] = max(0.0, float(value)) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
        if rule.get('input') is None:
            continue
        rule['input'] = rule['input'] or 0.0
        rule['cache_read'] = rule['cache_read'] if rule.get('cache_read') is not None else round(rule['input'] * 0.1, 6)
        rule['cache_write'] = rule['cache_write'] if rule.get('cache_write') is not None else round(rule['input'] * 1.25, 6)
        rule['output'] = rule['output'] or 0.0
    return [r for r in rules if r.get('input') is not None]


def open_ledger():
    connection = sqlite3.connect(STATE / 'tokens.sqlite3', timeout=30)
    connection.execute('PRAGMA busy_timeout = 30000')
    connection.execute('PRAGMA journal_mode=WAL')
    connection.execute('PRAGMA synchronous=NORMAL')
    connection.execute('BEGIN IMMEDIATE')
    connection.execute('CREATE TABLE IF NOT EXISTS turns (id TEXT PRIMARY KEY, at REAL, platform TEXT, sent INTEGER, before_est INTEGER, after_est INTEGER, jev_est INTEGER, actual_input INTEGER, actual_output INTEGER, cached INTEGER, exit_code INTEGER)')
    connection.execute('CREATE INDEX IF NOT EXISTS idx_turns_at ON turns(at)')
    cols = {r[1] for r in connection.execute('PRAGMA table_info(turns)')}
    for name, kind in (('ready', 'INTEGER'), ('jev_actual_input', 'INTEGER'), ('jev_actual_output', 'INTEGER'), ('model', 'TEXT'), ('cache_creation', 'INTEGER'), ('duration_ms', 'REAL'), ('provider_id', 'TEXT'), ('account', 'TEXT'), ('kiro_credits', 'REAL'), ('context_usage_percent', 'REAL')):
        if name not in cols:
            connection.execute(f'ALTER TABLE turns ADD COLUMN {name} {kind}')
    connection.execute('CREATE INDEX IF NOT EXISTS idx_turns_plat_at ON turns(platform, at)')
    connection.execute('CREATE INDEX IF NOT EXISTS idx_turns_plat_acct_at ON turns(platform, account, at)')
    return connection


def claude_account():
    """Current Claude Code account label (email preferred); None when unknown."""
    try:
        data = json.loads((Path.home() / '.claude.json').read_text())
    except (OSError, ValueError):
        return None
    oauth = data.get('oauthAccount') if isinstance(data.get('oauthAccount'), dict) else {}
    for key in ('emailAddress', 'email'):
        value = oauth.get(key)
        if isinstance(value, str) and '@' in value:
            return value
    user = data.get('userID')
    return str(user) if isinstance(user, (str, int)) and user else None


def codex_account():
    """Current Codex CLI account label from the local auth file; never a token value."""
    try:
        tokens = json.loads((Path.home() / '.codex/auth.json').read_text()).get('tokens')
    except (OSError, ValueError):
        return None
    if not isinstance(tokens, dict):
        return None
    id_token = tokens.get('id_token')
    if isinstance(id_token, str) and id_token.count('.') >= 2:
        try:
            payload = id_token.split('.')[1]
            payload += '=' * (-len(payload) % 4)
            claims = json.loads(base64.urlsafe_b64decode(payload))
            for key in ('email', 'preferred_username'):
                value = claims.get(key)
                if isinstance(value, str) and value:
                    return value
        except ValueError:
            pass
    for key in ('account_id', 'email'):
        value = tokens.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def devin_account():
    """Current Devin account email from the cached user_status protobuf; None when unknown."""
    if not DEVIN_CACHE_DIR.is_dir():
        return None
    candidates = []
    for path in DEVIN_CACHE_DIR.glob('user_status.*.bin'):
        try:
            if path.is_file():
                candidates.append((path.stat().st_mtime_ns, path))
        except OSError:
            continue
    for _, path in sorted(candidates, reverse=True):
        try:
            payload_b64 = json.loads(path.read_text()).get('payload')
            if not isinstance(payload_b64, str) or not payload_b64:
                continue
            raw = base64.b64decode(payload_b64)
        except (OSError, ValueError):
            continue
        for field_no, wire, value in _pb_fields(raw):
            if field_no == 7 and wire == 2:
                text = _pb_text(value)
                if isinstance(text, str) and '@' in text:
                    return text.strip()
    return None


def existing_fingerprints(connection):
    """Two dedup layers. External: watch/gateway rows only — identical nearby
    calls from any import source must not double-count them, while re-parses
    (same row id) still update via REPLACE. All: every ledger row — used only
    by sources whose requests may also exist under a retired source's row id
    (zcode db vs the old model-io imports)."""
    fingerprints={'external':{},'all':{}}
    for row_id, at, platform, model, actual_input, actual_output, provider_id in connection.execute('SELECT id,at,platform,model,actual_input,actual_output,provider_id FROM turns WHERE sent=1'):
        if None in (at, actual_input, actual_output):
            continue
        key=(platform, model, actual_input, actual_output)
        fingerprints['all'].setdefault(key, []).append((at, row_id, provider_id))
        if not row_id.startswith('imp-'):
            fingerprints['external'].setdefault(key, []).append((at, row_id, provider_id))
    return fingerprints


def is_duplicate(fingerprints, platform, model, at, actual_input, actual_output, record_id, dedup_all=False, provider_id=None):
    layers=('external','all') if dedup_all else ('external',)
    for layer in layers:
        for other_at, other_id, other_provider_id in fingerprints[layer].get((platform, model, actual_input, actual_output), ()):
            if other_id == record_id:
                continue
            if (record_id.startswith('imp-zcode-') and other_id.startswith('imp-zcode-') and
                    provider_id is not None and other_provider_id is not None):
                continue
            if abs(other_at - at) <= 600:
                return True
    return False


def parse_iso(text):
    try:
        import calendar
        base, _, frac = text.partition('.')
        # Antigravity stamps are '...Z' with no fractional part; strptime
        # rejects the trailing Z, so only strip it when there is no fraction.
        epoch = calendar.timegm(time.strptime(base[:-1] if not frac and base.endswith('Z') else base, '%Y-%m-%dT%H:%M:%S'))
        return epoch + float('0.' + frac[:-1]) if frac else float(epoch)
    except (ValueError, AttributeError):
        return None


def iter_new_text(path, offsets):
    """Yield decoded text of the not-yet-processed tail of a log file."""
    try:
        size = path.stat().st_size
    except OSError:
        return
    start = offsets.get(str(path), 0)
    if size < start:
        start = 0
    if size == start:
        return
    try:
        with open(path, 'rb') as file:
            file.seek(start)
            tail = file.read(size - start)
        # A live writer can leave a partial JSON/UTF-8 line at EOF. Only
        # advance through complete records so the next run retries that tail.
        end = tail.rfind(b'\n') + 1
        if not end:
            return
        offsets[str(path)] = start + end
        yield tail[:end].decode('utf-8', errors='replace')
    except OSError:
        return


def claude_entries(text):
    """Yield deduplicated per-API-call entries from Claude Code transcript lines.

    Claude Code writes one assistant JSONL line per content block (thinking,
    text, tool_use) sharing (message.id, requestId) with slightly different
    timestamps; key by message/request ID when present so blocks collapse into
    one ledger row and keep the highest non-zero token usage.
    """
    by_key = {}
    for line in text.splitlines():
        if '"type":"assistant"' not in line.replace(' ', ''):
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get('type') != 'assistant':
            continue
        message = entry.get('message') or {}
        usage = message.get('usage') or {}
        model = message.get('model')
        plain = usage.get('input_tokens')
        if not isinstance(model, str) or not isinstance(plain, int) or plain < 0:
            continue
        if model == '<synthetic>':
            continue
        creation = usage.get('cache_creation_input_tokens') or 0
        read = usage.get('cache_read_input_tokens') or 0
        output = usage.get('output_tokens') or 0
        duration = entry.get('durationMs')
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration < 0:
            duration = None
        at = parse_iso(entry.get('timestamp') or '')
        if at is None:
            continue
        msg_id = str(message.get('id') or '')
        req_id = str(entry.get('requestId') or '')
        key = f'{msg_id}|{req_id}' if (msg_id or req_id) else f'||{at}'
        input_total = plain + creation + read
        row = (at, model, input_total, output, read, creation, duration, key)
        prev = by_key.get(key)
        if prev is None or (input_total + output, input_total, output, duration is not None) > (
                prev[2] + prev[3], prev[2], prev[3], prev[6] is not None):
            by_key[key] = row
    yield from by_key.values()


def _nonneg_int(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _count(value):
    """Missing counts as 0. A present but unusable value is an error (None)."""
    if value is None:
        return 0
    return _nonneg_int(value)


def _route_text(value, limit=300):
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value[:limit] if value else None


def _route_fields(payload):
    """Pull originator, model provider and base URL out of one Codex payload."""
    if not isinstance(payload, dict):
        return None, None, None
    settings = payload.get('thread_settings') if isinstance(payload.get('thread_settings'), dict) else {}
    origin = _route_text(payload.get('originator'), 80)
    provider = None
    for source in (payload, settings):
        for key in ('model_provider_id', 'model_provider'):
            value = _route_text(source.get(key), 80)
            if value:
                provider = value
                break
        if provider:
            break
    base = None
    for source in (payload, settings):
        for key in ('base_url', 'baseUrl', 'openai_base_url'):
            value = _route_text(source.get(key))
            if value:
                base = value
                break
        if base:
            break
    return origin, provider, base


def codex_bill_target(originator, model_provider, base_url=None):
    """Return (platform, provider_id) for one Codex turn.

    DeepAI Code sessions bill to deepai with access 'codex'. An explicit other
    upstream — the built-in openai provider, or a base URL on api.openai.com —
    stays on Codex even when DeepAI Code launched the session.
    """
    provider = (model_provider or '').strip().lower()
    host = (base_url or '').lower()
    if 'api.openai.com' in host or provider in FOREIGN_CODEX_PROVIDERS:
        return 'codex', None
    if (originator or '') == 'DeepAI Code' or provider in DEEPAI_CODEX_PROVIDERS or provider.startswith('deepai'):
        return 'deepai', 'codex'
    return 'codex', None


def codex_file_may_bill_deepai(route):
    if not isinstance(route, dict):
        return False
    origin = route.get('originator') or ''
    provider = (route.get('provider') or '').strip().lower()
    return origin == 'DeepAI Code' or provider in DEEPAI_CODEX_PROVIDERS or provider.startswith('deepai')


def peek_codex_route(path):
    """Route from the first record. None when the file cannot be read."""
    try:
        with path.open('r', errors='replace') as handle:
            line = handle.readline()
    except OSError:
        return None
    try:
        entry = json.loads(line)
    except ValueError:
        return {}
    payload = entry.get('payload') if isinstance(entry, dict) else None
    origin, provider, base = _route_fields(payload)
    return {'originator': origin, 'provider': provider, 'base_url': base}


def _merge_route(route, origin, provider, base):
    route = dict(route or {})
    if origin:
        route['originator'] = origin
    if provider:
        route['provider'] = provider
    if base:
        route['base_url'] = base
    return route


def codex_routed_entries(text, known_model=None, known_route=None):
    """Like codex_entries, plus the billing platform of each usage record.

    Entries are 10-tuples: the usual 8 fields, then platform and provider_id.
    known_route is the originator/provider/base_url seen in earlier chunks.
    """
    model = known_model
    route = dict(known_route or {})
    entries = []
    for line in text.splitlines():
        if ('"token_usage_record"' not in line and '"turn_context"' not in line
                and '"session_meta"' not in line and '"thread_settings_applied"' not in line):
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        payload = entry.get('payload') if isinstance(entry.get('payload'), dict) else {}
        kind = entry.get('type')
        if kind == 'session_meta' or payload.get('type') == 'thread_settings_applied':
            origin, provider, base = _route_fields(payload if kind == 'session_meta' else payload)
            if kind != 'session_meta':
                origin = None
            route = _merge_route(route, origin, provider, base)
            continue
        if kind == 'turn_context':
            value = payload.get('model')
            if isinstance(value, str) and value:
                model = value
            continue
        usage = payload.get('usage')
        response_id = payload.get('response_id')
        at = parse_iso(entry.get('timestamp') or '')
        if not isinstance(usage, dict) or not response_id or at is None:
            continue
        input_total = usage.get('input_tokens')
        if not isinstance(input_total, int) or isinstance(input_total, bool) or input_total < 0:
            continue
        platform, provider_id = codex_bill_target(route.get('originator'), route.get('provider'), route.get('base_url'))
        entries.append((at, model, input_total, usage.get('output_tokens') or 0,
                        usage.get('cached_input_tokens') or 0, usage.get('cache_write_input_tokens') or 0,
                        None, str(response_id), platform, provider_id))
    return entries, model, route


def codex_entries(text, known_model=None):
    """Return ([entries], last_model_seen) for one chunk of a rollout file.

    Entries are (at, model, input, output, cached, creation, duration, key)
    tuples. The model lives in turn_context payloads that precede each turn's
    usage records; known_model seeds chunks that start mid-turn.
    """
    entries, model, _route = codex_routed_entries(text, known_model)
    return [entry[:8] for entry in entries], model


def _muse_time(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        return float(value) / 1000 if value > 1e12 else float(value)
    if not isinstance(value, str) or not value:
        return None
    try:
        stamp = datetime.fromisoformat(value[:-1] + '+00:00' if value.endswith('Z') else value)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.timestamp()


def muse_entries(text):
    """Rows from Muse's own usage export. Lines without id/time/tokens are skipped."""
    entries = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict):
            continue
        key = row.get('id')
        plain = _nonneg_int(row.get('input_tokens'))
        output = _nonneg_int(row.get('output_tokens'))
        at = _muse_time(row.get('at'))
        if key in (None, '') or at is None or (plain is None and output is None):
            continue
        model = row.get('model') if isinstance(row.get('model'), str) and row.get('model') else 'muse'
        entries.append((at, model, plain, output, None, None, None, str(key)))
    return entries


def deepai_direct_entries(text):
    """Assistant turns from a DeepAI Code pi session. Input includes cache."""
    entries = []
    for line in text.splitlines():
        if '"usage"' not in line or '"assistant"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        message = entry.get('message') if isinstance(entry.get('message'), dict) else None
        if not message or message.get('role') != 'assistant':
            continue
        usage = message.get('usage') if isinstance(message.get('usage'), dict) else None
        if not usage:
            continue
        plain = _nonneg_int(usage.get('input') if 'input' in usage else usage.get('input_tokens'))
        output = _count(usage.get('output') if 'output' in usage else usage.get('output_tokens'))
        cached = _count(usage.get('cacheRead') if 'cacheRead' in usage else usage.get('cache_read_input_tokens'))
        creation = _count(usage.get('cacheWrite') if 'cacheWrite' in usage else usage.get('cache_creation_input_tokens'))
        if plain is None or None in (output, cached, creation):
            continue
        model = message.get('model') or message.get('responseModel')
        if not isinstance(model, str) or not model:
            continue
        at = parse_iso(entry.get('timestamp') or '')
        if at is None:
            continue
        duration = message.get('durationMs')
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration < 0:
            duration = None
        key = str(message.get('responseId') or '') + '|' + str(entry.get('id') or '')
        if key == '|':
            continue
        entries.append((at, model, plain + cached + creation, output, cached, creation, duration, key))
    return entries


_LOG_STAMP = re.compile(r'^\[(\d{4}-\d{2}-\d{2}T[^\]]+)\]')


def deepai_cursor_entries(text):
    """Completed Cursor runs recorded by DeepAI Code. No separate Cursor ledger."""
    entries = []
    for line in text.splitlines():
        if 'run.completed' not in line or ('"provider":"cursor"' not in line and '"provider": "cursor"' not in line):
            continue
        stamp = _LOG_STAMP.match(line)
        marker = line.find('NTIVE:')
        if stamp is None or marker < 0:
            continue
        try:
            event = json.loads(line[marker + len('NTIVE:'):].strip())
        except ValueError:
            continue
        if event.get('provider') != 'cursor':
            continue
        payload = (event.get('event') or {}).get('payload') if isinstance(event.get('event'), dict) else None
        if not isinstance(payload, dict) or payload.get('type') != 'run.completed':
            continue
        result = payload.get('result') if isinstance(payload.get('result'), dict) else {}
        usage = result.get('usage') if isinstance(result.get('usage'), dict) else None
        if not usage:
            continue
        plain = _nonneg_int(usage.get('inputTokens'))
        output = _count(usage.get('outputTokens'))
        cached = _count(usage.get('cacheReadTokens'))
        creation = _count(usage.get('cacheWriteTokens'))
        if plain is None or None in (output, cached, creation):
            continue
        model = None
        model_info = result.get('model')
        if isinstance(model_info, dict) and isinstance(model_info.get('id'), str) and model_info.get('id'):
            model = model_info['id']
        elif isinstance(model_info, str) and model_info:
            model = model_info
        if not model:
            model = 'cursor-unknown'
        # Cursor's catalog slug "default" is Auto, not an unnamed model.
        # Price rules match Auto / cursor-auto / default to the Grok 4.7 rate.
        elif model.strip().lower() in ('default', 'auto', 'cursor-auto'):
            model = 'Auto'
        at = parse_iso(stamp.group(1))
        if at is None:
            continue
        duration = result.get('durationMs')
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration < 0:
            duration = None
        key = str(result.get('requestId') or result.get('id') or '')
        if not key:
            continue
        exit_code = 0 if result.get('status') == 'finished' else 1
        entries.append((at, model, plain + cached + creation, output, cached, creation, duration, key, exit_code))
    return entries


def zcode_db_rows(watermark_ms):
    """Completed model_usage rows finished after the watermark (ms epoch)."""
    if not ZCODE_DB.is_file():
        return
    try:
        db = sqlite3.connect('file:' + str(ZCODE_DB) + '?mode=ro', uri=True, timeout=2)
    except sqlite3.Error:
        return
    try:
        has_provider_id = 'provider_id' in {row[1] for row in db.execute('PRAGMA table_info(model_usage)')}
        provider_column = 'provider_id' if has_provider_id else 'NULL'
        cursor = db.execute(
            'SELECT id, model_id, started_at, completed_at, duration_ms, input_tokens, output_tokens,'
            f' cache_read_input_tokens, cache_creation_input_tokens, {provider_column} FROM model_usage'
            " WHERE status='completed' AND COALESCE(completed_at, started_at) > ?"
            ' ORDER BY COALESCE(completed_at, started_at)', (watermark_ms - ZCODE_DB_LOOKBACK_MS,))
        for row in cursor:
            row_id, model, started, completed, duration, input_total, output, read, creation, provider_id = row
            if not model or not isinstance(input_total, int) or input_total < 0:
                continue
            at = (completed or started) / 1000.0
            duration = float(duration) if isinstance(duration, (int, float)) and not isinstance(duration, bool) and duration >= 0 else None
            marker = int(completed or started)
            yield at, model, input_total, output or 0, read or 0, creation or 0, duration, row_id, marker, provider_id
    except sqlite3.Error:
        return
    finally:
        db.close()


def _devin_model(meta):
    model = meta.get('generation_model')
    if isinstance(model, str) and model.strip():
        return model.strip()
    for dim in meta.get('response_dimensions') or ():
        if isinstance(dim, dict) and dim.get('uid') == 'model':
            value = ((dim.get('kind') or {}).get('Metric') or {}).get('value')
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def devin_db_rows(watermark_row_id=0):
    """Deduplicated per-API-call entries from Devin's sessions.db after watermark row_id.

    Returns (entries, new_watermark). Compactions re-save prior nodes at higher
    row_ids with identical request_id, model, and metrics, so we deduplicate by
    request_id and only scan row_id > watermark in O(new rows).
    """
    safe_mark = watermark_row_id if isinstance(watermark_row_id, int) and not isinstance(watermark_row_id, bool) and watermark_row_id >= 0 else 0
    if not DEVIN_DB.is_file():
        return [], safe_mark
    try:
        db = sqlite3.connect(DEVIN_DB.resolve().as_uri() + '?mode=ro', uri=True, timeout=2)
    except sqlite3.Error:
        return [], safe_mark
    try:
        db.execute('BEGIN')
        row = db.execute('SELECT COALESCE(MAX(row_id), 0) FROM message_nodes').fetchone()
        max_row_id = int(row[0]) if row and row[0] is not None else 0
        start_after = safe_mark if safe_mark <= max_row_id else 0
        if start_after >= max_row_id:
            return [], max_row_id
        entries = []
        seen_keys = set()
        for row_id, session_id, node_created_at, raw_msg in db.execute(
                'SELECT row_id, session_id, created_at, chat_message FROM message_nodes '
                'WHERE row_id > ? ORDER BY row_id', (start_after,)):
            if not isinstance(raw_msg, str) or '"assistant"' not in raw_msg or '"metrics"' not in raw_msg:
                continue
            try:
                msg = json.loads(raw_msg)
            except ValueError:
                continue
            if not isinstance(msg, dict) or msg.get('role') != 'assistant':
                continue
            meta = msg.get('metadata')
            metrics = meta.get('metrics') if isinstance(meta, dict) else None
            if not isinstance(metrics, dict):
                continue
            plain = _nonneg_int(metrics.get('input_tokens'))
            output = _count(metrics.get('output_tokens'))
            cached = _count(metrics.get('cache_read_tokens'))
            creation = _count(metrics.get('cache_creation_tokens'))
            if plain is None or None in (output, cached, creation):
                continue
            model = _devin_model(meta)
            if not model:
                continue
            at = parse_iso(meta.get('created_at') or '')
            if at is None and isinstance(node_created_at, (int, float)) and not isinstance(node_created_at, bool) and node_created_at > 0:
                at = float(node_created_at)
            if at is None:
                continue
            duration = metrics.get('total_time_ms')
            if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration < 0:
                duration = None
            else:
                duration = float(duration)
            req_id = meta.get('request_id')
            msg_id = msg.get('message_id')
            if isinstance(req_id, str) and req_id:
                key = req_id
            elif isinstance(msg_id, str) and msg_id:
                key = msg_id
            else:
                key = f'{session_id}|{row_id}'
            if key in seen_keys:
                continue
            seen_keys.add(key)
            entries.append((at, model, plain + cached + creation, output, cached, creation, duration, key))
        return entries, max_row_id
    except sqlite3.Error:
        return [], safe_mark
    finally:
        db.close()


def antigravity_host_account():
    override = os.environ.get('ANTIGRAVITY_HOST_ACCOUNT')
    if isinstance(override, str) and override.strip():
        return override.strip()
    try:
        nodename = os.uname().nodename.lower()
    except (AttributeError, OSError):
        nodename = ''
    if 'macbook' in nodename:
        return 'agy-macbook'
    if 'mini' in nodename:
        return 'agy-mini'
    slug = re.sub(r'[^a-z0-9_-]', '', nodename.split('.', 1)[0])
    return f'agy-{slug}' if slug else 'agy-local'


def discover_antigravity_sources(roots=None, isolated_base=None):
    sources = []
    seen = set()
    target_roots = ANTIGRAVITY_ROOTS if roots is None else roots
    for root in target_roots:
        try:
            root = Path(root)
            if not root.is_dir():
                continue
            resolved = root.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        sources.append((root, antigravity_host_account()))
    scan_isolated = ((isolated_base is not None) or
                     (ANTIGRAVITY_ISOLATED_BASE != _DEFAULT_ANTIGRAVITY_ISOLATED_BASE) or
                     (tuple(ANTIGRAVITY_ROOTS) == _DEFAULT_ANTIGRAVITY_ROOTS))
    if scan_isolated:
        base = (Path(isolated_base).expanduser() if isolated_base is not None
                else Path(ANTIGRAVITY_ISOLATED_BASE).expanduser())
        try:
            candidates = sorted(base.glob('*/home/.gemini/antigravity*')) if base.is_dir() else []
        except OSError:
            candidates = []
        for root_dir in candidates:
            try:
                if not root_dir.is_dir():
                    continue
                instance_name = root_dir.relative_to(base).parts[0]
                resolved = root_dir.resolve()
            except (OSError, ValueError, IndexError):
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            sources.append((root_dir, f'agy-{instance_name}'))
    return sources


def _antigravity_transcripts_by_conv(ag_root):
    transcript_by_conv = {}
    try:
        brain = ag_root / 'brain'
        if brain.is_dir():
            for conv_dir in sorted(brain.iterdir()):
                try:
                    if not conv_dir.is_dir():
                        continue
                    logs_dir = conv_dir / '.system_generated' / 'logs'
                    chosen = None
                    transcript = logs_dir / 'transcript.jsonl'
                    if transcript.is_file():
                        chosen = transcript
                    else:
                        transcript_full = logs_dir / 'transcript_full.jsonl'
                        if transcript_full.is_file():
                            chosen = transcript_full
                    if chosen is not None:
                        transcript_by_conv[conv_dir.name] = chosen
                except OSError:
                    continue
    except OSError:
        pass
    return transcript_by_conv


def _antigravity_model_of(gen_texts, step_index):
    """Model of the generation whose last_step_index first covers step_index.

    gen_texts are (last_step_index, raw_text) pairs sorted by last_step_index.
    Per-generation metadata carries its own model: a display name (Claude /
    GPT-OSS), a gemini-* id, or a MODEL_PLACEHOLDER enum with the display
    name next to it. Returns None when attribution is unknown."""
    for last_step, text in gen_texts:
        if last_step is None or step_index > last_step:
            continue
        display = _ANTIGRAVITY_GEN_DISPLAY.search(text)
        if display:
            return _normalize_antigravity_model(display.group(1))
        found = _ANTIGRAVITY_GEN_MODEL.search(text)
        if found:
            return _normalize_antigravity_model(found.group(1))
        enum = _ANTIGRAVITY_MODEL_ENUM.search(text)
        return enum.group(1) if enum else None
    return None


def antigravity_transcript_lines(text, conv_id):
    """Yield exact PLANNER_RESPONSE usage rows from transcript.jsonl text."""
    seen = set()
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        if entry.get('type') != 'PLANNER_RESPONSE':
            continue
        if entry.get('status') not in (None, 'DONE', 'CANCELED'):
            continue
        plain = _nonneg_int(entry.get('input_tokens'))
        output = _count(entry.get('output_tokens'))
        read = _count(entry.get('cache_read_tokens'))
        creation = _count(entry.get('cache_creation_tokens', entry.get('cache_write_tokens')))
        step_index = _nonneg_int(entry.get('step_index'))
        created_at_raw = entry.get('created_at')
        if (plain is None or output is None or read is None or creation is None or
                step_index is None or not isinstance(created_at_raw, str) or not created_at_raw):
            continue
        at = parse_iso(created_at_raw)
        if at is None:
            continue
        total_input = plain + read + creation
        model = _normalize_antigravity_model(entry.get('model')) or 'antigravity-unknown'
        key = f'{conv_id}|{step_index}|{created_at_raw}'
        if key in seen:
            continue
        seen.add(key)
        yield (at, model, total_input, output, read, creation, None, key)


def antigravity_transcript_entries(path, conv_id=None, offsets=None):
    """Read a transcript wholly or incrementally, tracking liveness in offsets."""
    path = Path(path)
    if conv_id is None:
        if path.parent.name == 'logs' and path.parent.parent.name == '.system_generated':
            conv_id = path.parent.parent.parent.name
        else:
            conv_id = path.stem
    if offsets is None:
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            return
        yield from antigravity_transcript_lines(text, conv_id)
        return
    active_key = 'ag-transcript-active:' + str(path)
    try:
        size = path.stat().st_size
    except OSError:
        return
    start = offsets.get(str(path), 0)
    if size < start:
        offsets.pop(active_key, None)
    produced = False
    for text in iter_new_text(path, offsets):
        for row in antigravity_transcript_lines(text, conv_id):
            produced = True
            yield row
    if produced:
        offsets[active_key] = True


def _pb_varint(data, pos):
    value = 0
    shift = 0
    while pos < len(data):
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, pos
        shift += 7
        if shift > 63:
            break
    return None, pos


def _pb_fields(data):
    """Yield (field_no, wire_type, value) for one protobuf message.

    Deliberately dependency-free and total: malformed tails simply end the
    iteration instead of raising, so a partial live DB can never break import."""
    pos = 0
    while pos < len(data):
        tag, pos = _pb_varint(data, pos)
        if tag is None:
            return
        field_no, wire = tag >> 3, tag & 7
        if field_no <= 0:
            return
        if wire == 0:
            value, pos = _pb_varint(data, pos)
            if value is None:
                return
            yield field_no, wire, value
        elif wire == 2:
            length, pos = _pb_varint(data, pos)
            if length is None or pos + length > len(data):
                return
            yield field_no, wire, bytes(data[pos:pos + length])
            pos += length
        elif wire == 1:
            if pos + 8 > len(data):
                return
            yield field_no, wire, bytes(data[pos:pos + 8])
            pos += 8
        elif wire == 5:
            if pos + 4 > len(data):
                return
            yield field_no, wire, bytes(data[pos:pos + 4])
            pos += 4
        else:
            return


def _pb_get(data, path):
    """All values at a nested field path; length-delimited levels only descend
    into sub-messages, varint leaves return ints."""
    current = [data]
    for depth, wanted in enumerate(path):
        following = []
        last = depth == len(path) - 1
        for blob in current:
            if not isinstance(blob, (bytes, bytearray)):
                continue
            for field_no, wire, value in _pb_fields(bytes(blob)):
                if field_no != wanted:
                    continue
                if last or wire == 2:
                    following.append(value)
        current = following
    return current


def _pb_text(value):
    if isinstance(value, (bytes, bytearray)):
        try:
            return bytes(value).decode('utf-8')
        except UnicodeDecodeError:
            return None
    return value if isinstance(value, str) else None


def _antigravity_proto_model(data):
    """Per-generation model from protobuf gen_metadata (field 1.19 id, else the
    field 1.20 key/value pair 'model_enum'). Mirrors the text-path fallbacks."""
    model_id = _pb_text((_pb_get(data, (1, 19)) or [None])[0])
    if model_id:
        found = _ANTIGRAVITY_GEN_MODEL.search(model_id)
        if found:
            return _normalize_antigravity_model(found.group(1))
        return _normalize_antigravity_model(model_id) or model_id
    for pair in _pb_get(data, (1, 20)):
        kv = {}
        for field_no, wire, value in _pb_fields(pair):
            if wire == 2 and field_no in (1, 2):
                kv[field_no] = _pb_text(value)
        if kv.get(1) == 'model_enum' and kv.get(2):
            return _normalize_antigravity_model(kv[2]) or kv[2]
    return None


def _antigravity_proto_entries(path, db):
    """Yield usage rows from protobuf gen_metadata when transcript JSON is absent.

    field 1.4 = usage (2: plain input, 3: output). Modern rows carry exact
    cache-read tokens in field 5 (or mark the new format with field 9), and
    field 3 already includes thinking. Legacy rows have neither field 5 nor 9;
    for those, 1.9.10.1 is the cumulative context size and field 10 is the
    separate thinking count. Calls are dated only by real steps.metadata
    timestamps: matching plain-input sizes FIFO, then last_step_index + 1 or
    last_step_index. Cache creation is not stored separately and stays 0."""
    try:
        step_sizes = {}
        size_cursors = {}
        step_by_idx = {}
        for idx, metadata in db.execute('SELECT idx, metadata FROM steps WHERE metadata IS NOT NULL ORDER BY idx'):
            if not isinstance(metadata, (bytes, bytearray)):
                continue
            starts = _pb_get(bytes(metadata), (1, 1))
            sizes = _pb_get(bytes(metadata), (9, 2))
            if starts and isinstance(starts[0], int):
                step_by_idx[idx] = starts[0]
                if sizes and isinstance(sizes[0], int):
                    step_sizes.setdefault(sizes[0], []).append(starts[0])
        for (data,) in db.execute('SELECT data FROM gen_metadata ORDER BY idx'):
            if not isinstance(data, (bytes, bytearray)):
                continue
            data = bytes(data)
            usage = (_pb_get(data, (1, 4)) or [None])[0]
            if not isinstance(usage, (bytes, bytearray)):
                continue
            values = {}
            for field_no, wire, value in _pb_fields(bytes(usage)):
                if wire == 0:
                    values[field_no] = value
            # Signed varints arrive sign-extended (negative => huge uint64);
            # token counts are small positives, anything else is not a count.
            values = {k: v for k, v in values.items() if 0 <= v < 1 << 62}
            plain_input, plain_output = values.get(2), values.get(3)
            if not isinstance(plain_input, int) or plain_input < 0:
                continue
            if not isinstance(plain_output, int) or plain_output < 0:
                continue
            if 5 in values or 9 in values:
                read = values.get(5, 0)
                total_input = plain_input + read
                output = plain_output
            else:
                cumulative = (_pb_get(data, (1, 9, 10, 1)) or [None])[0]
                if not isinstance(cumulative, int) or cumulative < 0:
                    cumulative = None
                read = max(0, cumulative - plain_input) if cumulative is not None else 0
                total_input = plain_input + read
                thinking = values.get(10)
                thinking = thinking if isinstance(thinking, int) and thinking >= 0 else 0
                output = plain_output + thinking
            kv = {}
            for pair in _pb_get(data, (1, 20)):
                pair_kv = {}
                for field_no, wire, value in _pb_fields(pair):
                    if wire == 2 and field_no in (1, 2):
                        pair_kv[field_no] = _pb_text(value)
                if isinstance(pair_kv.get(1), str):
                    kv[pair_kv[1]] = pair_kv.get(2)
            try:
                last_step = int(kv.get('last_step_index'))
            except (TypeError, ValueError):
                continue
            ts_list = step_sizes.get(plain_input)
            at = None
            if ts_list:
                cursor = size_cursors.get(plain_input, 0)
                if cursor < len(ts_list):
                    at = ts_list[cursor]
                    size_cursors[plain_input] = cursor + 1
                else:
                    at = ts_list[-1]
            else:
                at = step_by_idx.get(last_step + 1)
                if at is None:
                    at = step_by_idx.get(last_step)
            if at is None:
                continue
            model = _antigravity_proto_model(data) or 'antigravity-unknown'
            yield (float(at), model, total_input, output, read, 0,
                   None, f'{path.stem}|p{last_step}|{at}')
    except sqlite3.Error:
        return


def _open_antigravity_db(path):
    uri = path.resolve().as_uri() + '?mode=ro'
    try:
        db = sqlite3.connect(uri, uri=True, timeout=2)
        try:
            db.execute('BEGIN')
            db.execute('PRAGMA schema_version').fetchone()
        except sqlite3.Error:
            db.close()
            raise
        return db
    except sqlite3.OperationalError:
        # A closed database can retain its WAL journal mode in the header.
        # If no WAL exists, immutable mode can read it even when SQLite
        # cannot create shared-memory files alongside it.
        if Path(str(path) + '-wal').exists():
            raise
        return sqlite3.connect(uri + '&immutable=1', uri=True, timeout=2)


def antigravity_step_models(db_path):
    """Unambiguous generation model by protobuf last_step_index.

    Transcript step S belongs to the gen_metadata row whose last_step_index is
    S - 1. Measured against 11,286 transcript rows that carried their own
    model, this exact S ↔ S-1 alignment matched 11,286 and mismatched 0; the
    older "first last_step_index >= S" rule mismatched 326 rows around model
    switches, so this function deliberately does not use coverage ordering.
    Steps with conflicting generations or any generation lacking a concrete
    model are omitted rather than guessed.
    """
    try:
        db = _open_antigravity_db(Path(db_path))
    except (OSError, sqlite3.Error):
        return {}
    try:
        by_step = {}
        for (data,) in db.execute('SELECT data FROM gen_metadata ORDER BY idx'):
            if not isinstance(data, (bytes, bytearray)):
                continue
            data = bytes(data)
            kv = {}
            for pair in _pb_get(data, (1, 20)):
                pair_kv = {}
                for field_no, wire, value in _pb_fields(pair):
                    if wire == 2 and field_no in (1, 2):
                        pair_kv[field_no] = _pb_text(value)
                if isinstance(pair_kv.get(1), str):
                    kv[pair_kv[1]] = pair_kv.get(2)
            try:
                last_step = int(kv.get('last_step_index'))
            except (TypeError, ValueError):
                continue
            model = _antigravity_proto_model(data)
            if (not isinstance(model, str) or not model or model.startswith('MODEL_')):
                model = None
            by_step.setdefault(last_step, []).append(model)
        return {last_step: models[0] for last_step, models in by_step.items()
                if all(model is not None and model == models[0] for model in models)}
    except sqlite3.Error:
        return {}
    finally:
        db.close()


def antigravity_entries(path):
    """Read one conversation's per-generation usage with its committed WAL."""
    try:
        db = _open_antigravity_db(path)
    except sqlite3.Error:
        return
    try:
        gen_texts = []
        for (data,) in db.execute('SELECT data FROM gen_metadata ORDER BY idx'):
            if not isinstance(data, (bytes, bytearray)):
                continue
            text = bytes(data).decode('utf-8', errors='ignore')
            match = _ANTIGRAVITY_LAST_STEP.search(text)
            gen_texts.append((int(match.group(1)) if match else None, text))
        gen_texts.sort(key=lambda item: (item[0] is None, item[0] or 0))
        decoder = json.JSONDecoder()
        seen = set()
        produced = 0
        for (payload,) in db.execute(
                "SELECT step_payload FROM steps WHERE step_payload LIKE '%input_tokens%'"):
            if not isinstance(payload, (bytes, bytearray)):
                continue
            raw = bytes(payload)
            if any(byte < 32 and byte not in (9, 10, 13) for byte in raw[:32]):
                continue
            text = raw.decode('utf-8', errors='ignore')
            position = 0
            while True:
                start = text.find('{"step_index"', position)
                if start < 0:
                    break
                try:
                    entry, end = decoder.raw_decode(text[start:])
                except ValueError:
                    position = start + 5
                    continue
                position = start + end
                if not isinstance(entry, dict) or entry.get('type') != 'PLANNER_RESPONSE':
                    continue
                if entry.get('status') not in (None, 'DONE'):
                    continue
                plain = _nonneg_int(entry.get('input_tokens'))
                output = _count(entry.get('output_tokens'))
                read = _count(entry.get('cache_read_tokens'))
                creation = _count(entry.get('cache_creation_tokens', entry.get('cache_write_tokens')))
                step_index = _nonneg_int(entry.get('step_index'))
                created_at_raw = entry.get('created_at')
                if (plain is None or output is None or read is None or creation is None or
                        step_index is None or not isinstance(created_at_raw, str) or not created_at_raw):
                    continue
                at = parse_iso(created_at_raw)
                if at is None:
                    continue
                key = f'{path.stem}|{step_index}|{created_at_raw}'
                if key in seen:
                    continue
                seen.add(key)
                model = (_normalize_antigravity_model(entry.get('model')) or
                         _antigravity_model_of(gen_texts, step_index) or 'antigravity-unknown')
                produced += 1
                yield (at, model, plain + read + creation, output, read, creation,
                       None, key)
        if not produced:
            # Newer Antigravity builds no longer embed transcript JSON;
            # the same per-call usage lives in protobuf gen_metadata.
            yield from _antigravity_proto_entries(path, db)
    except sqlite3.Error:
        return
    finally:
        db.close()


def backfill_zcode_provider_ids(connection):
    """Update only provider_id on already-imported ZCode rows; never rebuild usage."""
    if not ZCODE_DB.is_file():
        return False
    try:
        db = sqlite3.connect('file:' + str(ZCODE_DB) + '?mode=ro', uri=True, timeout=2)
    except sqlite3.Error:
        return False
    connection.execute('SAVEPOINT zcode_provider_backfill')
    try:
        columns = {row[1] for row in db.execute('PRAGMA table_info(model_usage)')}
        if 'provider_id' not in columns:
            connection.execute('ROLLBACK TO zcode_provider_backfill')
            connection.execute('RELEASE zcode_provider_backfill')
            return False
        for row_id, provider_id in db.execute(
                "SELECT id,provider_id FROM model_usage WHERE status='completed' AND provider_id IS NOT NULL"):
            stable_id = 'imp-zcode-' + hashlib.sha1(('zdb|' + row_id).encode()).hexdigest()[:24]
            connection.execute(
                "UPDATE turns SET provider_id=? WHERE id=? AND platform='zcode'",
                (provider_id, stable_id))
        connection.execute('RELEASE zcode_provider_backfill')
        return True
    except sqlite3.Error:
        connection.execute('ROLLBACK TO zcode_provider_backfill')
        connection.execute('RELEASE zcode_provider_backfill')
        return False
    finally:
        db.close()


def router_db_rows():
    """Read the local router's request metadata without opening a write handle."""
    if not ROUTER_DB.is_file():
        return
    try:
        db = sqlite3.connect(ROUTER_DB.resolve().as_uri() + '?mode=ro', uri=True, timeout=2)
    except sqlite3.Error:
        print('usage-import: router database unavailable', file=sys.stderr)
        return
    try:
        columns = {r[1] for r in db.execute('PRAGMA table_info(requests)')}
        extra = ','.join(name if name in columns else 'NULL' for name in
                         ('cached_tokens', 'cache_creation_tokens', 'kiro_credits', 'context_usage_percent'))
        rows = db.execute(
            'SELECT id, ts, requested_model, resolved_model, status, latency_ms,'
            ' prompt_tokens, completion_tokens,' + extra + ' FROM requests ORDER BY ts, id')
        for request_id, ts, requested, resolved, status, latency, input_total, output, cached, creation, credits, context in rows:
            model = resolved or requested
            if (request_id is None or not isinstance(ts, (int, float)) or
                    isinstance(ts, bool) or not isinstance(model, str) or not model or
                    not isinstance(status, int) or isinstance(status, bool)):
                continue
            if not isinstance(input_total, int) or isinstance(input_total, bool) or input_total < 0:
                input_total = None
            if not isinstance(output, int) or isinstance(output, bool) or output < 0:
                output = None
            if not isinstance(latency, (int, float)) or isinstance(latency, bool) or latency < 0:
                latency = None
            yield (str(request_id), ts / 1000.0, model, input_total, output,
                   0 if status < 400 else 1, latency, int(ts), cached, creation, credits, context)
    except sqlite3.Error:
        print('usage-import: router database schema or query failed', file=sys.stderr)
    finally:
        db.close()


def import_router_rows(connection):
    """Import router requests, consuming at most one matching non-router row each."""
    connection.execute('CREATE TABLE IF NOT EXISTS usage_duplicates (id TEXT PRIMARY KEY)')
    duplicates = {row[0] for row in connection.execute('SELECT id FROM usage_duplicates')}
    connection.execute("DELETE FROM turns WHERE platform='router' AND id IN (SELECT id FROM usage_duplicates)")
    non_router = {}
    unmeasured = {}
    legacy_plain = {}
    for row_id, at, model, input_total, output, cached, creation in connection.execute(
            "SELECT id,at,model,actual_input,actual_output,cached,cache_creation FROM turns "
            "WHERE sent=1 AND platform<>'router' AND provider_id IN (?,?) "
            "AND COALESCE(exit_code,0)=0 AND at IS NOT NULL AND model IS NOT NULL",
            ROUTER_PROVIDER_IDS):
        key = (model.casefold(), input_total, output)
        non_router.setdefault(key, []).append((at, row_id))
        if not cached and not creation:
            legacy_plain.setdefault(key, []).append((at, row_id))
        # ZCode records absent upstream usage as 0/0. Only pair these by
        # completion time when the router also confirms missing usage.
        if input_total in (None, 0) and output in (None, 0):
            unmeasured.setdefault(model.casefold(), []).append((at, row_id))
    consumed = set()
    imported = skipped = 0
    for request_id, at, model, input_total, output, exit_code, duration, ts_ms, cached, creation, credits, context in router_db_rows() or ():
        record_id = f'imp-router-{request_id}-{ts_ms}'
        key = (model.casefold(), input_total, output)
        missing_usage = input_total is None and output is None
        candidates = (unmeasured.get(model.casefold(), ()) if missing_usage
                      else non_router.get(key, ()) if input_total is not None else ())
        if input_total is not None and (cached or creation):
            # Older clients only kept Backboard's fresh input count. The raw
            # router record now carries the complete cache breakdown.
            plain_key = (model.casefold(), input_total - (cached or 0) - (creation or 0), output)
            candidates = list(candidates) + legacy_plain.get(plain_key, [])
        window = 1 if missing_usage else 600
        if exit_code:
            candidates = ()  # A failed retry is distinct from a completed client call.
        match = min(
            ((abs(other_at - at), other_at, other_id)
             for other_at, other_id in candidates
             if other_id not in consumed and abs(other_at - at) <= window),
            default=None)
        if match is not None:
            consumed.add(match[2])
            if missing_usage:
                connection.execute(
                    'UPDATE turns SET actual_input=NULL,actual_output=NULL WHERE id=?', (match[2],))
            elif cached is not None or creation is not None:
                connection.execute('UPDATE turns SET actual_input=?,actual_output=?,cached=?,cache_creation=? WHERE id=?',
                                   (input_total, output, cached or 0, creation, match[2]))
            connection.execute('UPDATE turns SET kiro_credits=?,context_usage_percent=? WHERE id=?',
                               (credits, context, match[2]))
            connection.execute('INSERT OR IGNORE INTO usage_duplicates VALUES (?)', (record_id,))
            connection.execute('DELETE FROM turns WHERE id=? AND platform=?', (record_id, 'router'))
            skipped += 1
            continue
        if record_id in duplicates:
            skipped += 1
            continue
        connection.execute(
            'INSERT OR REPLACE INTO turns '
            '(id,at,platform,sent,before_est,after_est,jev_est,actual_input,actual_output,'
            'cached,exit_code,ready,jev_actual_input,jev_actual_output,model,cache_creation,duration_ms,kiro_credits,context_usage_percent) '
            'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (record_id, at, 'router', 1, None, None, 0, input_total, output, cached or 0,
             exit_code, 1, None, None, model, creation, duration, credits, context))
        imported += 1
    return imported, skipped


def reclass_deepai_codex(connection, offsets):
    """Move already-imported DeepAI Code Codex rows off the Codex platform.

    Incremental tails do not re-read session headers, so rows imported before
    route detection stay on Codex until this one-shot pass. The row id is
    unchanged, so the same request is not inserted a second time.
    """
    if offsets.get(DEEPAI_CODEX_RECLASS_KEY) is True:
        return 0
    if not CODEX_SESSIONS.is_dir():
        offsets[DEEPAI_CODEX_RECLASS_KEY] = True
        return 0
    updated = 0
    failed = False
    for path in CODEX_SESSIONS.rglob('rollout-*.jsonl'):
        route = peek_codex_route(path)
        route_key = 'codex-bill:' + str(path)
        if route is None:
            failed = True
            continue
        offsets[route_key] = route
        if not codex_file_may_bill_deepai(route):
            continue
        try:
            text = path.read_text(errors='replace')
        except OSError:
            failed = True
            continue
        entries, model, route = codex_routed_entries(text, known_route=route)
        offsets[route_key] = route
        if model:
            offsets['codex-model:' + str(path)] = model
        for entry in entries:
            _at, _model, _input_total, _output, _cached, _creation, _duration, response_key, platform, provider_id = entry
            if platform != 'deepai' or provider_id != 'codex':
                continue
            record_id = 'imp-codex-' + hashlib.sha1(str(response_key).encode()).hexdigest()[:24]
            row = connection.execute('SELECT platform, provider_id FROM turns WHERE id=?', (record_id,)).fetchone()
            if row is None or (row[0] == 'deepai' and row[1] == 'codex'):
                continue
            connection.execute("UPDATE turns SET platform='deepai', provider_id='codex' WHERE id=?", (record_id,))
            updated += 1
    if not failed:
        offsets[DEEPAI_CODEX_RECLASS_KEY] = True
    return updated


def backfill_antigravity_unknown_models(connection, dry_run=False):
    """Backfill only the model column on existing antigravity-unknown rows."""
    stats = {'updated': 0, 'by_model': {},
             'by_kind': {'transcript': 0, 'legacy': 0, 'db': 0}}

    def update_model(row_id, model, kind):
        cursor = connection.execute(
            "UPDATE turns SET model=? WHERE id=? AND platform='antigravity' AND model='antigravity-unknown'",
            (model, row_id))
        count = cursor.rowcount if cursor.rowcount > 0 else 0
        if count:
            stats['updated'] += count
            stats['by_model'][model] = stats['by_model'].get(model, 0) + count
            stats['by_kind'][kind] += count

    for ag_root, _ag_account in discover_antigravity_sources():
        transcript_by_conv = _antigravity_transcripts_by_conv(ag_root)
        for conv_id, transcript_path in transcript_by_conv.items():
            step_models = antigravity_step_models(ag_root / 'conversations' / (conv_id + '.db'))
            if not step_models:
                continue
            raw_entries = list(antigravity_transcript_entries(transcript_path, conv_id=conv_id))
            entries = []
            for entry in raw_entries:
                try:
                    step_index = int(entry[7].split('|', 2)[1])
                except (IndexError, ValueError):
                    step_index = None
                entries.append((entry, step_index))
            entries.sort(key=lambda item: (item[0][0], item[1] if item[1] is not None else -1))
            plain_seen = {}
            for (at, _model, input_total, _output, cached, creation, _duration, key), step_index in entries:
                gen_model = (step_models.get(step_index - 1)
                             if step_index is not None and step_index >= 1 else None)
                plain_input = input_total - (cached or 0) - (creation or 0)
                if gen_model:
                    transcript_id = 'imp-antigravity-' + hashlib.sha1(key.encode()).hexdigest()[:24]
                    update_model(transcript_id, gen_model, 'transcript')
                    candidate_keys = [f'{conv_id}|p{step_index - 1}|{int(at)}']
                    candidate_keys.extend(f'{conv_id}|p{step_index - 1}|{seen_at}'
                                          for seen_at in plain_seen.get(plain_input, ())
                                          if seen_at != int(at))
                    for candidate_key in candidate_keys:
                        legacy_id = 'imp-antigravity-' + hashlib.sha1(candidate_key.encode()).hexdigest()[:24]
                        update_model(legacy_id, gen_model, 'legacy')
                plain_seen.setdefault(plain_input, []).append(int(at))
        try:
            conversations_dir = ag_root / 'conversations'
            db_paths = sorted(conversations_dir.glob('*.db')) if conversations_dir.is_dir() else []
        except OSError:
            db_paths = []
        for db_path in db_paths:
            if db_path.stem in transcript_by_conv:
                continue
            for _at, model, _input_total, _output, _cached, _creation, _duration, key in antigravity_entries(db_path):
                # Placeholder enums are not model names (and carry no price).
                if not model or model == 'antigravity-unknown' or model.startswith('MODEL_'):
                    continue
                record_id = 'imp-antigravity-' + hashlib.sha1(key.encode()).hexdigest()[:24]
                update_model(record_id, model, 'db')
    if dry_run:
        connection.rollback()
    else:
        connection.commit()
    return stats


def _run():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    state_path = STATE / 'usage-import-state.json'
    try:
        offsets = json.loads(state_path.read_text())
    except (OSError, ValueError):
        offsets = {}
    connection = open_ledger()
    try:
        if offsets.get(ZCODE_PROVIDER_BACKFILL_KEY) is not True and backfill_zcode_provider_ids(connection):
            offsets[ZCODE_PROVIDER_BACKFILL_KEY] = True
        connection.execute('CREATE TABLE IF NOT EXISTS usage_duplicates (id TEXT PRIMARY KEY)')
        antigravity_tombstones = {row[0] for row in connection.execute("SELECT id FROM usage_duplicates WHERE id LIKE 'imp-antigravity-%'")}
        connection.execute("DELETE FROM turns WHERE platform='antigravity' AND id IN (SELECT id FROM usage_duplicates)")
        fingerprints = existing_fingerprints(connection)
        imported = 0
        skipped = 0

        def record(row_id, platform, at, model, input_total, output, cached, creation, duration, dedup_all=False, provider_id=None, account=None, exit_code=0):
            nonlocal imported, skipped
            if platform == 'antigravity' and row_id in antigravity_tombstones:
                skipped += 1
                return
            if is_duplicate(fingerprints, platform, model, at, input_total, output, row_id, dedup_all, provider_id):
                skipped += 1
                return
            previous = connection.execute(
                'SELECT actual_input, actual_output, provider_id, account, model FROM turns WHERE id=?',
                (row_id,)).fetchone()
            if previous:
                prev_in, prev_out, prev_provider, prev_account, prev_model = previous
                if row_id.startswith('imp-claude-') and (
                        (prev_in or 0) + (prev_out or 0) > (input_total or 0) + (output or 0)):
                    skipped += 1
                    return
                if provider_id is None and prev_provider is not None:
                    provider_id = prev_provider
                # Keep the first stamp: a re-parsed row must not move to whichever
                # account happens to be signed in during the re-import.
                if prev_account is not None:
                    account = prev_account
                if (platform == 'antigravity' and model == 'antigravity-unknown' and
                        isinstance(prev_model, str) and prev_model and prev_model != 'antigravity-unknown'):
                    model = prev_model
            connection.execute('INSERT OR REPLACE INTO turns (id,at,platform,sent,before_est,after_est,jev_est,actual_input,actual_output,cached,exit_code,ready,jev_actual_input,jev_actual_output,model,cache_creation,duration_ms,provider_id,account) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (
                row_id, at, platform, 1, None, None, 0, input_total, output, cached, exit_code, 1, None, None, model, creation or None, duration, provider_id, account))
            imported += 1

        sources = (
            # Subagent transcripts are nested one level deeper than session files;
            # row ids are content-derived, so a message duplicated across both
            # files collapses into one ledger row.
            (chain(CLAUDE_PROJECTS.glob('*/*.jsonl'), CLAUDE_PROJECTS.glob('*/*/subagents/*.jsonl')), claude_entries, 'imp-claude-', 'claude', None),
        )
        accounts = {'claude': claude_account(), 'codex': codex_account(), 'devin': devin_account()}
        # Stamp only recent rows: a re-parsed old log must not inherit whichever
        # account is signed in today. Older rows stay NULL and are never counted
        # in per-account stats.
        stamp_floor = time.time()-48*3600
        for paths, parser, prefix, platform, model_key_prefix in sources:
            for path in paths:
                model_key = model_key_prefix + str(path) if model_key_prefix else None
                for text in iter_new_text(path, offsets):
                    if model_key:
                        entries, last_model = parser(text, offsets.get(model_key))
                        if last_model:
                            offsets[model_key] = last_model
                    else:
                        entries = parser(text)
                    for at, model, input_total, output, cached, creation, duration, key in entries:
                        record_id = prefix + hashlib.sha1(key.encode()).hexdigest()[:24]
                        record(record_id, platform, at, model, input_total, output, cached, creation, duration,
                               account=accounts.get(platform) if at is not None and at >= stamp_floor else None)
        for ag_root, ag_account in discover_antigravity_sources():
            transcript_by_conv = _antigravity_transcripts_by_conv(ag_root)
            active_transcript_convs = set()
            for conv_id, transcript_path in transcript_by_conv.items():
                raw_entries = list(antigravity_transcript_entries(transcript_path, conv_id=conv_id, offsets=offsets))
                entries = []
                for entry in raw_entries:
                    try:
                        step_index = int(entry[7].split('|', 2)[1])
                    except (IndexError, ValueError):
                        step_index = None
                    entries.append((entry, step_index))
                entries.sort(key=lambda item: (item[0][0], item[1] if item[1] is not None else -1))
                plain_seen = {}
                step_models = None
                for (at, model, input_total, output, cached, creation, duration, key), step_index in entries:
                    if model == 'antigravity-unknown' and step_index is not None and step_index >= 1:
                        if step_models is None:
                            step_models = antigravity_step_models(ag_root / 'conversations' / (conv_id + '.db'))
                        fallback_model = step_models.get(step_index - 1)
                        if fallback_model:
                            model = fallback_model
                    plain_input = input_total - (cached or 0) - (creation or 0)
                    record_id = 'imp-antigravity-' + hashlib.sha1(key.encode()).hexdigest()[:24]
                    if (step_index is not None and step_index > 0 and
                            connection.execute('SELECT 1 FROM turns WHERE id=?', (record_id,)).fetchone() is None):
                        candidate_keys = [f'{conv_id}|p{step_index - 1}|{int(at)}']
                        candidate_keys.extend(f'{conv_id}|p{step_index - 1}|{seen_at}'
                                              for seen_at in plain_seen.get(plain_input, ())
                                              if seen_at != int(at))
                        for candidate_key in candidate_keys:
                            legacy_id = 'imp-antigravity-' + hashlib.sha1(candidate_key.encode()).hexdigest()[:24]
                            if connection.execute('SELECT 1 FROM turns WHERE id=?', (legacy_id,)).fetchone() is not None:
                                record_id = legacy_id
                                break
                    plain_seen.setdefault(plain_input, []).append(int(at))
                    record(record_id, 'antigravity', at, model, input_total, output, cached, creation,
                           duration, account=ag_account)
                if offsets.get('ag-transcript-active:' + str(transcript_path)) is True:
                    active_transcript_convs.add(conv_id)
            try:
                conversations_dir = ag_root / 'conversations'
                db_paths = sorted(conversations_dir.glob('*.db')) if conversations_dir.is_dir() else []
            except OSError:
                db_paths = []
            for db_path in db_paths:
                if db_path.stem in active_transcript_convs:
                    continue
                for at, model, input_total, output, cached, creation, duration, key in antigravity_entries(db_path):
                    record_id = 'imp-antigravity-' + hashlib.sha1(key.encode()).hexdigest()[:24]
                    record(record_id, 'antigravity', at, model, input_total, output, cached, creation,
                           duration, account=ag_account)
        if CODEX_SESSIONS.is_dir():
            for path in CODEX_SESSIONS.rglob('rollout-*.jsonl'):
                route_key = 'codex-bill:' + str(path)
                model_key = 'codex-model:' + str(path)
                known_route = offsets.get(route_key)
                if not isinstance(known_route, dict):
                    known_route = peek_codex_route(path) or {}
                    offsets[route_key] = known_route
                for text in iter_new_text(path, offsets):
                    entries, last_model, known_route = codex_routed_entries(text, offsets.get(model_key), known_route)
                    offsets[route_key] = known_route
                    if last_model:
                        offsets[model_key] = last_model
                    for at, model, input_total, output, cached, creation, duration, key, platform, provider_id in entries:
                        record_id = 'imp-codex-' + hashlib.sha1(key.encode()).hexdigest()[:24]
                        account = accounts.get('codex') if platform == 'codex' and at is not None and at >= stamp_floor else None
                        record(record_id, platform, at, model, input_total, output, cached, creation, duration,
                               provider_id=provider_id, account=account)
        reclass_deepai_codex(connection, offsets)
        if DEEPAI_PI_ROOT.is_dir():
            for path in DEEPAI_PI_ROOT.rglob('*.jsonl'):
                for text in iter_new_text(path, offsets):
                    for at, model, input_total, output, cached, creation, duration, key in deepai_direct_entries(text):
                        record_id = 'imp-deepai-direct-' + hashlib.sha1(key.encode()).hexdigest()[:24]
                        record(record_id, 'deepai', at, model, input_total, output, cached, creation, duration, provider_id='direct')
        if DEEPAI_PROVIDER_LOGS.is_dir():
            # Rows imported while the slug was still stored as "default".
            connection.execute(
                "UPDATE turns SET model='Auto' WHERE platform='deepai' AND provider_id='cursor' "
                "AND lower(model) IN ('default','auto','cursor-auto')")
            for path in DEEPAI_PROVIDER_LOGS.glob('*.log'):
                for text in iter_new_text(path, offsets):
                    for at, model, input_total, output, cached, creation, duration, key, exit_code in deepai_cursor_entries(text):
                        record_id = 'imp-deepai-cursor-' + hashlib.sha1(key.encode()).hexdigest()[:24]
                        record(record_id, 'deepai', at, model, input_total, output, cached, creation, duration,
                               provider_id='cursor', exit_code=exit_code)
        for text in iter_new_text(muse_usage_path(), offsets):
            for at, model, input_total, output, cached, creation, duration, key in muse_entries(text):
                record('imp-muse-' + hashlib.sha1(('muse|' + key).encode()).hexdigest()[:24], 'muse',
                       at, model, input_total, output, cached, creation, duration)
        max_marker = offsets.get(ZCODE_DB_KEY, 0)
        for at, model, input_total, output, cached, creation, duration, row_id, marker, provider_id in zcode_db_rows(offsets.get(ZCODE_DB_KEY, 0)):
            # dedup against every layer: these requests may already exist under the
            # retired model-io source's row ids or a watch row's.
            record('imp-zcode-' + hashlib.sha1(('zdb|' + row_id).encode()).hexdigest()[:24], 'zcode', at, model, input_total, output, cached, creation, duration, dedup_all=True, provider_id=provider_id)
            if marker > max_marker:
                max_marker = marker
        offsets[ZCODE_DB_KEY] = max_marker
        devin_entries, devin_marker = devin_db_rows(offsets.get(DEVIN_DB_KEY, 0))
        for at, model, input_total, output, cached, creation, duration, key in devin_entries:
            record_id = 'imp-devin-' + hashlib.sha1(('devin|' + str(key)).encode()).hexdigest()[:24]
            account = accounts.get('devin') if at is not None and at >= stamp_floor else None
            record(record_id, 'devin', at, model, input_total, output, cached, creation, duration, account=account)
        offsets[DEVIN_DB_KEY] = devin_marker
        router_imported, router_skipped = import_router_rows(connection)
        imported += router_imported
        skipped += router_skipped
        connection.commit()
    finally:
        connection.close()
    _write_import_state(state_path, offsets)
    (STATE / 'tokens.sqlite3').chmod(0o600)
    return imported, skipped


def _write_import_state(state_path, offsets):
    """Atomically persist usage-import-state.json via temp file + fsync + os.replace."""
    state_path = Path(state_path)
    state_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp_dir = state_path.parent / ('.state-tmp-' + str(os.getpid()) + '-' + uuid.uuid4().hex[:8])
    tmp_dir.mkdir(mode=0o700, exist_ok=True)
    tmp_file = tmp_dir / state_path.name
    try:
        tmp_file.write_text(json.dumps(offsets))
        os.chmod(tmp_file, 0o600)
        with open(tmp_file, 'rb') as f:
            os.fsync(f.fileno())
        os.replace(str(tmp_file), str(state_path))
    finally:
        try:
            tmp_file.unlink()
        except FileNotFoundError:
            pass
        try:
            tmp_dir.rmdir()
        except OSError:
            pass


def _pid_alive(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


class _ImportLock:
    """Non-blocking exclusive lock with PID/timestamp liveness and stale lock recovery."""

    def __init__(self, path, stale_seconds=300):
        self.path = Path(path)
        self.stale_seconds = stale_seconds
        self.fd = None
        self.recovered_stale = False

    def _read_meta(self):
        try:
            raw = self.path.read_text(encoding='utf-8', errors='replace').strip()
            if not raw:
                return None
            data = json.loads(raw)
            return data if isinstance(data, dict) else {'corrupt': True}
        except (OSError, ValueError):
            return {'corrupt': True}

    def _is_stale(self, meta):
        if not meta:
            return False
        if meta.get('corrupt'):
            return True
        pid = meta.get('pid')
        host = meta.get('host')
        local_host = socket.gethostname()
        if host == local_host and isinstance(pid, int) and pid != os.getpid() and not _pid_alive(pid):
            return True
        hb = meta.get('heartbeat_at') or meta.get('started_at')
        if isinstance(hb, (int, float)) and time.time() - hb > self.stale_seconds:
            if host != local_host or not _pid_alive(pid):
                return True
        return False

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        for attempt in range(2):
            prev_meta = self._read_meta() if self.path.exists() else None
            fd = os.open(str(self.path), os.O_RDWR | os.O_CREAT, 0o600)
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                meta = self._read_meta()
                if attempt == 0 and self._is_stale(meta):
                    try:
                        self.path.unlink()
                        self.recovered_stale = True
                        continue
                    except OSError:
                        pass
                return False
            try:
                if os.fstat(fd).st_ino != os.stat(self.path).st_ino:
                    os.close(fd)
                    continue
            except FileNotFoundError:
                os.close(fd)
                continue
            self.fd = fd
            if self._is_stale(prev_meta):
                self.recovered_stale = True
            now = time.time()
            payload = json.dumps({
                'pid': os.getpid(), 'host': socket.gethostname(),
                'started_at': now, 'heartbeat_at': now,
            }).encode('utf-8')
            os.lseek(fd, 0, os.SEEK_SET)
            os.ftruncate(fd, 0)
            os.write(fd, payload)
            return True
        return False

    def release(self):
        fd = self.fd
        self.fd = None
        if fd is None:
            return
        try:
            meta = self._read_meta()
            if isinstance(meta, dict) and meta.get('pid') == os.getpid():
                try:
                    self.path.unlink()
                except FileNotFoundError:
                    pass
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                os.close(fd)
            except OSError:
                pass


def _write_import_status(status):
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = STATE / ('usage-import-status.json.' + str(os.getpid()) + '.tmp')
    try:
        with open(temp, 'w', opener=lambda path, flags: os.open(path, flags, 0o600)) as file:
            os.fchmod(file.fileno(), 0o600)
            json.dump(status, file)
        temp.replace(STATE / 'usage-import-status.json')
    finally:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass


def run():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = _ImportLock(STATE / 'usage-import.lock')
    if not lock.acquire():
        return 0, 0
    try:
        started = time.time()
        try:
            previous = json.loads((STATE / 'usage-import-status.json').read_text())
        except (OSError, ValueError):
            previous = {}
        if not isinstance(previous, dict):
            previous = {}
        status = {key: previous.get(key) if isinstance(previous.get(key), (int, float)) and
                  not isinstance(previous.get(key), bool) and previous[key] >= 0 else None
                  for key in ('last_completed', 'imported', 'skipped')}
        status.update(last_started=started, error=None, next_due=started + 5)
        _write_import_status(status)
        try:
            imported, skipped = _run()
        except Exception as error:
            category = ('database_busy' if isinstance(error, sqlite3.Error) and
                        ('locked' in str(error).lower() or 'busy' in str(error).lower()) else
                        'database_error' if isinstance(error, sqlite3.Error) else
                        'io_error' if isinstance(error, OSError) else 'import_error')
            status['error'] = category
            try:
                _write_import_status(status)
            except OSError:
                print('usage-import: status_write_failed', file=sys.stderr)
            raise
        status.update(last_completed=time.time(), imported=imported, skipped=skipped)
        # launchd StartInterval is an estimate, not a guaranteed appointment.
        status['next_due'] = started + 5
        _write_import_status(status)
        return imported, skipped
    finally:
        lock.release()


def install():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = STATE / 'usage-import.py'
    tmp_target = target.with_name('.usage-import.py.' + uuid.uuid4().hex[:8] + '.tmp')
    try:
        tmp_target.write_bytes(Path(__file__).read_bytes())
        os.chmod(tmp_target, 0o600)
        os.replace(str(tmp_target), str(target))
    finally:
        try:
            tmp_target.unlink()
        except FileNotFoundError:
            pass
    plist_dir = Path.home() / 'Library/LaunchAgents'
    plist_dir.mkdir(parents=True, exist_ok=True)
    plist = plist_dir / 'local.context-gate.usage-import.plist'
    tmp_plist = plist.with_name('.local.context-gate.usage-import.plist.' + uuid.uuid4().hex[:8] + '.tmp')
    try:
        tmp_plist.write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
	<key>Label</key><string>local.context-gate.usage-import</string>
	<key>ProgramArguments</key><array>
		<string>/usr/bin/python3</string><string>{target}</string>
	</array>
	<key>StartInterval</key><integer>5</integer>
	<key>RunAtLoad</key><true/>
	<key>StandardErrorPath</key><string>{STATE}/usage-import.err.log</string>
</dict></plist>''')
        os.replace(str(tmp_plist), str(plist))
    finally:
        try:
            tmp_plist.unlink()
        except FileNotFoundError:
            pass
    print('installed:', target, '+', plist)


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--install', action='store_true', help='copy self to STATE and write the LaunchAgent timer')
    parser.add_argument('--backfill-antigravity-models', action='store_true',
                        help='update existing antigravity-unknown rows from conversation metadata')
    parser.add_argument('--dry-run', action='store_true',
                        help='roll back the antigravity model backfill after counting updates')
    args = parser.parse_args()
    if args.install:
        install()
        return 0
    if args.backfill_antigravity_models:
        connection = open_ledger()
        try:
            stats = backfill_antigravity_unknown_models(connection, dry_run=args.dry_run)
        finally:
            connection.close()
        print(json.dumps(stats, sort_keys=True))
        return 0
    imported, skipped = run()
    print(json.dumps({'imported': imported, 'duplicate_skipped': skipped}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
