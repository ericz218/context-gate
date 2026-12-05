#!/usr/bin/env python3
"""Read-only numeric dashboard; never exposes local or provider credentials."""
import argparse
from bisect import bisect_right
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import threading
import time
import urllib.request

import prices
from console_memory import project_rows

# Gate acceptance runs record provider-style platform names; they are the same
# daily-driver channels (Claude Code CLI via the gate, Codex CLI via the gate).
PLATFORM_ALIAS={'anthropic':'claude','openai':'codex'}

# Platforms that do not report cache telemetry are excluded from cache hit rate
# numerators/denominators while keeping their request/token/cost totals intact.
CACHE_HIT_EXCLUDED_PLATFORMS=frozenset({'muse'})


DEEPAI_ACCESS=('codex','cursor','direct')


# Antigravity 模型标签表把这些 Orchestrator id 标为对应 Gemini 4；与 prices.py 的 model_ids 保持一致。
ANTIGRAVITY_ORCHESTRATOR_MODELS={
    'gemini-pro-orchestrator-neon':'gemini-4-neon',
    'gemini-pro-orchestrator-argon':'gemini-4-argon',
    'gemini-pro-orchestrator':'gemini-4-carbon',
    'gemini-pro-orchestrator-g1-pro':'gemini-4-argon',
}
_DISPLAY_EFFORT_RE=re.compile(r'^(.+?)-((?:thinking|low|mid|medium|high|xhigh|max)(?:-(?:thinking|low|mid|medium|high|xhigh|max))*)(?:-(fast|priority|lightning))?$')
_DISPLAY_TIER_RE=re.compile(r'^(.+?)-(?:tiered|trial)$')


def display_platform(row):
    source=row.get('platform') or ''
    if source=='deepai':
        access=row.get('provider_id') if row.get('provider_id') in DEEPAI_ACCESS else 'direct'
        row['client_platform']=access
        row['platform']='deepai'
        return row
    model=str(row.get('model') or '').lower()
    local_in_claude=source in ('claude','anthropic') and model.startswith(('nemotron-', 'nvidia/', 'qwen', 'deepseek', 'moonshotai/', 'muse-'))
    zcode_model=source=='zcode' and bool(model)
    pool_owned=(
        row.get('provider_id') in ('local-model-router', 'aws-quick', 'chatgpt-pool')
        or model.startswith(('quick/', '号池/', 'chatgpt/'))
    )
    if source=='router' or pool_owned or local_in_claude or zcode_model:
        row.setdefault('client_platform',source)
        if zcode_model and not pool_owned:
            # Group the user's custom providers together without declaring a
            # previously paid ZCode model to be free or changing its bill basis.
            row.setdefault('pricing_platform', 'zcode')
        row['platform']='router'
    else:
        row['platform']=PLATFORM_ALIAS.get(source,source)
    if source in ('antigravity','devin') and row.get('model'):
        label=prices.display_label_identity(row.get('model'))
        if label:
            row.setdefault('original_model',row['model'])
            row['reasoning_effort']=label[1]
            row['model']=label[0]
            model=label[0]
    if source in ('antigravity','devin') and model:
        m=_DISPLAY_EFFORT_RE.match(model)
        if m:
            row.setdefault('original_model',row['model'])
            row['reasoning_effort']=m.group(2)
            row['model']=m.group(1)+('-'+m.group(3) if m.group(3) else '')
            model=row['model'].lower()
    if source=='antigravity' and model:
        t=_DISPLAY_TIER_RE.match(model)
        if t:
            row.setdefault('original_model',row['model'])
            row['model']=t.group(1)
            model=row['model'].lower()
        orchestrator=ANTIGRAVITY_ORCHESTRATOR_MODELS.get(model)
        if orchestrator:
            row.setdefault('original_model',row['model'])
            row['model']=orchestrator
    return row


def public_rows(rows):
    """Strip per-row price memo keys (`_rule`/`_cost`) before rows reach the API payload."""
    return [{k:v for k,v in r.items() if not k.startswith('_')} for r in rows]


def number_sum(rows, name):
    return sum(row.get(name) or 0 for row in rows)


def row_latency(row):
    """Upstream duration: gate timings when present, else the imported wall clock."""
    value=row.get('total_ms')
    return value if value is not None else row.get('duration_ms')


def row_speed(row):
    """(output tokens, ms) of a sent, successful, timed request that reported output; else None."""
    if not row.get('sent') or row.get('exit_code')!=0:return None
    output=row.get('actual_output') or 0;duration=row_latency(row) or 0
    return (output,duration) if output>0 and duration>0 else None


def speed_stats(pairs):
    """Output tokens/s over (output, ms) pairs; end-to-end time includes waiting for the first token."""
    if not pairs:return {'output_tps':None,'tps_requests':0,'tps_median':None,'tps_p10':None,'tps_p90':None}
    speeds=sorted(output*1000/duration for output,duration in pairs);last=len(speeds)-1
    return {'output_tps':round(sum(p[0] for p in pairs)*1000/sum(p[1] for p in pairs),1),'tps_requests':len(speeds),
            **{name:round(speeds[round(q*last)],1) for name,q in (('tps_median',.5),('tps_p10',.1),('tps_p90',.9))}}


def row_token_parts(row):
    """Split one measured row's gross input into (uncached, output, cache_read, cache_write)."""
    total_input=row.get('actual_input')
    if total_input is None:
        return 0,0,0,0
    total_input=max(0,total_input)
    cached=min(max(0,row.get('cached') or 0),total_input)
    creation=min(max(0,row.get('cache_creation') or 0),total_input-cached)
    return total_input-cached-creation,row.get('actual_output') or 0,cached,creation


def usage_breakdown(rows):
    """Aggregate separated uncached input, cache write/read, model-only tokens, and hit rate."""
    total_input=uncached=output=cached=cache_write=hit_input=hit_cached=0
    for r in rows:
        if not r.get('sent') or r.get('actual_input') is None:
            continue
        plain,out,read,creation=row_token_parts(r)
        row_inp=r.get('actual_input') or 0
        total_input+=row_inp
        uncached+=plain;output+=out;cached+=read;cache_write+=creation
        if r.get('platform') not in CACHE_HIT_EXCLUDED_PLATFORMS:
            hit_input+=row_inp;hit_cached+=read
    return {
        'uncached_input_tokens':uncached,
        'cache_write_tokens':cache_write,
        'cache_tokens':cached+cache_write,
        'model_tokens':total_input+output,
        'cache_hit_input_tokens':hit_input,
        'cache_hit_cached_tokens':hit_cached,
        'cache_hit_pct':round(100*hit_cached/hit_input,2) if hit_input>0 else None,
    }


def summarize(rows):
    # A ledger is visited for the total and each platform. Accumulate once per
    # group instead of allocating three subsets and scanning every metric again.
    requests=measured=failed=pending=prepared=blocked=timed=0
    before=after=input_tokens=output_tokens=cached=jev=latency=0;speeds=[]
    for r in rows:
        sent=r['sent'];ready=r.get('ready')
        blocked+=not ready
        prepared+=not sent and ready
        jev+=(r.get('jev_actual_input') or 0)+(r.get('jev_actual_output') or 0)
        if not sent:continue
        requests+=1
        code=r.get('exit_code');failed+=code not in (None,0);pending+=code is None
        before+=r.get('before_est') or 0;after+=r.get('after_est') or 0
        actual_input=r.get('actual_input')
        if actual_input is not None:
            measured+=1;input_tokens+=actual_input
            output_tokens+=r.get('actual_output') or 0;cached+=r.get('cached') or 0
        duration=row_latency(r) if code==0 else None
        if duration is not None:timed+=1;latency+=duration
        if speed:=row_speed(r):speeds.append(speed)
    return {'requests':requests,'measured_requests':measured,
            'failed_requests':failed,'pending_requests':pending,
            'prepared_requests':prepared,'blocked_requests':blocked,
            'input_tokens':input_tokens,'output_tokens':output_tokens,
            'cached_tokens':cached,'jev_tokens':jev,
            'actual_tokens':input_tokens+output_tokens+jev,'estimated_before':before,'estimated_after':after,
            'estimated_saved':before-after,
            'estimated_reduction_pct':round(100*(before-after)/before,2) if before else None,
            'mean_ms':round(latency/timed,2) if timed else None,'timed_requests':timed,**speed_stats(speeds)}


def service_status(state):
    if (state/'disabled').exists():return 'stopped'
    if not (state/'connection.json').exists():return 'offline'
    try:
        settings=json.loads((state/'connection.json').read_text())
        port=settings.get('port')
        if isinstance(port,bool) or not isinstance(port,int) or not 0<port<65536:return 'offline'
        token=(state/'access-token').read_text().strip()
        req=urllib.request.Request('http://127.0.0.1:'+str(port)+'/health',headers={'Authorization':'Bearer '+token})
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args):return None
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=.5) as response:
            return 'online' if json.load(response).get('service')=='context-gate' else 'offline'
    except (OSError,ValueError,KeyError):return 'offline'


def safe_log(state, name):
    path=state/name
    if not path.is_file():return '暂无记录'
    with path.open('rb') as file:
        file.seek(max(0,path.stat().st_size-30000))
        text=file.read(30000).decode('utf-8',errors='replace')
    return redact_text(text)


def redact_text(text):
    # The generated logs contain numeric metrics and operational exceptions.
    # Still hide credentials if an external program accidentally appends one.
    text=re.sub(r'(?i)(authorization[\s:=]+(?:bearer\s+)?|(?:api[_-]?key|access[_-]?token)["\s:=]+)[^\s,}\"]+',r'\1[REDACTED]',text)
    text=re.sub(r'\b(?:sk-[\w-]{16,}|apik[\w-]{20,})\b','[REDACTED]',text)
    text=re.sub(r'(http://127\.0\.0\.1:\d+/)[\w-]{25,}',r'\1[REDACTED]',text)
    return text


AGENT_INDEX = Path.home() / 'AI记忆/项目/索引.md'


def handoff_overview(index_path=AGENT_INDEX, limit=200):
    """Latest handoff entry per project from the shared agent index.

    Read-only convenience for the workbench view; every excerpt goes through
    the same redaction as the logs. Projects without a readable HANDOFF.md
    are skipped instead of guessed.
    """
    rows=[]
    index=Path(index_path)
    if not index.is_file():return rows
    try:
        lines=index.read_text(errors='replace').splitlines()
    except OSError:
        return rows
    for line in lines:
        stripped=line.strip()
        if not stripped.startswith('|'):continue
        cells=[c.strip() for c in stripped.strip('|').split('|')]
        if len(cells)<3:continue
        name=cells[0]
        if not name or name=='项目' or set(name)<=set(':-— '):continue
        # 路径单元格是 `~/...`（尾注）形态：剥掉反引号与括号尾注再解析。
        root_text=cells[2].replace('`','').split('（')[0].split('；')[0].strip()
        if not root_text.startswith(('~','/')):continue
        root=Path(root_text.replace('~',str(Path.home()),1))
        memory_text=cells[3] if len(cells)>3 else ''
        candidates=[root/'memory/HANDOFF.md', root/'HANDOFF.md']
        mention=re.search(r'([\w./~\-]+HANDOFF\.md)',memory_text)
        if mention:
            hinted=Path(mention.group(1).replace('~',str(Path.home()),1))
            candidates.insert(0,hinted if hinted.is_absolute() else root/hinted)
        handoff=next((p for p in candidates if p.is_file()),None)
        if handoff is None:continue
        try:
            text=handoff.read_text(errors='replace')
        except OSError:
            continue
        block='';heading=''
        for chunk in text.split('\n## '):
            if chunk.startswith('[[') or not chunk.strip():continue
            first=chunk.splitlines()[0].lstrip('#').strip()
            if first.startswith('['):
                block=chunk;heading=first;break
        if not block:continue
        block=redact_text(block)
        def field(label):
            m=re.search(r'\*\*'+label+r'\*\*：(.*)',block)
            return m.group(1).strip() if m else ''
        rows.append({'project':name,'status':cells[1][:80],'handoff':str(handoff),
                     'updated':heading,'done':field('做了什么')[:limit],
                     'state_text':field('当前状态')[:limit],'next':field('下一步')[:limit],
                     'doing':'doing' in block.lower()})
        if len(rows)>=40:break
    return rows


AUDIT_ENTRIES=(
    ('~/.zshrc','shell 配置（Anthropic key）',True),
    ('~/.claude/settings.json','Claude Code 设置（env 指向哨兵）',True),
    ('~/.zcode/v2/config.json','ZCode App 供应商配置（含 apiKey）',True),
    ('~/.codex/auth.json','Codex CLI 凭据',True),
    ('access-token','Gate 服务令牌',False),
    ('connection.json','Gate 连接信息',False),
    ('console-connection.json','控制台连接信息（URL 即凭据）',False),
    ('zcode-watch.py','ZCode 哨兵脚本',False),
    ('zcode-watch-connection.json','ZCode 哨兵连接信息',False),
    ('watch-claude.py','Claude 哨兵脚本',False),
    ('watch-claude-connection.json','Claude 哨兵连接信息',False),
    ('prices.json','价格表',False),
    ('usage-import.py','日志导入器',False),
)


def credential_audit(state):
    """Existence/permission/pointer audit for credential-bearing files.

    Reports booleans, octal modes and bare hosts only — never file contents.
    """
    state=Path(state)
    rows=[]
    for raw,label,inspect_content in AUDIT_ENTRIES:
        path=(Path(raw) if raw.startswith('~') else state/raw).expanduser()
        row={'file':raw,'label':label,'exists':path.is_file(),
             'mode':None,'has_key':None,'target':None,'warn':None}
        if row['exists']:
            mode=path.stat().st_mode & 0o777
            row['mode']=format(mode,'03o')
            if mode & 0o077:
                row['warn']='权限过宽'
            if inspect_content:
                try:
                    text=path.read_text(errors='replace')
                    data=json.loads(text) if path.suffix=='.json' else None
                except (OSError,ValueError):
                    data=None;text=''
                if raw.endswith('settings.json'):
                    env=(data or {}).get('env') or {}
                    base=str(env.get('ANTHROPIC_BASE_URL') or '')
                    row['target']='哨兵(本机)' if base.startswith('http://127.0.0.1') else ('直连' if base else '未配置')
                    row['has_key']=any('TOKEN' in k or 'KEY' in k for k in env) or bool((data or {}).get('apiKeyHelper'))
                elif raw.endswith('config.json'):
                    blob=json.dumps(data or {}).lower()
                    row['has_key']='apikey' in blob
                    row['target']='含本机地址' if '127.0.0.1' in blob else '直连'
                elif raw.endswith('auth.json'):
                    blob=json.dumps(data or {}).lower()
                    row['has_key']=bool(data) and ('token' in blob or 'key' in blob)
                else:
                    row['has_key']=bool(re.search(r'sk-ant|sk-|apik[\w-]{20,}|ANTHROPIC_API_KEY|OPENAI_API_KEY',text))
            elif raw in ('access-token','console-connection.json','zcode-watch-connection.json','watch-claude-connection.json'):
                row['has_key']=True
        elif not raw.startswith('~'):
            row['warn']='缺失'
        rows.append(row)
    return rows


def group_costs(rows, rules, mode=prices.MODE_ACTUAL):
    """Money sums for sent rows. Unpriced models are counted, never guessed."""
    out={'cost_before_usd':0.0,'cost_after_est_usd':0.0,'cost_actual_usd':0.0,
         'cost_without_cache_usd':0.0,'cache_saved_usd':0.0,'cache_cost_saved_pct':None,
         'unpriced_requests':0,'unpriced_tokens':0,
         'free_tokens':0,'free_requests':0,'local_router_tokens':0,'local_router_requests':0}
    for r in (x for x in rows if x['sent']):
        platform=r.get('platform')
        pricing_platform=r.get('pricing_platform',platform)
        rule=r['_rule'] if '_rule' in r else prices.price_for(r.get('model'),rules,platform=pricing_platform,mode=mode)
        measured=r.get('actual_input') is not None
        tokens=(r.get('actual_input') or 0)+(r.get('actual_output') or 0) if measured else 0
        if rule is not None and rule['input']==0 and rule['output']==0:
            out['free_requests']+=1
            out['free_tokens']+=tokens
        if platform=='router':
            out['local_router_requests']+=1
            out['local_router_tokens']+=tokens
        if rule is None:
            # A row with no model is pre-tracking legacy data, not a model without a price.
            if r.get('model'):
                out['unpriced_requests']+=1
                out['unpriced_tokens']+=tokens
            continue
        out['cost_before_usd']+=(r.get('before_est') or 0)/1e6*rule['input']
        out['cost_after_est_usd']+=(r.get('after_est') or 0)/1e6*rule['input']
        if measured:
            if '_cost' in r and '_no_cache_cost' in r:
                cost,no_cache,saved=r['_cost'],r['_no_cache_cost'],r['_cache_saved']
            else:
                breakdown=prices.row_cost_breakdown(r.get('model'),r.get('actual_input'),r.get('actual_output'),r.get('cached'),rules,cache_creation=r.get('cache_creation'),platform=pricing_platform,rule=rule,mode=mode,at=r.get('at'))
                cost,no_cache,saved=breakdown if breakdown is not None else (None,None,None)
            out['cost_actual_usd']+=cost or 0
            out['cost_without_cache_usd']+=no_cache or 0
            out['cache_saved_usd']+=saved or 0
    for key in ('cost_before_usd','cost_after_est_usd','cost_actual_usd','cost_without_cache_usd','cache_saved_usd'):
        out[key]=round(out[key],6)
    if out['cost_without_cache_usd']>0:
        out['cache_cost_saved_pct']=round(100*out['cache_saved_usd']/out['cost_without_cache_usd'],2)
    return out


def model_rows(rows, rules, mode=prices.MODE_ACTUAL):
    # Legacy rows with no model get no bucket: the card would be an unpriced "unknown model".
    sent=[r for r in rows if r['sent'] and r.get('model')]
    buckets={};grouped={}
    for r in sent:
        # DeepAI Code keeps one platform total, but Codex / Cursor / direct
        # calls stay in separate model cards so the bill shows which is which.
        access=r.get('client_platform') if r.get('platform')=='deepai' else None
        key=(r['platform'], r.get('model'), access)
        grouped.setdefault(key,[]).append(r)
        b=buckets.setdefault(key,{'platform':r['platform'],'model':key[1],
                                  'requests':0,'measured_requests':0,
                                  'before_est':0,'after_est':0,'actual_input':0,'actual_output':0,'cached':0,
                                  'uncached_input':0,'cache_write':0,'cache_tokens':0,'cache_hit_pct':None})
        b['requests']+=1
        b['before_est']+=r.get('before_est') or 0
        b['after_est']+=r.get('after_est') or 0
        if r.get('actual_input') is not None:
            plain,out,read,creation=row_token_parts(r)
            b['measured_requests']+=1
            b['actual_input']+=r.get('actual_input') or 0
            b['actual_output']+=out
            b['cached']+=read
            b['uncached_input']+=plain
            b['cache_write']+=creation
    result=[]
    for key,b in sorted(buckets.items(),key=lambda kv:(kv[0][0],kv[0][1] is not None,str(kv[0][1]))):
        b['cache_tokens']=b['cached']+b['cache_write']
        b['cache_hit_pct']=None if b['platform'] in CACHE_HIT_EXCLUDED_PLATFORMS else (round(100*b['cached']/b['actual_input'],2) if b['actual_input']>0 else None)
        b['saved_estimated']=b['before_est']-b['after_est']
        b.update(group_costs(grouped[key],rules,mode))
        b.update(speed_stats([speed for speed in map(row_speed,grouped[key]) if speed]))
        resolved=[r.get('_rule') if '_rule' in r else prices.price_for(r.get('model'),rules,platform=r.get('pricing_platform',r['platform']),mode=mode) for r in grouped[key]]
        b['priced']=all(rule is not None for rule in resolved)
        # Free means priced at $0 (NVIDIA free keys, local deploys, :free tiers),
        # not merely unknown pricing.
        b['free']=all(prices.is_free(rule) for rule in resolved)
        # Keep the public reference visible: an open model's host price is not
        # a manufacturer price, and neither is a receipt for this route.
        b['price_sources']=[]
        if mode==prices.MODE_OFFICIAL:
            for rule in resolved:
                if rule is None or not rule.get('source'):continue
                source={name:rule[name] for name in ('source','source_name','price_basis','verified_at','price_note','input','output','cache_read','cache_write') if name in rule}
                if source not in b['price_sources']:b['price_sources'].append(source)
        b['sources']=sorted({r.get('client_platform',r['platform']) for r in grouped[key]})
        b['original_models']=sorted({r.get('original_model',r['model']) for r in grouped[key]})
        result.append(b)
    return result


def ab_by_platform(comparisons):
    tokens={};pairs={};baseline={}
    for c in comparisons:
        name=c['platform']
        baseline[name]=baseline.get(name,0)+(c['baseline_input'] or 0)
        tokens[name]=tokens.get(name,0)+(c['baseline_input'] or 0)-(c['filtered_input'] or 0)
        pairs[name]=pairs.get(name,0)+1
    return tokens,pairs,baseline


def savings_money(rows, saved_tokens, rules, mode=prices.MODE_ACTUAL):
    """A/B input savings valued at the platform's realized average input rate.

    Only measured, priced rows feed the rate; free platforms rate $0, and a
    platform without measured rows returns None instead of a guess.
    """
    if not saved_tokens:
        return 0.0
    input_cost=0.0;input_tokens=0
    for r in (x for x in rows if x.get('actual_input') is not None):
        rule=r['_rule'] if '_rule' in r else prices.price_for(r.get('model'),rules,platform=r.get('platform'),mode=mode)
        if rule is None:continue
        cost=r['_cost'] if '_cost' in r else prices.row_cost(r.get('model'),r.get('actual_input'),r.get('actual_output'),r.get('cached'),rules,cache_creation=r.get('cache_creation'),platform=r.get('platform'),rule=rule)
        if cost is None:continue
        input_tokens+=r.get('actual_input') or 0
        input_cost+=cost-(r.get('actual_output') or 0)/1e6*rule['output']
    if input_tokens<=0:
        return None
    return round(saved_tokens*(input_cost/input_tokens),6)


def _stream_events(path, max_bytes=262144, max_events=120, with_raw=False):
    """Compact summaries of a dispatched session's stream-json tail: one entry
    per assistant turn / tool result / final result. Only the tail is parsed so
    a multi-hour task cannot bloat the snapshot; indices are tail-relative."""
    try:
        size = path.stat().st_size
        with open(path, 'rb') as f:
            if size > max_bytes:
                f.seek(size - max_bytes)
            raw = f.read().decode('utf-8', errors='replace')
    except OSError:
        return []
    lines = raw.splitlines()
    if size > max_bytes and lines:
        lines = lines[1:]  # first line of the tail is likely partial
    events = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        kind = d.get('type')
        if kind == 'assistant':
            parts = []
            for block in (d.get('message') or {}).get('content') or []:
                if not isinstance(block, dict):
                    continue
                if block.get('type') == 'tool_use':
                    inp = block.get('input') or {}
                    brief = inp.get('command') or inp.get('file_path') or inp.get('pattern') or inp.get('prompt') or ''
                    parts.append('工具 ' + str(block.get('name', '')) + ('：' + str(brief)[:70] if brief else ''))
                elif block.get('type') == 'text':
                    txt = str(block.get('text', '')).strip()
                    if txt:
                        parts.append(txt[:70])
            entry = {'k': 'AI', 's': ' ｜ '.join(parts)[:160] or '(空轮)'}
        elif kind == 'user':
            entry = None
            for block in (d.get('message') or {}).get('content') or []:
                if isinstance(block, dict) and block.get('type') == 'tool_result':
                    c = block.get('content')
                    txt = ''
                    if isinstance(c, list):
                        txt = ' '.join(str(x.get('text', '')) for x in c if isinstance(x, dict))
                    elif isinstance(c, str):
                        txt = c
                    entry = {'k': '结果', 's': txt.replace('\n', ' ')[:110]}
                    break
            if entry is None:
                continue
        elif kind == 'result':
            entry = {'k': '完成', 's': (str(d.get('result') or '')[:110]) + ('（出错）' if d.get('is_error') else '')}
        elif kind == 'item.completed':
            # Newer Codex CLI stream shape: lifecycle events carry an `item`
            # with a subtype; without this branch every step of a task run by
            # the new CLI showed as "no per-turn records".
            item = d.get('item') or {}
            sub = item.get('type')
            if sub == 'agent_message':
                txt = str(item.get('text', '')).strip()
                entry = {'k': 'AI', 's': txt[:160] or '(空轮)'}
            elif sub == 'command_execution':
                entry = {'k': 'AI', 's': ('工具 command：' + str(item.get('command', '')))[:160]}
            elif sub == 'file_change':
                paths = ', '.join(str(c.get('path', '')) for c in item.get('changes') or [] if isinstance(c, dict))
                entry = {'k': 'AI', 's': ('工具 file：' + paths)[:160]}
            elif sub == 'error':
                entry = {'k': '错误', 's': str(item.get('message', ''))[:110]}
            else:
                continue
        elif kind == 'turn.completed':
            usage = d.get('usage') or {}
            brief = '输入 ' + str(usage.get('input_tokens', '–')) + ' · 输出 ' + str(usage.get('output_tokens', '–'))
            entry = {'k': '完成', 's': brief[:110]}
        elif kind == 'turn.failed':
            message = str(((d.get('error') or {}).get('message')) or '')[:110]
            entry = {'k': '失败', 's': message or '(无错误信息)'}
        elif kind == 'error':
            entry = {'k': '错误', 's': str(d.get('message', ''))[:110]}
        else:
            continue
        if with_raw:
            entry['raw'] = line[:16000]
        events.append(entry)
    return events[-max_events:]


def gate_stream_event(state, task_id, index):
    """One raw stream event for the console's detail modal (token-gated GET)."""
    if not re.fullmatch(r'[0-9a-fA-F-]{8,64}', str(task_id)):
        return None
    try:
        i = int(index)
    except (ValueError, TypeError):
        return None
    if i < 0:
        return None
    events = _stream_events(Path(state) / 'gate-tasks' / (str(task_id) + '.stream.jsonl'), with_raw=True)
    if i >= len(events):
        return None
    return events[i]


def request_detail(state, rid):
    """One ledger turn plus its saved timing / provably-linked log sources.

    Exact-id lookup only: unknown or malformed ids are errors, never a guess
    from timestamps. Imported ids may be uuids, hashes or anything else, so the
    id is only length- and control-character-checked. The log layer stays
    honest: a gate-tasks registry named by this id is quoted (the dispatch
    row's id falls back to the task id), anything else means "no saved log".
    """
    state=Path(state)
    rid=str(rid or '')
    if not 0<len(rid)<=200 or any(ord(c)<32 for c in rid):
        raise ValueError('bad id')
    db=state/'tokens.sqlite3'
    if not db.exists():raise KeyError('unknown-id')
    with sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True,timeout=2) as c:
        c.row_factory=sqlite3.Row
        c.execute('BEGIN')
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'turns' not in tables:raise KeyError('unknown-id')
        row=c.execute('SELECT * FROM turns WHERE id=?',(rid,)).fetchone()
        if row is None:raise KeyError('unknown-id')
        request=dict(row)
        timing=None
        if 'request_timings' in tables:
            found=c.execute('SELECT * FROM request_timings WHERE id=?',(rid,)).fetchone()
            if found is not None:
                timing={k:v for k,v in dict(found).items() if k!='id'}
    display_platform(request)
    ready=request.get('ready')
    request['status']='blocked' if not ready else 'prepared' if not request['sent'] else 'pending' if request.get('exit_code') is None else 'success' if request['exit_code']==0 else 'failed'
    if request.get('before_est') is None and request.get('after_est') is None:
        request['saved_estimated']=None
    else:
        request['saved_estimated']=(request.get('before_est') or 0)-(request.get('after_est') or 0)
    logs=[];notice=''
    registry=state/'gate-tasks'/(rid+'.json')
    if registry.is_file():
        try:meta=json.loads(registry.read_text())
        except (OSError,ValueError):meta=None
        if isinstance(meta,dict):
            has_stream=(state/'gate-tasks'/(rid+'.stream.jsonl')).is_file()
            logs.append({'source':'gate-tasks/'+rid,
                         'summary':'该记录是一次 Gate 派发任务（注册表以本 id 命名）：任务目标、状态与逐轮网关事件见「压缩任务」视图；'
                                   '完整执行日志 sidecar '+('存在，同样在「压缩任务」视图逐行查看。' if has_stream else '不存在。'),
                         'request':str(meta.get('request') or ''),
                         'status':meta.get('status')})
    if not logs:
        notice='这条记录只有用量/耗时数据，未保存可关联的原始执行日志。'
    return {'id':rid,'request':request,'timing':timing,'logs':logs,'notice':notice}


def gate_tasks(state, limit=200):
    """Dispatched compression tasks from gate_run's registry, running first.

    Returns the whole registry (not just the last 24 hours): the console
    filters by category/time client-side, so it needs started_at/ended_at on
    every task regardless of age."""
    folder = Path(state) / 'gate-tasks'
    if not folder.is_dir():
        return []
    items = []
    for path in folder.glob('*.json'):
        try:
            t = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(t, dict) or not t.get('task_id'):
            continue
        pid = t.get('pid')
        alive = False
        if isinstance(pid, int) and pid > 0:
            try:
                os.kill(pid, 0)
                alive = True
            except PermissionError:
                alive = True
            except OSError:
                alive = False
        status = t.get('status') if t.get('status') in ('running', 'done', 'failed', 'incomplete', 'declined') else 'running'
        if status == 'running':
            status = 'running' if alive else 'interrupted'
        t['display_status'] = status
        if t.get('pack_archive') and not Path(t.get('output') or '').is_file():
            t['output'] = t['pack_archive']
        task_id = t['task_id']
        if isinstance(task_id, str) and re.fullmatch(r'[0-9a-fA-F-]{8,64}', task_id):
            t['stream'] = _stream_events(folder / (task_id + '.stream.jsonl'))
        else:
            t['stream'] = []
        # registry stores up to 100K chars; cap what one stats payload carries
        if len(t.get('request') or '') > 20000:
            t['request'] = t['request'][:20000]
        items.append(t)
    items.sort(key=lambda t: (t['display_status'] != 'running', -(t.get('started_at') or 0)))
    return items[:limit]


def external_outcomes(state, limit=200):
    """Gate-dispatched task outputs for the library's external entry.

    Only files named by the gate-tasks registry (output/pack_archive) are
    listed; the console never reads a path the registry itself didn't record.
    """
    folder = Path(state) / 'gate-tasks'
    if not folder.is_dir():
        return []
    rows = []
    for path in folder.glob('*.json'):
        try:
            t = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(t, dict) or not t.get('task_id'):
            continue
        out = t.get('output') or t.get('pack_archive') or ''
        if not out or not Path(out).is_file():
            continue
        rows.append({'task_id': t['task_id'], 'root': t.get('root') or '',
                     'platform': t.get('platform') or '', 'goal': str(t.get('request') or '')[:200],
                     'status': t.get('status') or 'running', 'file': out,
                     'started_at': t.get('started_at') or 0, 'ended_at': t.get('ended_at'),
                     'source': 'external'})
    rows.sort(key=lambda r: -r['started_at'])
    return rows[:limit]


def merge_workbench_roots(memory_rows, state, tasks_view=None):
    """工作台数据源合并：共享 Memory OS 进度 + 本机登记项目（projects.json 与 gate 注册表根目录），
    按根目录去重。本机登记的条目标 source='本机登记'，供前端在副标题里分开计数。"""
    known = {r.get('root') for r in memory_rows if r.get('root')}
    extra = []

    def add(root):
        if not root or root in known:
            return
        known.add(root)
        extra.append({'project': Path(root).name, 'root': root, 'status': '本机登记项目',
                      'handoff': '', 'updated': '', 'done': '', 'doing': False,
                      'source': '本机登记',
                      'state_text': '本机已登记，共享 Memory OS 暂无该项目进度', 'next': ''})

    try:
        for root in json.loads((Path(state) / 'projects.json').read_text()):
            if isinstance(root, str):
                add(root)
    except (OSError, ValueError):
        pass
    for task in (tasks_view or []):
        add(task.get('root'))
    return list(memory_rows) + extra


def backboard_billing(state, platform, since, day_end, model, mode):
    """Load verified bill totals and the local rows replaced by those totals."""
    if platform not in ('all', 'router'):
        return []
    try:
        data = json.loads((state / 'backboard-billing.json').read_text())
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    bills = []
    seen = set()
    for bill in data:
        if not isinstance(bill, dict) or bill.get('model') != 'backboard/claude-opus-5-5':
            continue
        if model is not None and model != bill['model']:
            continue
        try:
            date = datetime.date.fromisoformat(bill['date'])
            start = datetime.datetime.combine(date, datetime.time.min).timestamp()
            amount = bill['usd']
            requests = bill['requests']
            tokens = bill['tokens']
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
        if start < since or (day_end is not None and start >= day_end):
            continue
        if type(amount) not in (int, float) or not math.isfinite(amount) or amount < 0:
            continue
        if any(type(n) is not int or n < 0 for n in (requests, tokens)):
            continue
        inputs = bill.get('input_tokens')
        outputs = bill.get('output_tokens')
        cached = bill.get('cached_tokens')
        creation = bill.get('cache_creation_tokens')
        covered_ids = bill.get('covered_ids')
        if any(type(n) is not int or n < 0 for n in (inputs, outputs, cached, creation)):
            continue
        if inputs + outputs != tokens or cached + creation > inputs:
            continue
        if not isinstance(covered_ids, list) or any(not isinstance(rid, str) for rid in covered_ids):
            continue
        identity = (date.isoformat(), bill['model'])
        if identity in seen:
            continue
        seen.add(identity)
        cost = amount if mode == prices.MODE_ACTUAL else prices.row_cost(
            bill['model'], inputs, outputs, cached, state_dir=state,
            cache_creation=creation, platform='router', mode=mode, at=start)
        no_cache_cost = prices.row_cost(
            bill['model'], inputs, outputs, 0, state_dir=state,
            cache_creation=0, platform='router', mode=mode, at=start)
        bills.append({'date':date.isoformat(), 'model':bill['model'], 'usd':amount,
                      'requests':requests, 'tokens':tokens, 'input_tokens':inputs,
                      'output_tokens':outputs, 'cached_tokens':cached,
                      'cache_creation_tokens':creation, 'cost':cost,
                      'no_cache_cost':no_cache_cost, 'covered_ids':set(covered_ids)})
    return sorted(bills, key=lambda bill: bill['date'], reverse=True)


def merge_backboard_totals(total, rows, bills, mode, model_totals=False):
    """Replace covered estimates with verified totals, including missing cache usage."""
    if not bills:
        return total
    by_id = {row['id']:row for row in rows}
    input_key = 'actual_input' if model_totals else 'input_tokens'
    output_key = 'actual_output' if model_totals else 'output_tokens'
    cache_key = 'cached' if model_totals else 'cached_tokens'
    uncached_key = 'uncached_input' if model_totals else 'uncached_input_tokens'
    write_key = 'cache_write' if model_totals else 'cache_write_tokens'
    for bill in bills:
        covered = [by_id[rid] for rid in bill['covered_ids'] if rid in by_id]
        inputs = bill['input_tokens'] - number_sum(covered, 'actual_input')
        outputs = bill['output_tokens'] - number_sum(covered, 'actual_output')
        cached = bill['cached_tokens'] - number_sum(covered, 'cached')
        creation = bill.get('cache_creation_tokens', 0) - number_sum(covered, 'cache_creation')
        bill_uncached = max(0, bill['input_tokens'] - bill['cached_tokens'] - bill.get('cache_creation_tokens', 0))
        cov_uncached = sum(row_token_parts(r)[0] for r in covered)
        uncached = bill_uncached - cov_uncached
        total[input_key] += inputs
        total[output_key] += outputs
        total[cache_key] += cached
        if 'cache_hit_input_tokens' in total:
            total['cache_hit_input_tokens'] += inputs
        if 'cache_hit_cached_tokens' in total:
            total['cache_hit_cached_tokens'] += cached
        if uncached_key in total:
            total[uncached_key] += uncached
        if write_key in total:
            total[write_key] += creation
        if 'cache_tokens' in total:
            total['cache_tokens'] += cached + creation
        if 'model_tokens' in total:
            total['model_tokens'] += inputs + outputs
        if 'actual_tokens' in total:
            total['actual_tokens'] += inputs + outputs
        total['local_router_tokens'] += inputs + outputs
        covered_costs = group_costs(covered, {}, mode)
        bill_cost = bill['cost'] or 0
        bill_no_cache = bill.get('no_cache_cost')
        if bill_no_cache is None:
            bill_no_cache = bill_cost
        total['cost_actual_usd'] += bill_cost - covered_costs['cost_actual_usd']
        total['cost_without_cache_usd'] += bill_no_cache - covered_costs['cost_without_cache_usd']
        total['cache_saved_usd'] += (bill_no_cache - bill_cost) - covered_costs['cache_saved_usd']
        total['free_requests'] -= covered_costs['free_requests']
        total['free_tokens'] -= covered_costs['free_tokens']
        total['unpriced_requests'] -= covered_costs['unpriced_requests']
        total['unpriced_tokens'] -= covered_costs['unpriced_tokens']
        if mode == prices.MODE_ACTUAL:
            total['provider_billed_usd'] = total.get('provider_billed_usd', 0) + bill['usd']
        if model_totals:
            total['free'] = bill['cost'] == 0
            total['priced'] = bill['cost'] is not None
    total['cost_actual_usd'] = round(total['cost_actual_usd'], 6)
    total['cost_without_cache_usd'] = round(total['cost_without_cache_usd'], 6)
    total['cache_saved_usd'] = round(total['cache_saved_usd'], 6)
    total['cache_cost_saved_pct'] = (
        round(100 * total['cache_saved_usd'] / total['cost_without_cache_usd'], 2)
        if total['cost_without_cache_usd'] > 0 else None)
    hit_inp = total.get('cache_hit_input_tokens', total[input_key])
    hit_cached = total.get('cache_hit_cached_tokens', total[cache_key])
    total['cache_hit_pct'] = (
        round(100 * hit_cached / hit_inp, 2)
        if hit_inp > 0 else None)
    total['provider_billed_usd'] = round(total.get('provider_billed_usd', 0), 6)
    return total


def _file_stamp(path):
    try:
        st=Path(path).stat()
        return (st.st_mtime_ns,st.st_size)
    except OSError:
        return None


def _db_fingerprint(db_path):
    """Fast SQLite change fingerprint (main header + WAL/SHM header/tail).

    Reads only file stats and small fixed header/tail slices (~20us) without
    opening a SQLite connection or scanning tables. Detects every INSERT,
    UPDATE, DELETE, WAL commit, WAL reset, and checkpoint.
    """
    db=Path(db_path)
    try:
        st=db.stat()
    except OSError:
        return None
    hdr=b''
    try:
        with open(db,'rb') as f:
            f.seek(24)
            hdr=f.read(24)
    except OSError:
        pass
    wal_fp=None
    wal=Path(str(db)+'-wal')
    try:
        wst=wal.stat()
        whdr=wtail=b''
        with open(wal,'rb') as f:
            whdr=f.read(32)
            if wst.st_size>32:
                f.seek(max(32,wst.st_size-32))
                wtail=f.read(32)
        wal_fp=(wst.st_ino,wst.st_mtime_ns,wst.st_size,whdr,wtail)
    except OSError:
        pass
    shm_fp=None
    shm=Path(str(db)+'-shm')
    try:
        sst=shm.stat()
        shdr=b''
        with open(shm,'rb') as f:
            shdr=f.read(48)
        shm_fp=(sst.st_ino,sst.st_mtime_ns,sst.st_size,shdr)
    except OSError:
        pass
    return (st.st_ino,st.st_mtime_ns,st.st_size,hdr,wal_fp,shm_fp)


_SIDE_CACHE_LOCK=threading.Lock()
_SERVICE_CACHE={}
_GATE_TASKS_CACHE={}
_AUDIT_CACHE={}
_LOG_CACHE={}
_PRICE_SOURCE_FIELDS=('source','source_name','price_basis','verified_at','price_note','input','output','cache_read','cache_write')


def _cached_service_status(state):
    disabled=_file_stamp(state/'disabled')
    if disabled is not None:
        return 'stopped'
    conn=_file_stamp(state/'connection.json')
    if conn is None:
        return 'offline'
    tok=_file_stamp(state/'access-token')
    stamp=(disabled,conn,tok)
    key=str(state)
    now=time.monotonic()
    with _SIDE_CACHE_LOCK:
        hit=_SERVICE_CACHE.get(key)
        if hit is not None and hit[0]==stamp and now-hit[1]<2.0:
            return hit[2]
    val=service_status(state)
    with _SIDE_CACHE_LOCK:
        _SERVICE_CACHE[key]=(stamp,time.monotonic(),val)
        if len(_SERVICE_CACHE)>32:
            _SERVICE_CACHE.pop(next(iter(_SERVICE_CACHE)))
    return val


def _cached_gate_tasks(state):
    folder=state/'gate-tasks'
    dir_stamp=_file_stamp(folder)
    if dir_stamp is None:
        return []
    try:
        entries=tuple((p.name,_file_stamp(p)) for p in sorted(folder.glob('*')))
    except OSError:
        return []
    key=str(state)
    now=time.monotonic()
    with _SIDE_CACHE_LOCK:
        hit=_GATE_TASKS_CACHE.get(key)
        if hit is not None and hit[0]==(dir_stamp,entries):
            has_running=hit[3]
            if not has_running or now-hit[1]<2.0:
                return hit[2]
    val=gate_tasks(state)
    has_running=any(t.get('display_status')=='running' for t in val)
    with _SIDE_CACHE_LOCK:
        _GATE_TASKS_CACHE[key]=((dir_stamp,entries),time.monotonic(),val,has_running)
        if len(_GATE_TASKS_CACHE)>32:
            _GATE_TASKS_CACHE.pop(next(iter(_GATE_TASKS_CACHE)))
    return val


def _cached_credential_audit(state):
    stamps=[]
    for raw,_,_ in AUDIT_ENTRIES:
        path=(Path(raw) if raw.startswith('~') else state/raw).expanduser()
        try:
            st=path.stat()
            stamps.append((st.st_mode,st.st_mtime_ns,st.st_size))
        except OSError:
            stamps.append(None)
    stamp=tuple(stamps)
    key=str(state)
    with _SIDE_CACHE_LOCK:
        hit=_AUDIT_CACHE.get(key)
        if hit is not None and hit[0]==stamp:
            return hit[1]
    val=credential_audit(state)
    with _SIDE_CACHE_LOCK:
        _AUDIT_CACHE[key]=(stamp,val)
        if len(_AUDIT_CACHE)>32:
            _AUDIT_CACHE.pop(next(iter(_AUDIT_CACHE)))
    return val


def _cached_safe_log(state, name):
    stamp=_file_stamp(state/name)
    if stamp is None:
        return '暂无记录'
    key=(str(state),name)
    with _SIDE_CACHE_LOCK:
        hit=_LOG_CACHE.get(key)
        if hit is not None and hit[0]==stamp:
            return hit[1]
    val=safe_log(state,name)
    with _SIDE_CACHE_LOCK:
        _LOG_CACHE[key]=(stamp,val)
        if len(_LOG_CACHE)>64:
            _LOG_CACHE.pop(next(iter(_LOG_CACHE)))
    return val


def _speed_stats_from_parts(out_sum, dur_sum, speeds, already_sorted=False):
    if not speeds:
        return {'output_tps':None,'tps_requests':0,'tps_median':None,'tps_p10':None,'tps_p90':None}
    ordered=speeds if already_sorted else sorted(speeds)
    last=len(ordered)-1
    return {
        'output_tps':round(out_sum*1000/dur_sum,1),
        'tps_requests':len(ordered),
        'tps_median':round(ordered[round(.5*last)],1),
        'tps_p10':round(ordered[round(.1*last)],1),
        'tps_p90':round(ordered[round(.9*last)],1),
    }


class _Agg:
    """Additive pre-aggregation bucket for summarize + usage_breakdown + group_costs + savings_money."""
    __slots__=(
        'count','requests','measured_requests','failed_requests','pending_requests',
        'prepared_requests','blocked_requests',
        'input_tokens','output_tokens','cached_tokens','jev_tokens',
        'before_est','after_est','timed_requests','latency_sum',
        'speed_out_sum','speed_dur_sum','speeds','speeds_sorted',
        'ub_total_input','ub_uncached','ub_output','ub_cached','ub_cache_write','cache_hit_input','cache_hit_cached',
        'cost_before','cost_after','cost_actual','cost_without_cache','cache_saved',
        'unpriced_requests','unpriced_tokens',
        'free_requests','free_tokens',
        'local_router_requests','local_router_tokens',
        'ab_input_tokens','ab_input_cost',
        'unpriced_models',
    )

    def __init__(self):
        self.count=0
        self.requests=0
        self.measured_requests=0
        self.failed_requests=0
        self.pending_requests=0
        self.prepared_requests=0
        self.blocked_requests=0
        self.input_tokens=0
        self.output_tokens=0
        self.cached_tokens=0
        self.jev_tokens=0
        self.before_est=0
        self.after_est=0
        self.timed_requests=0
        self.latency_sum=0.0
        self.speed_out_sum=0
        self.speed_dur_sum=0.0
        self.speeds=[]
        self.speeds_sorted=False
        self.ub_total_input=0
        self.ub_uncached=0
        self.ub_output=0
        self.ub_cached=0
        self.ub_cache_write=0
        self.cache_hit_input=0
        self.cache_hit_cached=0
        self.cost_before=0.0
        self.cost_after=0.0
        self.cost_actual=0.0
        self.cost_without_cache=0.0
        self.cache_saved=0.0
        self.unpriced_requests=0
        self.unpriced_tokens=0
        self.free_requests=0
        self.free_tokens=0
        self.local_router_requests=0
        self.local_router_tokens=0
        self.ab_input_tokens=0
        self.ab_input_cost=0.0
        self.unpriced_models=set()

    def add_agg(self, other):
        self.count+=other.count
        self.requests+=other.requests
        self.measured_requests+=other.measured_requests
        self.failed_requests+=other.failed_requests
        self.pending_requests+=other.pending_requests
        self.prepared_requests+=other.prepared_requests
        self.blocked_requests+=other.blocked_requests
        self.input_tokens+=other.input_tokens
        self.output_tokens+=other.output_tokens
        self.cached_tokens+=other.cached_tokens
        self.jev_tokens+=other.jev_tokens
        self.before_est+=other.before_est
        self.after_est+=other.after_est
        self.timed_requests+=other.timed_requests
        self.latency_sum+=other.latency_sum
        self.speed_out_sum+=other.speed_out_sum
        self.speed_dur_sum+=other.speed_dur_sum
        if other.speeds:
            self.speeds.extend(other.speeds)
            self.speeds_sorted=False
        self.ub_total_input+=other.ub_total_input
        self.ub_uncached+=other.ub_uncached
        self.ub_output+=other.ub_output
        self.ub_cached+=other.ub_cached
        self.ub_cache_write+=other.ub_cache_write
        self.cache_hit_input+=other.cache_hit_input
        self.cache_hit_cached+=other.cache_hit_cached
        self.cost_before+=other.cost_before
        self.cost_after+=other.cost_after
        self.cost_actual+=other.cost_actual
        self.cost_without_cache+=other.cost_without_cache
        self.cache_saved+=other.cache_saved
        self.unpriced_requests+=other.unpriced_requests
        self.unpriced_tokens+=other.unpriced_tokens
        self.free_requests+=other.free_requests
        self.free_tokens+=other.free_tokens
        self.local_router_requests+=other.local_router_requests
        self.local_router_tokens+=other.local_router_tokens
        self.ab_input_tokens+=other.ab_input_tokens
        self.ab_input_cost+=other.ab_input_cost
        if other.unpriced_models:
            self.unpriced_models.update(other.unpriced_models)

    def finalize_speeds(self):
        if not self.speeds_sorted:
            if len(self.speeds)>1:
                self.speeds.sort()
            self.speeds_sorted=True

    def to_summary_dict(self):
        before=self.before_est;after=self.after_est
        cost_actual=round(self.cost_actual,6)
        cost_without=round(self.cost_without_cache,6)
        cache_saved=round(self.cache_saved,6)
        out={
            'requests':self.requests,
            'measured_requests':self.measured_requests,
            'failed_requests':self.failed_requests,
            'pending_requests':self.pending_requests,
            'prepared_requests':self.prepared_requests,
            'blocked_requests':self.blocked_requests,
            'input_tokens':self.input_tokens,
            'output_tokens':self.output_tokens,
            'cached_tokens':self.cached_tokens,
            'jev_tokens':self.jev_tokens,
            'actual_tokens':self.input_tokens+self.output_tokens+self.jev_tokens,
            'estimated_before':before,
            'estimated_after':after,
            'estimated_saved':before-after,
            'estimated_reduction_pct':round(100*(before-after)/before,2) if before else None,
            'mean_ms':round(self.latency_sum/self.timed_requests,2) if self.timed_requests else None,
            'timed_requests':self.timed_requests,
            **_speed_stats_from_parts(self.speed_out_sum,self.speed_dur_sum,self.speeds,self.speeds_sorted),
            'uncached_input_tokens':self.ub_uncached,
            'cache_write_tokens':self.ub_cache_write,
            'cache_tokens':self.ub_cached+self.ub_cache_write,
            'model_tokens':self.ub_total_input+self.ub_output,
            'cache_hit_input_tokens':self.cache_hit_input,
            'cache_hit_cached_tokens':self.cache_hit_cached,
            'cache_hit_pct':round(100*self.cache_hit_cached/self.cache_hit_input,2) if self.cache_hit_input>0 else None,
            'cost_before_usd':round(self.cost_before,6),
            'cost_after_est_usd':round(self.cost_after,6),
            'cost_actual_usd':cost_actual,
            'cost_without_cache_usd':cost_without,
            'cache_saved_usd':cache_saved,
            'cache_cost_saved_pct':round(100*cache_saved/cost_without,2) if cost_without>0 else None,
            'unpriced_requests':self.unpriced_requests,
            'unpriced_tokens':self.unpriced_tokens,
            'free_tokens':self.free_tokens,
            'free_requests':self.free_requests,
            'local_router_tokens':self.local_router_tokens,
            'local_router_requests':self.local_router_requests,
        }
        return out

    def ab_saved_usd(self, saved_tokens):
        if not saved_tokens:
            return 0.0
        if self.ab_input_tokens<=0:
            return None
        return round(saved_tokens*(self.ab_input_cost/self.ab_input_tokens),6)


class _ModelAgg:
    """Additive pre-aggregation bucket for one (platform, model, access) card."""
    __slots__=(
        'platform','model','requests','measured_requests',
        'before_est','after_est','actual_input','actual_output','cached',
        'uncached_input','cache_write',
        'cost_before','cost_after','cost_actual','cost_without_cache','cache_saved',
        'unpriced_requests','unpriced_tokens',
        'free_requests','free_tokens',
        'local_router_requests','local_router_tokens',
        'speed_out_sum','speed_dur_sum','speeds','speeds_sorted',
        'all_priced','all_free','sources','original_models','price_sources',
    )

    def __init__(self, platform, model):
        self.platform=platform
        self.model=model
        self.requests=0
        self.measured_requests=0
        self.before_est=0
        self.after_est=0
        self.actual_input=0
        self.actual_output=0
        self.cached=0
        self.uncached_input=0
        self.cache_write=0
        self.cost_before=0.0
        self.cost_after=0.0
        self.cost_actual=0.0
        self.cost_without_cache=0.0
        self.cache_saved=0.0
        self.unpriced_requests=0
        self.unpriced_tokens=0
        self.free_requests=0
        self.free_tokens=0
        self.local_router_requests=0
        self.local_router_tokens=0
        self.speed_out_sum=0
        self.speed_dur_sum=0.0
        self.speeds=[]
        self.speeds_sorted=False
        self.all_priced=True
        self.all_free=True
        self.sources=set()
        self.original_models=set()
        self.price_sources=[]

    def add_agg(self, other):
        self.requests+=other.requests
        self.measured_requests+=other.measured_requests
        self.before_est+=other.before_est
        self.after_est+=other.after_est
        self.actual_input+=other.actual_input
        self.actual_output+=other.actual_output
        self.cached+=other.cached
        self.uncached_input+=other.uncached_input
        self.cache_write+=other.cache_write
        self.cost_before+=other.cost_before
        self.cost_after+=other.cost_after
        self.cost_actual+=other.cost_actual
        self.cost_without_cache+=other.cost_without_cache
        self.cache_saved+=other.cache_saved
        self.unpriced_requests+=other.unpriced_requests
        self.unpriced_tokens+=other.unpriced_tokens
        self.free_requests+=other.free_requests
        self.free_tokens+=other.free_tokens
        self.local_router_requests+=other.local_router_requests
        self.local_router_tokens+=other.local_router_tokens
        self.speed_out_sum+=other.speed_out_sum
        self.speed_dur_sum+=other.speed_dur_sum
        if other.speeds:
            self.speeds.extend(other.speeds)
            self.speeds_sorted=False
        if not other.all_priced:
            self.all_priced=False
        if not other.all_free:
            self.all_free=False
        self.sources.update(other.sources)
        self.original_models.update(other.original_models)
        for src in other.price_sources:
            if src not in self.price_sources:
                self.price_sources.append(src)

    def finalize_speeds(self):
        if not self.speeds_sorted:
            if len(self.speeds)>1:
                self.speeds.sort()
            self.speeds_sorted=True

    def to_dict(self):
        cost_actual=round(self.cost_actual,6)
        cost_without=round(self.cost_without_cache,6)
        cache_saved=round(self.cache_saved,6)
        return {
            'platform':self.platform,
            'model':self.model,
            'requests':self.requests,
            'measured_requests':self.measured_requests,
            'before_est':self.before_est,
            'after_est':self.after_est,
            'actual_input':self.actual_input,
            'actual_output':self.actual_output,
            'cached':self.cached,
            'uncached_input':self.uncached_input,
            'cache_write':self.cache_write,
            'cache_tokens':self.cached+self.cache_write,
            'cache_hit_pct':None if self.platform in CACHE_HIT_EXCLUDED_PLATFORMS else (round(100*self.cached/self.actual_input,2) if self.actual_input>0 else None),
            'saved_estimated':self.before_est-self.after_est,
            'cost_before_usd':round(self.cost_before,6),
            'cost_after_est_usd':round(self.cost_after,6),
            'cost_actual_usd':cost_actual,
            'cost_without_cache_usd':cost_without,
            'cache_saved_usd':cache_saved,
            'cache_cost_saved_pct':round(100*cache_saved/cost_without,2) if cost_without>0 else None,
            'unpriced_requests':self.unpriced_requests,
            'unpriced_tokens':self.unpriced_tokens,
            'free_tokens':self.free_tokens,
            'free_requests':self.free_requests,
            'local_router_tokens':self.local_router_tokens,
            'local_router_requests':self.local_router_requests,
            **_speed_stats_from_parts(self.speed_out_sum,self.speed_dur_sum,self.speeds,self.speeds_sorted),
            'priced':self.all_priced,
            'free':self.all_free,
            'price_sources':list(self.price_sources),
            'sources':sorted(self.sources),
            'original_models':sorted(self.original_models),
        }


class _PlatformDaySlice:
    __slots__=('min_at','max_at','row_indices','neg_ats','agg','series_tokens','series_cost','series_cached','series_input','has_series','model_aggs')

    def __init__(self, at_val):
        self.min_at=at_val
        self.max_at=at_val
        self.row_indices=[]
        self.neg_ats=[]
        self.agg=_Agg()
        self.series_tokens=0
        self.series_cost=0.0
        self.series_cached=0
        self.series_input=0
        self.has_series=False
        self.model_aggs={}


class _DaySlice:
    __slots__=('sday','min_at','max_at','row_indices','neg_ats','by_platform')

    def __init__(self, sday, at_val):
        self.sday=sday
        self.min_at=at_val
        self.max_at=at_val
        self.row_indices=[]
        self.neg_ats=[]
        self.by_platform={}


def _add_row_to_agg(agg, rm):
    # rm layout:
    # (0:at, 1:plat, 2:model, 3:access, 4:client_plat, 5:orig_model,
    #  6:sent, 7:ready, 8:code, 9:act_in, 10:act_out, 11:cached_raw, 12:cwrite_raw,
    #  13:b_est, 14:a_est, 15:jev, 16:latency, 17:spd_val,
    #  18:plain, 19:ub_out, 20:ub_read, 21:ub_cwrite,
    #  22:rule_priced, 23:rule_free, 24:rule_in, 25:price_src,
    #  26:cost, 27:no_cache, 28:saved, 29:ab_inp_tok, 30:ab_inp_cost)
    agg.count+=1
    sent=rm[6];ready=rm[7]
    if not ready:
        agg.blocked_requests+=1
    elif not sent:
        agg.prepared_requests+=1
    agg.jev_tokens+=rm[15]
    ab_tok=rm[29]
    if ab_tok:
        agg.ab_input_tokens+=ab_tok
        agg.ab_input_cost+=rm[30]
    if not sent:
        return
    agg.requests+=1
    code=rm[8]
    if code is None:
        agg.pending_requests+=1
    elif code!=0:
        agg.failed_requests+=1
    b_est=rm[13];a_est=rm[14]
    agg.before_est+=b_est;agg.after_est+=a_est
    act_in=rm[9]
    measured=act_in is not None
    if measured:
        act_out=rm[10]
        agg.measured_requests+=1
        agg.input_tokens+=act_in
        agg.output_tokens+=act_out
        agg.cached_tokens+=rm[11]
        agg.ub_total_input+=act_in
        agg.ub_uncached+=rm[18]
        agg.ub_output+=rm[19]
        agg.ub_cached+=rm[20]
        agg.ub_cache_write+=rm[21]
        if rm[1] not in CACHE_HIT_EXCLUDED_PLATFORMS:
            agg.cache_hit_input+=act_in
            agg.cache_hit_cached+=rm[20]
        tokens=(act_in or 0)+act_out
    else:
        tokens=0
    lat=rm[16]
    if code==0 and lat is not None:
        agg.timed_requests+=1
        agg.latency_sum+=lat
    spd=rm[17]
    if spd is not None:
        agg.speed_out_sum+=rm[10]
        agg.speed_dur_sum+=lat
        agg.speeds.append(spd)
        agg.speeds_sorted=False
    if rm[23]:
        agg.free_requests+=1
        agg.free_tokens+=tokens
    if rm[1]=='router':
        agg.local_router_requests+=1
        agg.local_router_tokens+=tokens
    if not rm[22]:
        if rm[2]:
            agg.unpriced_requests+=1
            agg.unpriced_tokens+=tokens
            agg.unpriced_models.add(rm[2])
        return
    r_in=rm[24]
    if b_est: agg.cost_before+=b_est/1e6*r_in
    if a_est: agg.cost_after+=a_est/1e6*r_in
    if measured:
        c=rm[26]
        if c: agg.cost_actual+=c
        nc=rm[27]
        if nc: agg.cost_without_cache+=nc
        sv=rm[28]
        if sv: agg.cache_saved+=sv


def _add_row_to_model_agg(magg, rm):
    magg.requests+=1
    b_est=rm[13];a_est=rm[14]
    magg.before_est+=b_est;magg.after_est+=a_est
    act_in=rm[9]
    measured=act_in is not None
    if measured:
        act_out=rm[10]
        magg.measured_requests+=1
        magg.actual_input+=act_in or 0
        magg.actual_output+=rm[19]
        magg.cached+=rm[20]
        magg.uncached_input+=rm[18]
        magg.cache_write+=rm[21]
        tokens=(act_in or 0)+act_out
    else:
        tokens=0
    spd=rm[17]
    if spd is not None:
        magg.speed_out_sum+=rm[10]
        magg.speed_dur_sum+=rm[16]
        magg.speeds.append(spd)
        magg.speeds_sorted=False
    if rm[23]:
        magg.free_requests+=1
        magg.free_tokens+=tokens
    else:
        magg.all_free=False
    if rm[1]=='router':
        magg.local_router_requests+=1
        magg.local_router_tokens+=tokens
    if not rm[22]:
        magg.all_priced=False
        magg.unpriced_requests+=1
        magg.unpriced_tokens+=tokens
    else:
        r_in=rm[24]
        if b_est: magg.cost_before+=b_est/1e6*r_in
        if a_est: magg.cost_after+=a_est/1e6*r_in
        if measured:
            c=rm[26]
            if c: magg.cost_actual+=c
            nc=rm[27]
            if nc: magg.cost_without_cache+=nc
            sv=rm[28]
            if sv: magg.cache_saved+=sv
        ps=rm[25]
        if ps is not None and ps not in magg.price_sources:
            magg.price_sources.append(ps)
    magg.sources.add(rm[4])
    magg.original_models.add(rm[5])


class _LedgerIndex:
    """In-memory versioned pre-aggregated index of tokens.sqlite3 for one cost mode."""

    def __init__(self, state, mode, version):
        self.state=Path(state)
        self.mode=mode
        self.version=version
        self.version_token=hashlib.sha256(repr(version).encode('utf-8')).hexdigest()[:16]
        self.raw_cols=()
        self.col_idx={}
        self.raw_rows=[]
        self.row_meta=[]
        self.row_norms=[]
        self.timing_map={}
        self.comparisons=[]
        self.platforms=[]
        self.days_ordered=[]  # descending by sday
        self.day_map={}
        self.all_time_plat_agg={}
        self.all_time_all_agg=_Agg()
        self.all_time_model_aggs={}  # plat -> {(plat, model, access): _ModelAgg}
        self.all_time_series_by_plat={}  # plat -> sorted list of (sday, tok, cost, cached, inp)
        self.all_time_series_all=[]
        self.plat_row_indices={}  # plat -> list of row indices (at DESC)
        self._id_map=None
        self._model_row_indices=None
        self._query_cache={}
        self._query_lock=threading.Lock()
        self._build()

    def _build(self):
        db=self.state/'tokens.sqlite3'
        raw_rows=[];comparisons=[];timing_map={};raw_cols=()
        if db.exists():
            with sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True,timeout=2) as c:
                c.execute('BEGIN')
                tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if 'turns' in tables:
                    cur=c.execute("SELECT * FROM turns WHERE platform<>'generic' ORDER BY at DESC")
                    raw_cols=tuple(d[0] for d in cur.description)
                    raw_rows=cur.fetchall()
                    if 'request_timings' in tables:
                        tcur=c.execute('SELECT * FROM request_timings')
                        tcols=tuple(d[0] for d in tcur.description)
                        tid_i=tcols.index('id')
                        for trow in tcur.fetchall():
                            timing_map[trow[tid_i]]={tcols[j]:trow[j] for j in range(len(tcols)) if j!=tid_i}
                if 'comparisons' in tables:
                    ccur=c.execute('SELECT * FROM comparisons')
                    ccols=tuple(d[0] for d in ccur.description)
                    comparisons=[dict(zip(ccols,r)) for r in ccur.fetchall()]
        self.raw_cols=raw_cols
        col_idx={name:i for i,name in enumerate(raw_cols)}
        self.col_idx=col_idx
        self.raw_rows=raw_rows
        self.timing_map=timing_map
        self.comparisons=comparisons
        if not raw_rows:
            return

        i_id=col_idx.get('id')
        i_at=col_idx.get('at')
        i_plat=col_idx.get('platform')
        i_sent=col_idx.get('sent')
        i_ready=col_idx.get('ready')
        i_code=col_idx.get('exit_code')
        i_best=col_idx.get('before_est')
        i_aest=col_idx.get('after_est')
        i_ain=col_idx.get('actual_input')
        i_aout=col_idx.get('actual_output')
        i_cached=col_idx.get('cached')
        i_cwrite=col_idx.get('cache_creation')
        i_jevin=col_idx.get('jev_actual_input')
        i_jevout=col_idx.get('jev_actual_output')
        i_model=col_idx.get('model')
        i_dur=col_idx.get('duration_ms')
        i_prov=col_idx.get('provider_id')
        has_client_col='client_platform' in col_idx

        # Pass 1: normalize distinct (raw_platform, raw_model, raw_provider_id)
        norm_cache={}
        distinct_lower_models=set()
        for row in raw_rows:
            rp=row[i_plat] if i_plat is not None else None
            rm=row[i_model] if i_model is not None else None
            rprov=row[i_prov] if i_prov is not None else None
            nkey=(rp,rm,rprov)
            if nkey not in norm_cache:
                probe={'platform':rp,'model':rm}
                if i_prov is not None:
                    probe['provider_id']=rprov
                display_platform(probe)
                dp=probe['platform']
                dm=probe.get('model')
                cp=probe.get('client_platform')
                pp=probe.get('pricing_platform')
                om=probe.get('original_model')
                re_eff=probe.get('reasoning_effort')
                access=cp if dp=='deepai' else None
                norm_cache[nkey]=(dp,dm,cp,pp,om,re_eff,access)
                distinct_lower_models.add(str(dm or '').lower())

        raw_rules=prices.load_rules(self.state,self.mode)
        rules_dict={name:prices.price_for(name,raw_rules,mode=self.mode) for name in distinct_lower_models}
        rule_cache={}
        source_cache={}
        is_official=self.mode==prices.MODE_OFFICIAL

        def get_rule(dm, pplat):
            rkey=(dm,pplat)
            if rkey not in rule_cache:
                rule=prices.price_for(dm,rules_dict,platform=pplat,mode=self.mode)
                ps=None
                if is_official and rule is not None and rule.get('source'):
                    rid=id(rule)
                    ps=source_cache.get(rid)
                    if ps is None:
                        ps={k:rule[k] for k in _PRICE_SOURCE_FIELDS if k in rule}
                        source_cache[rid]=ps
                simple=bool(rule is not None and not rule.get('effective_until')
                            and not rule.get('long_context_threshold') and not rule.get('estimate_cache'))
                rule_cache[rkey]=(rule,rule is not None,prices.is_free(rule),ps,simple,
                                  rule['input'] if rule is not None else 0.0,
                                  rule['output'] if rule is not None else 0.0,
                                  rule['cache_read'] if rule is not None else 0.0,
                                  rule['cache_write'] if rule is not None else 0.0)
            return rule_cache[rkey]

        day_bucket_cache={}
        fromtimestamp=datetime.datetime.fromtimestamp
        day_map=self.day_map
        plat_row_indices=self.plat_row_indices
        row_meta=[None]*len(raw_rows)
        row_norms=[None]*len(raw_rows)
        all_platforms=set()

        all_time_plat_agg=self.all_time_plat_agg
        all_time_all_agg=self.all_time_all_agg
        all_time_model_aggs=self.all_time_model_aggs
        all_series_map={}
        plat_series_map={}

        for idx,row in enumerate(raw_rows):
            at_val=row[i_at] if i_at is not None else 0.0
            at_num=float(at_val) if at_val is not None else 0.0
            hkey=int(at_num)//1800
            sday=day_bucket_cache.get(hkey)
            if sday is None:
                sday=fromtimestamp(at_num).date().isoformat()
                day_bucket_cache[hkey]=sday

            rp=row[i_plat] if i_plat is not None else None
            rm_raw=row[i_model] if i_model is not None else None
            rprov=row[i_prov] if i_prov is not None else None
            if has_client_col:
                probe=dict(zip(raw_cols,row))
                display_platform(probe)
                norm=(probe['platform'],probe.get('model'),probe.get('client_platform'),
                      probe.get('pricing_platform'),probe.get('original_model'),
                      probe.get('reasoning_effort'),probe.get('client_platform') if probe['platform']=='deepai' else None)
            else:
                norm=norm_cache[(rp,rm_raw,rprov)]
            row_norms[idx]=norm
            dp,dm,cp,pp,om,_,access=norm
            all_platforms.add(dp)

            sent=row[i_sent] if i_sent is not None else 0
            ready=row[i_ready] if i_ready is not None else sent
            code=row[i_code] if i_code is not None else None
            b_est=(row[i_best] or 0) if i_best is not None else 0
            a_est=(row[i_aest] or 0) if i_aest is not None else 0
            act_in=row[i_ain] if i_ain is not None else None
            act_out=(row[i_aout] or 0) if i_aout is not None else 0
            cached_raw=(row[i_cached] or 0) if i_cached is not None else 0
            cwrite_raw=(row[i_cwrite] or 0) if i_cwrite is not None else 0
            jev=((row[i_jevin] or 0) if i_jevin is not None else 0)+((row[i_jevout] or 0) if i_jevout is not None else 0)

            rid=row[i_id] if i_id is not None else None
            tdict=timing_map.get(rid) if timing_map else None
            if tdict is not None and tdict.get('total_ms') is not None:
                lat=tdict['total_ms']
            else:
                lat=row[i_dur] if i_dur is not None else None

            if sent and code==0 and act_out>0 and lat and lat>0:
                spd_val=act_out*1000/lat
            else:
                spd_val=None

            if act_in is not None:
                ti=act_in if act_in>0 else 0
                rc=cached_raw if cached_raw>0 else 0
                if rc>ti: rc=ti
                cw=cwrite_raw if cwrite_raw>0 else 0
                rem=ti-rc
                if cw>rem: cw=rem
                plain=ti-rc-cw
                ub_out=act_out
            else:
                plain=ub_out=rc=cw=0

            pplat=pp if pp is not None else dp
            cost=no_cache=saved=None
            rule_priced=False;rule_free=False;r_in=0.0;ps=None
            ab_inp_tok=0;ab_inp_cost=0.0

            if sent:
                rule,rule_priced,rule_free,ps,simple,r_in,r_out,r_cr,r_cw=get_rule(dm,pplat)
                if rule_priced and act_in is not None:
                    if simple:
                        ti0=act_in or 0
                        c0=cached_raw if cached_raw<=ti0 else ti0
                        cw0=cwrite_raw if cwrite_raw<=ti0-c0 else ti0-c0
                        pl0=ti0-c0-cw0
                        cost=round(pl0/1e6*r_in+cw0/1e6*r_cw+c0/1e6*r_cr+act_out/1e6*r_out,6)
                        no_cache=round(ti0/1e6*r_in+act_out/1e6*r_out,6)
                        saved=round(no_cache-cost,6)
                    else:
                        bd=prices.row_cost_breakdown(dm,act_in,act_out if i_aout is not None and row[i_aout] is not None else None,
                                                     row[i_cached] if i_cached is not None else None,
                                                     rules_dict,cache_creation=row[i_cwrite] if i_cwrite is not None else None,
                                                     platform=pplat,rule=rule,mode=self.mode,at=at_val)
                        if bd is not None:
                            cost,no_cache,saved=bd
                    if cost is not None:
                        ab_inp_tok=act_in or 0
                        ab_inp_cost=cost-act_out/1e6*r_out
            elif act_in is not None:
                # Match savings_money() exact semantics for non-sent measured rows.
                rule,rp2,_,_,_,_,r_out2,_,_=get_rule(dm,dp)
                if rp2:
                    c2=prices.row_cost(dm,act_in,row[i_aout] if i_aout is not None else None,
                                       row[i_cached] if i_cached is not None else None,
                                       rules_dict,cache_creation=row[i_cwrite] if i_cwrite is not None else None,
                                       platform=dp,rule=rule)
                    if c2 is not None:
                        ab_inp_tok=act_in or 0
                        ab_inp_cost=c2-act_out/1e6*r_out2

            rm=(at_num,dp,dm,access,cp if cp is not None else dp,om if om is not None else dm,
                sent,ready,code,act_in,act_out,cached_raw,cwrite_raw,
                b_est,a_est,jev,lat,spd_val,
                plain,ub_out,rc,cw,
                rule_priced,rule_free,r_in,ps,
                cost,no_cache,saved,ab_inp_tok,ab_inp_cost)
            row_meta[idx]=rm

            # Maintain per-platform ordered row index list (at DESC)
            plist=plat_row_indices.get(dp)
            if plist is None:
                plat_row_indices[dp]=[idx]
            else:
                plist.append(idx)

            # Maintain day slice + per-platform day slice
            dslice=day_map.get(sday)
            if dslice is None:
                dslice=_DaySlice(sday,at_num)
                day_map[sday]=dslice
            else:
                if at_num<dslice.min_at: dslice.min_at=at_num
                if at_num>dslice.max_at: dslice.max_at=at_num
            dslice.row_indices.append(idx)
            dslice.neg_ats.append(-at_num)

            pslice=dslice.by_platform.get(dp)
            if pslice is None:
                pslice=_PlatformDaySlice(at_num)
                dslice.by_platform[dp]=pslice
            else:
                if at_num<pslice.min_at: pslice.min_at=at_num
                if at_num>pslice.max_at: pslice.max_at=at_num
            pslice.row_indices.append(idx)
            pslice.neg_ats.append(-at_num)

            _add_row_to_agg(pslice.agg,rm)
            pagg_all=all_time_plat_agg.get(dp)
            if pagg_all is None:
                pagg_all=_Agg();all_time_plat_agg[dp]=pagg_all
            _add_row_to_agg(pagg_all,rm)
            _add_row_to_agg(all_time_all_agg,rm)
            if sent:
                pslice.has_series=True
                tok_delta=(act_in or 0)+act_out
                pslice.series_tokens+=tok_delta
                track_hit=dp not in CACHE_HIT_EXCLUDED_PLATFORMS
                inp_delta=(act_in or 0) if (act_in is not None and track_hit) else 0
                c_cap=(cached_raw if cached_raw<=(act_in or 0) else (act_in or 0)) if (act_in is not None and track_hit) else 0
                cost_delta=(cost or 0.0) if act_in is not None else 0.0
                if act_in is not None:
                    pslice.series_input+=inp_delta
                    pslice.series_cached+=c_cap
                    if cost:
                        pslice.series_cost+=cost
                # Accumulate all-time series in exact at DESC row order
                sa=all_series_map.get(sday)
                if sa is None:
                    all_series_map[sday]=[tok_delta,cost_delta,c_cap,inp_delta]
                else:
                    sa[0]+=tok_delta;sa[1]+=cost_delta;sa[2]+=c_cap;sa[3]+=inp_delta
                pm_s=plat_series_map.get(dp)
                if pm_s is None:
                    pm_s={};plat_series_map[dp]=pm_s
                sp=pm_s.get(sday)
                if sp is None:
                    pm_s[sday]=[tok_delta,cost_delta,c_cap,inp_delta]
                else:
                    sp[0]+=tok_delta;sp[1]+=cost_delta;sp[2]+=c_cap;sp[3]+=inp_delta
                if dm:
                    mkey=(dp,dm,access)
                    magg=pslice.model_aggs.get(mkey)
                    if magg is None:
                        magg=_ModelAgg(dp,dm)
                        pslice.model_aggs[mkey]=magg
                    _add_row_to_model_agg(magg,rm)
                    pm_all=all_time_model_aggs.get(dp)
                    if pm_all is None:
                        pm_all={};all_time_model_aggs[dp]=pm_all
                    magg_all=pm_all.get(mkey)
                    if magg_all is None:
                        magg_all=_ModelAgg(dp,dm)
                        pm_all[mkey]=magg_all
                    _add_row_to_model_agg(magg_all,rm)

        self.row_meta=row_meta
        self.row_norms=row_norms
        self.platforms=sorted(all_platforms)
        self.days_ordered=sorted(day_map.values(),key=lambda d:d.sday,reverse=True)

        # Finalize sorted speeds for all buckets
        for dslice in self.days_ordered:
            for pslice in dslice.by_platform.values():
                pslice.agg.finalize_speeds()
                for magg in pslice.model_aggs.values():
                    magg.finalize_speeds()
        all_time_all_agg.finalize_speeds()
        for pagg in all_time_plat_agg.values():
            pagg.finalize_speeds()
        for pm in all_time_model_aggs.values():
            for magg in pm.values():
                magg.finalize_speeds()
        self.all_time_series_all=sorted((sday,vals[0],vals[1],vals[2],vals[3]) for sday,vals in all_series_map.items())
        for dp in self.platforms:
            smap=plat_series_map.get(dp,{})
            self.all_time_series_by_plat[dp]=sorted((sday,v[0],v[1],v[2],v[3]) for sday,v in smap.items())

    def materialize_row(self, idx, include_private=False):
        row=self.raw_rows[idx]
        d=dict(zip(self.raw_cols,row))
        if 'ready' not in d:
            d['ready']=d['sent']
        if self.timing_map:
            tdict=self.timing_map.get(d.get('id'))
            if tdict:
                d.update(tdict)
        dp,dm,cp,pp,om,re_eff,_=self.row_norms[idx]
        d['platform']=dp
        if cp is not None: d['client_platform']=cp
        if pp is not None: d['pricing_platform']=pp
        if om is not None: d['original_model']=om
        if re_eff is not None: d['reasoning_effort']=re_eff
        d['model']=dm
        rm=self.row_meta[idx]
        sent=rm[6];ready=rm[7];code=rm[8]
        d['status']='blocked' if not ready else 'prepared' if not sent else 'pending' if code is None else 'success' if code==0 else 'failed'
        d['output_tps']=round(rm[17],1) if rm[17] is not None else None
        if d.get('before_est') is None and d.get('after_est') is None:
            d['saved_estimated']=None
        else:
            d['saved_estimated']=(d.get('before_est') or 0)-(d.get('after_est') or 0)
        if include_private and sent:
            # Attach private price memo fields only when backboard bill reconciliation needs them.
            d['_cost']=rm[26]
            d['_no_cache_cost']=rm[27]
            d['_cache_saved']=rm[28]
            if rm[22]:
                d['_rule']={'input':rm[24],'output':0.0} if not rm[23] else {'input':0.0,'output':0.0}
            else:
                d['_rule']=None
        return d

    def _ensure_id_map(self):
        if self._id_map is None:
            i_id=self.col_idx.get('id')
            if i_id is None:
                self._id_map={}
            else:
                self._id_map={row[i_id]:idx for idx,row in enumerate(self.raw_rows)}
        return self._id_map

    def _covered_rows(self, bills, platform, since, day_start, day_end, model):
        if not bills:
            return []
        id_map=self._ensure_id_map()
        needed=set()
        for b in bills:
            needed.update(b['covered_ids'])
        out=[]
        for rid in needed:
            idx=id_map.get(rid)
            if idx is None:
                continue
            rm=self.row_meta[idx]
            at_num=rm[0]
            if day_start is not None and not (day_start<=at_num<day_end):
                continue
            if platform!='all' and rm[1]!=platform:
                continue
            if since and at_num<since:
                continue
            if model is not None and rm[2]!=model:
                continue
            out.append(self.materialize_row(idx,include_private=True))
        return out

    def _boundary_cut_key(self, platform, since):
        """Exact boundary signature for rolling week/month windows (~5us)."""
        sig=[]
        for dslice in self.days_ordered:
            if dslice.max_at<since:
                break
            if dslice.min_at>=since:
                continue
            if platform=='all':
                k=bisect_right(dslice.neg_ats,-since)
                sig.append((dslice.sday,k))
            else:
                ps=dslice.by_platform.get(platform)
                if ps is not None and ps.max_at>=since and ps.min_at<since:
                    k=bisect_right(ps.neg_ats,-since)
                    sig.append((dslice.sday,k))
        return tuple(sig)

    def _ensure_model_indices(self):
        if self._model_row_indices is None:
            m_map={}
            for idx,rm in enumerate(self.row_meta):
                m=rm[2]
                lst=m_map.get(m)
                if lst is None:
                    m_map[m]=[idx]
                else:
                    lst.append(idx)
            self._model_row_indices=m_map
        return self._model_row_indices

    def _collect_recent(self, platform, since, day_start, day_end, model, limit):
        out=[]
        if day_start is None and model is None:
            indices=range(len(self.raw_rows)) if platform=='all' else self.plat_row_indices.get(platform,())
            rm_list=self.row_meta
            for idx in indices:
                if since and rm_list[idx][0]<since:
                    break
                out.append(self.materialize_row(idx))
                if len(out)>=limit:
                    break
            return out
        if model is not None:
            rm_list=self.row_meta
            for idx in self._ensure_model_indices().get(model,()):
                rm=rm_list[idx]
                at_num=rm[0]
                if since and at_num<since:
                    break
                if day_start is not None and not (day_start<=at_num<day_end):
                    continue
                if platform!='all' and rm[1]!=platform:
                    continue
                out.append(self.materialize_row(idx))
                if len(out)>=limit:
                    break
            return out
        # Filtered by day: walk days_ordered (at DESC) and stop at limit
        rm_list=self.row_meta
        for dslice in self.days_ordered:
            if day_start is not None and dslice.max_at<day_start:
                break
            if day_end is not None and dslice.min_at>=day_end:
                continue
            if since and dslice.max_at<since:
                break
            if platform=='all':
                idxs=dslice.row_indices
            else:
                ps=dslice.by_platform.get(platform)
                if ps is None: continue
                idxs=ps.row_indices
            for idx in idxs:
                rm=rm_list[idx]
                at_num=rm[0]
                if day_start is not None and not (day_start<=at_num<day_end):
                    continue
                if since and at_num<since:
                    break
                out.append(self.materialize_row(idx))
                if len(out)>=limit:
                    return out
        return out

    def query(self, period, platform, since, day, day_start, day_end, model, bills_stamp):
        if day is not None:
            cut_key=('day',day,period,self._boundary_cut_key(platform,since) if period!='all' else ())
        elif period=='all':
            cut_key=('all',)
        elif period=='today':
            cut_key=('today',since)
        else:
            cut_key=(period,self._boundary_cut_key(platform,since))
        ckey=(period,platform,model,day,cut_key,bills_stamp)
        with self._query_lock:
            cached=self._query_cache.get(ckey)
            if cached is not None:
                return cached

        result=self._compute_query(period,platform,since,day,day_start,day_end,model)
        with self._query_lock:
            self._query_cache[ckey]=result
            if len(self._query_cache)>128:
                self._query_cache.pop(next(iter(self._query_cache)))
        return result

    def _compute_query(self, period, platform, since, day, day_start, day_end, model):
        rm_list=self.row_meta
        # 1. Determine platforms, day_total, day_recent, and series (pre-period, pre-model)
        if day is None:
            platforms=list(self.platforms)
            day_total=None;day_recent=None
            if platform=='all':
                series_src=self.all_time_series_all
            else:
                series_src=self.all_time_series_by_plat.get(platform,())
            series_map={sday:{'tokens':t,'cost':c,'cached':ca,'input':inp} for sday,t,c,ca,inp in series_src}
        else:
            day_platforms=set()
            day_count=0
            series_map={}
            for dslice in self.days_ordered:
                if dslice.max_at<day_start: break
                if dslice.min_at>=day_end: continue
                full_day=dslice.min_at>=day_start and dslice.max_at<day_end
                if full_day:
                    day_platforms.update(dslice.by_platform.keys())
                    targets=dslice.by_platform.items() if platform=='all' else ((platform,dslice.by_platform[platform]),) if platform in dslice.by_platform else ()
                    for _,ps in targets:
                        day_count+=len(ps.row_indices)
                        if ps.has_series:
                            b=series_map.setdefault(dslice.sday,{'tokens':0,'cost':0.0,'cached':0,'input':0})
                            b['tokens']+=ps.series_tokens
                            b['cost']+=ps.series_cost
                            b['cached']+=ps.series_cached
                            b['input']+=ps.series_input
                else:
                    for idx in dslice.row_indices:
                        rm=rm_list[idx]
                        if not (day_start<=rm[0]<day_end): continue
                        day_platforms.add(rm[1])
                        if platform!='all' and rm[1]!=platform: continue
                        day_count+=1
                        if rm[6]:
                            b=series_map.setdefault(dslice.sday,{'tokens':0,'cost':0.0,'cached':0,'input':0})
                            b['tokens']+=(rm[9] or 0)+rm[10]
                            if rm[9] is not None:
                                if rm[1] not in CACHE_HIT_EXCLUDED_PLATFORMS:
                                    b['input']+=rm[9] or 0
                                    b['cached']+=rm[11] if rm[11]<=(rm[9] or 0) else (rm[9] or 0)
                                if rm[26]: b['cost']+=rm[26]
            platforms=sorted(day_platforms)
            day_total=day_count
            day_recent=self._collect_recent(platform,0,day_start,day_end,None,300)

        # 2. Aggregate per-platform (post platform + period + day, pre-model)
        if day is None and period=='all' and model is None:
            if platform=='all':
                plat_aggs=self.all_time_plat_agg
                total_agg=self.all_time_all_agg
                model_aggs_merged={}
                for pm in self.all_time_model_aggs.values():
                    model_aggs_merged.update(pm)
            else:
                pagg=self.all_time_plat_agg.get(platform)
                plat_aggs={platform:pagg} if pagg is not None else {}
                total_agg=pagg if pagg is not None else _Agg()
                model_aggs_merged=self.all_time_model_aggs.get(platform,{})
        else:
            plat_aggs={}
            model_aggs_merged={}
            eff_since=since if period!='all' else 0
            for dslice in self.days_ordered:
                if day_start is not None and dslice.max_at<day_start: break
                if day_end is not None and dslice.min_at>=day_end: continue
                if eff_since and dslice.max_at<eff_since: break
                full_day=(not eff_since or dslice.min_at>=eff_since) and (day_start is None or (dslice.min_at>=day_start and dslice.max_at<day_end))
                targets=dslice.by_platform.items() if platform=='all' else ((platform,dslice.by_platform[platform]),) if platform in dslice.by_platform else ()
                if full_day:
                    for dp,ps in targets:
                        pagg=plat_aggs.get(dp)
                        if pagg is None:
                            pagg=_Agg();plat_aggs[dp]=pagg
                        pagg.add_agg(ps.agg)
                        if model is None:
                            for mkey,magg in ps.model_aggs.items():
                                tot=model_aggs_merged.get(mkey)
                                if tot is None:
                                    tot=_ModelAgg(magg.platform,magg.model)
                                    model_aggs_merged[mkey]=tot
                                tot.add_agg(magg)
                else:
                    for dp,ps in targets:
                        if day_start is None and eff_since:
                            k=bisect_right(ps.neg_ats,-eff_since)
                            slice_idxs=ps.row_indices[:k]
                        else:
                            slice_idxs=[i for i in ps.row_indices
                                        if (not eff_since or rm_list[i][0]>=eff_since)
                                        and (day_start is None or day_start<=rm_list[i][0]<day_end)]
                        if not slice_idxs:
                            continue
                        pagg=plat_aggs.get(dp)
                        if pagg is None:
                            pagg=_Agg();plat_aggs[dp]=pagg
                        for idx in slice_idxs:
                            rm=rm_list[idx]
                            _add_row_to_agg(pagg,rm)
                            if model is None and rm[6] and rm[2]:
                                mkey=(rm[1],rm[2],rm[3])
                                tot=model_aggs_merged.get(mkey)
                                if tot is None:
                                    tot=_ModelAgg(rm[1],rm[2])
                                    model_aggs_merged[mkey]=tot
                                _add_row_to_model_agg(tot,rm)
            if model is not None:
                # Re-aggregate total_agg & model_aggs_merged strictly for rows matching model
                total_agg=_Agg()
                model_aggs_merged={}
                for idx in self._ensure_model_indices().get(model,()):
                    rm=rm_list[idx]
                    if eff_since and rm[0]<eff_since: break
                    if day_start is not None and not (day_start<=rm[0]<day_end): continue
                    if platform!='all' and rm[1]!=platform: continue
                    _add_row_to_agg(total_agg,rm)
                    if rm[6] and rm[2]:
                        mkey=(rm[1],rm[2],rm[3])
                        tot=model_aggs_merged.get(mkey)
                        if tot is None:
                            tot=_ModelAgg(rm[1],rm[2])
                            model_aggs_merged[mkey]=tot
                        _add_row_to_model_agg(tot,rm)
            else:
                if len(plat_aggs)==1:
                    total_agg=next(iter(plat_aggs.values()))
                else:
                    total_agg=_Agg()
                    for pagg in plat_aggs.values():
                        total_agg.add_agg(pagg)

        # 3. Comparisons + groups
        display_names=set(plat_aggs.keys())
        comparisons=[{**c,'platform':'router' if c['platform']=='zcode' and 'zcode' not in display_names and 'router' in display_names else c['platform']} for c in self.comparisons]
        ab_tokens,ab_pairs,ab_baseline=ab_by_platform(comparisons)
        groups=[]
        for name in sorted(plat_aggs.keys()):
            pagg=plat_aggs[name]
            saved=ab_tokens.get(name,0);base=ab_baseline.get(name,0)
            groups.append({
                'platform':name,
                **pagg.to_summary_dict(),
                'ab_saved_tokens':saved,
                'ab_pairs':ab_pairs.get(name,0),
                'ab_reduction_pct':round(100*saved/base,2) if base else None,
                'ab_saved_usd':pagg.ab_saved_usd(saved) if ab_pairs.get(name) else None,
            })
        before=number_sum(comparisons,'baseline_input');after=number_sum(comparisons,'filtered_input')
        summary=total_agg.to_summary_dict()
        models=[magg.to_dict() for _,magg in sorted(model_aggs_merged.items(),key=lambda kv:(kv[0][0],kv[0][1] is not None,str(kv[0][1])))]
        unpriced_models=sorted(total_agg.unpriced_models)
        eff_since=since if period!='all' else 0
        recent=self._collect_recent(platform,eff_since,day_start,day_end,model,500 if model is not None else 300)

        # 4. Backboard billing reconciliation (fast no-op when file absent)
        bills=backboard_billing(self.state,platform,max(since,day_start or 0),day_end,model,self.mode)
        all_bills=backboard_billing(self.state,platform,day_start or 0,day_end,None,self.mode)
        group_bills=backboard_billing(self.state,platform,max(since,day_start or 0),day_end,None,self.mode)
        if bills:
            cov_rows=self._covered_rows(bills,platform,eff_since,day_start,day_end,model)
            summary=merge_backboard_totals(summary,cov_rows,bills,self.mode)
        router=next((g for g in groups if g['platform']=='router'),None)
        if group_bills and router is None:
            router={'platform':'router',**_Agg().to_summary_dict(),
                    'ab_saved_tokens':0,'ab_pairs':0,'ab_reduction_pct':None,'ab_saved_usd':None}
            groups.append(router)
            if 'router' not in platforms:
                platforms.append('router')
        if router is not None and group_bills:
            cov_router=self._covered_rows(group_bills,'router',eff_since,day_start,day_end,None)
            merge_backboard_totals(router,cov_router,group_bills,self.mode)
        if bills:
            cov_models=self._covered_rows(bills,platform,eff_since,day_start,day_end,model)
            for name in {bill['model'] for bill in bills}:
                model_bills=[bill for bill in bills if bill['model']==name]
                item=next((it for it in models if it['platform']=='router' and it['model']==name),None)
                if item is None:
                    item={'platform':'router','model':name,'requests':0,'measured_requests':0,
                          'before_est':0,'after_est':0,'actual_input':0,'actual_output':0,
                          'cached':0,'uncached_input':0,'cache_write':0,'cache_tokens':0,
                          'cache_hit_pct':None,'sources':['router'],'price_sources':[],'original_models':[name],
                          **group_costs([],{},self.mode),**speed_stats([])}
                    models.append(item)
                merge_backboard_totals(item,cov_models,model_bills,self.mode,model_totals=True)
        for bill in all_bills:
            bucket=series_map.setdefault(bill['date'],{'tokens':0,'cost':0.0,'cached':0,'input':0})
            covered=self._covered_rows([bill],platform,0,day_start,day_end,None)
            bucket['tokens']+=bill['tokens']-number_sum(covered,'actual_input')-number_sum(covered,'actual_output')
            bucket['input']+=bill['input_tokens']-number_sum(covered,'actual_input')
            bucket['cached']+=bill['cached_tokens']-number_sum(covered,'cached')
            bucket['cost']+=(bill['cost'] or 0)-sum(r.get('_cost') or 0 for r in covered)

        series=[{'day':sday,'tokens':b['tokens'],'cost':round(b['cost'],4),
                 'cached':b['cached'],'input':b['input'],
                 'hitrate':round(100*b['cached']/b['input'],2) if b['input'] else None}
                for sday,b in sorted(series_map.items())]
        return {
            'platforms':platforms,
            'summary':summary,
            'by_platform':groups,
            'by_model':models,
            'unpriced_models':unpriced_models,
            'recent':recent,
            'day_recent':day_recent,
            'day_total':day_total,
            'series':series,
            'global_ab':{'pairs':len(comparisons),'before':before,'after':after,'saved':before-after,
                         'reduction_pct':round(100*(before-after)/before,2) if before else None},
        }


_LEDGER_INDEX_LOCK=threading.Lock()
_LEDGER_INDEX_CACHE={}
_LEDGER_INDEX_INFLIGHT={}
_LEDGER_INDEX_MAX=8


def _ledger_version(state, mode):
    state=Path(state)
    cache_rate_hit=prices._CACHE_RATE.get(str(prices.STATE))
    return (
        _db_fingerprint(state/'tokens.sqlite3'),
        _file_stamp(prices.config_path(state)),
        mode,
        os.environ.get('TZ'),
        time.tzname,
        cache_rate_hit[0] if cache_rate_hit else None,
    )


def _get_ledger_index(state, mode):
    state=Path(state)
    ver=_ledger_version(state,mode)
    key=(str(state),mode)
    with _LEDGER_INDEX_LOCK:
        hit=_LEDGER_INDEX_CACHE.get(key)
        if hit is not None and hit.version==ver:
            return hit
        flight_key=(key,ver)
        flight=_LEDGER_INDEX_INFLIGHT.get(flight_key)
        owner=flight is None
        if owner:
            flight={'done':threading.Event()}
            _LEDGER_INDEX_INFLIGHT[flight_key]=flight
    if not owner:
        flight['done'].wait()
        if 'error' in flight:
            raise flight['error']
        return flight['index']
    try:
        idx=_LedgerIndex(state,mode,ver)
        settled_ver=_ledger_version(state,mode)
        if settled_ver!=idx.version:
            idx.version=settled_ver
            idx.version_token=hashlib.sha256(repr(settled_ver).encode('utf-8')).hexdigest()[:16]
        with _LEDGER_INDEX_LOCK:
            _LEDGER_INDEX_CACHE[key]=idx
            if len(_LEDGER_INDEX_CACHE)>_LEDGER_INDEX_MAX:
                oldest=next(iter(_LEDGER_INDEX_CACHE))
                if oldest!=key:
                    del _LEDGER_INDEX_CACHE[oldest]
        flight['index']=idx
        return idx
    except BaseException as err:
        flight['error']=err
        raise
    finally:
        with _LEDGER_INDEX_LOCK:
            _LEDGER_INDEX_INFLIGHT.pop(flight_key,None)
            flight['done'].set()


def stats_version_token(state, mode=None):
    """Short opaque version string for HTTP ETag / client-side cache validation."""
    state=Path(state)
    m=prices.load_mode(state) if mode is None else prices.normalize_mode(mode)
    ver=(_ledger_version(state,m),_file_stamp(state/'backboard-billing.json'))
    return hashlib.sha256(repr(ver).encode('utf-8')).hexdigest()[:16]


def snapshot(state, period='all', platform='all', now=None, health=True, model=None, day=None, cost_mode=None):
    state=Path(state);now=time.time() if now is None else now
    # Every money figure in one payload uses the same mode (persisted toggle
    # unless the caller pins one).
    mode=prices.load_mode(state) if cost_mode is None else prices.normalize_mode(cost_mode)
    if period not in ('all','today','week','month'):raise ValueError('Unknown period')
    today=datetime.datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
    since={'all':0,'today':today,'week':now-7*86400,'month':now-30*86400}[period]
    day_start=day_end=None
    if day:
        if not re.fullmatch(r'\d{4}-\d{2}(-\d{2})?',day):raise ValueError('Unknown day')
        fmt='%Y-%m' if len(day)==7 else '%Y-%m-%d'
        datetime.datetime.strptime(day,fmt)  # range check; ValueError → route 400
        if len(day)==7:
            y,m=int(day[:4]),int(day[5:7])
            day_start=datetime.datetime(y,m,1).timestamp()
            day_end=datetime.datetime(y+1,1,1).timestamp() if m==12 else datetime.datetime(y,m+1,1).timestamp()
        else:
            d=datetime.date(int(day[:4]),int(day[5:7]),int(day[8:10]))
            nxt=d+datetime.timedelta(days=1)
            day_start=datetime.datetime(d.year,d.month,d.day).timestamp()
            day_end=datetime.datetime(nxt.year,nxt.month,nxt.day).timestamp()

    index=_get_ledger_index(state,mode)
    bills_stamp=_file_stamp(state/'backboard-billing.json')
    q=index.query(period,platform,since,day,day_start,day_end,model,bills_stamp)

    if model is not None or day:
        memory=None;workbench=None;audit=None;tasks_view=None
    else:
        memory=project_rows()
        tasks_view=_cached_gate_tasks(state)
        workbench=merge_workbench_roots(memory['rows'],state,tasks_view)
        audit=_cached_credential_audit(state)

    return {
        'updated_at':now,
        'service':_cached_service_status(state) if health else 'offline',
        'state_dir':str(state),
        'period':period,
        'platform':platform,
        'platforms':list(q['platforms']),
        'cost_mode':mode,
        'summary':dict(q['summary']),
        'by_platform':[dict(g) for g in q['by_platform']],
        'by_model':[dict(m) for m in q['by_model']],
        'unpriced_models':list(q['unpriced_models']),
        'prices_file':str(prices.config_path(state)),
        'recent':q['recent'],
        'day_recent':q['day_recent'],
        'day_total':q['day_total'],
        'series':q['series'],
        'workbench':workbench,
        'workbench_error':memory['error'] if memory else None,
        'audit':audit,
        'gate_tasks':tasks_view,
        'global_ab':dict(q['global_ab']),
        'logs':{'service':_cached_safe_log(state,'service.log'),'metrics':_cached_safe_log(state,'metrics.jsonl')},
    }


SNAPSHOT_TTL=30.0
SNAPSHOT_PROBE_SKIP=2.0
SNAPSHOT_CACHE_MAX=256
_snapshot_cache_lock=threading.Lock()
_snapshot_cache={}
_snapshot_inflight={}

def _stats_version(state):
    """Cheap fingerprint of the inputs snapshot() reads. Equal versions ⇒ equal
    output (inputs too costly to probe are bounded by SNAPSHOT_TTL instead)."""
    try:
        state=Path(state);parts=[]
        db_fp=_db_fingerprint(state/'tokens.sqlite3')
        if db_fp is not None:
            parts.append(('tokens.sqlite3',db_fp))
        folder=state/'gate-tasks'
        if folder.is_dir():
            # Task-status writes accompany every real transition; externally
            # killed pids are caught by the SNAPSHOT_TTL backstop instead.
            for path in sorted(folder.glob('*')):
                stamp=_file_stamp(path)
                if stamp:parts.append(('gate-tasks/'+path.name,*stamp))
        for name in ('service.log','metrics.jsonl','connection.json','access-token','disabled','backboard-billing.json'):
            parts.append((name,_file_stamp(state/name)))
        parts.append(('prices',_file_stamp(prices.config_path(state))))
        return tuple(parts)
    except OSError:
        return ('probe-error',time.time())

def snapshot_cached(state, period='all', platform='all', model=None, day=None):
    """snapshot() behind a data-version cache with stale-while-revalidate. The
    console polls every five seconds from several clients. Both the version
    probe and recompute run off the request path once a value is cached. Cold
    requests for the same filters share one computation."""
    # The cost mode is part of the key: after a toggle the other mode's cached
    # snapshot must never be served stale-while-revalidate.
    mode=prices.load_mode(state)
    key=(str(state),period,platform,model,day,datetime.datetime.now().strftime('%Y-%m-%d'),mode)
    now=time.monotonic()
    with _snapshot_cache_lock:
        entry=_snapshot_cache.get(key)
        if entry is not None:
            if now-entry.get('checked',entry['at'])>=SNAPSHOT_PROBE_SKIP and not entry.get('running'):
                entry['running']=True
                threading.Thread(target=_snapshot_recompute,args=(state,period,platform,model,day,key,mode),daemon=True).start()
            return entry['data']
        flight=_snapshot_inflight.get(key)
        owner=flight is None
        if owner:
            flight={'done':threading.Event()};_snapshot_inflight[key]=flight
    if not owner:
        flight['done'].wait()
        if 'error' in flight:raise flight['error']
        return flight['data']
    try:
        version=_stats_version(state)
        data=snapshot(state,period,platform,model=model,day=day,cost_mode=mode)
        with _snapshot_cache_lock:
            _snapshot_cache[key]={'version':version,'data':data,'at':time.monotonic()}
            if len(_snapshot_cache)>SNAPSHOT_CACHE_MAX:
                oldest=min(_snapshot_cache,key=lambda k:_snapshot_cache[k]['at'])
                del _snapshot_cache[oldest]
        flight['data']=data
        return data
    except BaseException as error:
        flight['error']=error
        raise
    finally:
        with _snapshot_cache_lock:
            _snapshot_inflight.pop(key,None)
            flight['done'].set()

def _snapshot_recompute(state, period, platform, model, day, key, mode=None):
    try:
        version=_stats_version(state)
        with _snapshot_cache_lock:
            entry=_snapshot_cache.get(key)
            if entry is not None and version==entry['version'] and time.monotonic()-entry['at']<SNAPSHOT_TTL:
                entry.update(checked=time.monotonic(),running=False)
                return
        data=snapshot(state,period,platform,model=model,day=day,cost_mode=mode)
    except Exception:
        with _snapshot_cache_lock:
            entry=_snapshot_cache.get(key)
            if entry is not None:entry.update(checked=time.monotonic(),running=False)
        return
    with _snapshot_cache_lock:
        _snapshot_cache[key]={'version':version,'data':data,'at':time.monotonic()}
        if len(_snapshot_cache)>SNAPSHOT_CACHE_MAX:
            oldest=min(_snapshot_cache,key=lambda k:_snapshot_cache[k]['at'])
            del _snapshot_cache[oldest]


PREWARM_PERIODS=('all','today','week','month')
BUNDLE_SHARED_KEYS=(
    'service','state_dir','platforms','cost_mode','prices_file',
    'workbench','workbench_error','audit','gate_tasks','global_ab','logs',
)


def prewarm_snapshots(state, periods=PREWARM_PERIODS, include_platforms=True,
                      max_platforms=16, cost_mode=None, stop_event=None):
    """Pre-build _LedgerIndex and warm _snapshot_cache across periods × active platforms.

    Skips when the ledger database does not exist yet so empty/uninitialized state
    directories never cache a premature empty snapshot.
    """
    state=Path(state)
    if stop_event is not None and stop_event.is_set():
        return {'warmed':0,'platforms':[],'periods':[],'mode':None}
    if not (state/'tokens.sqlite3').exists():
        return {'warmed':0,'platforms':[],'periods':[],'mode':None}
    valid_periods=[]
    for p in periods:
        if p in PREWARM_PERIODS and p not in valid_periods:
            valid_periods.append(p)
    if not valid_periods:
        valid_periods=list(PREWARM_PERIODS)
    mode=prices.load_mode(state) if cost_mode is None else prices.normalize_mode(cost_mode)
    # Build/refresh the versioned pre-aggregated index once before filling per-filter caches.
    _get_ledger_index(state,mode)
    if stop_event is not None and stop_event.is_set():
        return {'warmed':0,'platforms':[],'periods':valid_periods,'mode':mode}
    base=snapshot_cached(state,'all','all')
    warmed=1
    active_platforms=list(base.get('platforms') or [])[:max(0,int(max_platforms))] if include_platforms else []
    target_platforms=['all',*active_platforms]
    for period in valid_periods:
        for plat in target_platforms:
            if stop_event is not None and stop_event.is_set():
                return {'warmed':warmed,'platforms':active_platforms,'periods':valid_periods,'mode':base.get('cost_mode')}
            if period=='all' and plat=='all':
                continue
            snapshot_cached(state,period,plat)
            warmed+=1
    return {'warmed':warmed,'platforms':active_platforms,'periods':valid_periods,'mode':base.get('cost_mode')}


def start_background_prewarm(state, periods=PREWARM_PERIODS, include_platforms=True,
                             max_platforms=16, cost_mode=None, stop_event=None, done_event=None):
    """Launch non-blocking daemon prewarm of _LedgerIndex and _snapshot_cache."""
    done=done_event if done_event is not None else threading.Event()
    def _runner():
        try:
            prewarm_snapshots(
                state,
                periods=periods,
                include_platforms=include_platforms,
                max_platforms=max_platforms,
                cost_mode=cost_mode,
                stop_event=stop_event,
            )
        except Exception:
            pass
        finally:
            done.set()
    t=threading.Thread(target=_runner,name='cg-stats-prewarm',daemon=True)
    t.start()
    return t,done


def snapshot_bundle(state, periods=PREWARM_PERIODS, platforms=None, max_platforms=16):
    """Return a deduplicated bundle of snapshots for periods × platforms in one call.

    Shared payload fields (workbench, audit, gate_tasks, logs, etc.) are factored out
    once under ``shared``; clients merge ``{...shared, ...items['period|platform']}``
    to obtain the exact same snapshot shape as ``/v1/stats``.
    """
    state=Path(state)
    valid_periods=[]
    for p in (periods or PREWARM_PERIODS):
        if p not in PREWARM_PERIODS:
            raise ValueError('Unknown period')
        if p not in valid_periods:
            valid_periods.append(p)
    if not valid_periods:
        valid_periods=list(PREWARM_PERIODS)
    base=snapshot_cached(state,'all','all')
    if platforms is None:
        target_platforms=['all',*list(base.get('platforms') or [])[:max(0,int(max_platforms))]]
    else:
        target_platforms=[]
        for pl in platforms:
            s=str(pl or '').strip()
            if s and s not in target_platforms:
                target_platforms.append(s)
        if not target_platforms:
            target_platforms=['all']
        target_platforms=target_platforms[:max(1,int(max_platforms)+1)]
    shared={k:base.get(k) for k in BUNDLE_SHARED_KEYS}
    items={}
    for period in valid_periods:
        for plat in target_platforms:
            snap=base if (period=='all' and plat=='all') else snapshot_cached(state,period,plat)
            items[f'{period}|{plat}']={k:v for k,v in snap.items() if k not in BUNDLE_SHARED_KEYS}
    ver=stats_version_token(state,base.get('cost_mode'))
    return {
        'version':ver,
        'cost_mode':base.get('cost_mode'),
        'periods':valid_periods,
        'platforms':target_platforms,
        'shared':shared,
        'items':items,
    }


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--state-dir',default=os.environ.get('CONTEXT_GATE_STATE','~/.local/state/context-gate'))
    parser.add_argument('--period',default='all',choices=['all','today','week','month'])
    parser.add_argument('--platform',default='all')
    args=parser.parse_args()
    try:print(json.dumps(snapshot(Path(args.state_dir).expanduser(),args.period,args.platform),ensure_ascii=False))
    except (OSError,sqlite3.Error,ValueError) as error:
        print(json.dumps({'error':'读取统计失败：'+type(error).__name__},ensure_ascii=False));return 1
    return 0


if __name__=='__main__':raise SystemExit(main())
