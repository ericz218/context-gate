import base64
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import usage_import as imp


def iso_now(offset_seconds=0):
    base=time.gmtime(time.time()+offset_seconds)
    return time.strftime('%Y-%m-%dT%H:%M:%S.000Z',base)


def iso_at(epoch):
    return time.strftime('%Y-%m-%dT%H:%M:%S.000Z',time.gmtime(epoch))


def make_zcode_db(folder, completed_at=7000, provider_column=True):
    """A stand-in for the ZCode app ledger with the columns the importer reads."""
    path=Path(folder)/'db.sqlite'
    db=sqlite3.connect(str(path))
    extra=', provider_id TEXT' if provider_column else ''
    db.execute('CREATE TABLE model_usage (id TEXT PRIMARY KEY, model_id TEXT, started_at INTEGER, completed_at INTEGER, duration_ms INTEGER, status TEXT, input_tokens INTEGER, output_tokens INTEGER, cache_read_input_tokens INTEGER, cache_creation_input_tokens INTEGER'+extra+')')
    if provider_column:
        db.execute("INSERT INTO model_usage VALUES ('u1','GLM-5.3-Flash',?,?,6000,'completed',1000,20,900,0,'local-model-router')", (completed_at-6000,completed_at))
        db.execute("INSERT INTO model_usage VALUES ('u2','nvidia/nemotron-3:free',?,?,6000,'completed',500,5,400,0,'account:zai-start-plan')", (completed_at-5000,completed_at+1000))
        db.execute("INSERT INTO model_usage VALUES ('u3','GLM-5.3-Flash',3000,NULL,NULL,'running',10,1,0,0,'builtin:zai-start-plan')")
    else:
        db.execute("INSERT INTO model_usage VALUES ('u1','GLM-5.3-Flash',?,?,6000,'completed',1000,20,900,0)", (completed_at-6000,completed_at))
        db.execute("INSERT INTO model_usage VALUES ('u2','nvidia/nemotron-3:free',?,?,6000,'completed',500,5,400,0)", (completed_at-5000,completed_at+1000))
        db.execute("INSERT INTO model_usage VALUES ('u3','GLM-5.3-Flash',3000,NULL,NULL,'running',10,1,0,0)")
    db.commit();db.close()
    return path


def make_router_db(folder, rows):
    path=Path(folder)/'router.db'
    db=sqlite3.connect(str(path))
    db.execute('CREATE TABLE requests (id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, requested_model TEXT NOT NULL, resolved_model TEXT, status INTEGER NOT NULL, latency_ms INTEGER NOT NULL, prompt_tokens INTEGER, completion_tokens INTEGER, total_tokens INTEGER)')
    db.executemany('INSERT INTO requests VALUES (?,?,?,?,?,?,?,?,?)',rows)
    db.commit();db.close()
    return path


def pb_varint(value):
    out=bytearray()
    while True:
        byte=value & 0x7F; value >>= 7
        out.append(byte | (0x80 if value else 0))
        if not value: return bytes(out)


def pb_field_var(no, value): return pb_varint((no << 3) | 0) + pb_varint(value)
def pb_field_msg(no, payload): return pb_varint((no << 3) | 2) + pb_varint(len(payload)) + payload
def pb_field_str(no, text): return pb_field_msg(no, text.encode())


def ag_proto_gen(plain, output, last_step, model='gemini-4-neon-high', cache_read=None,
                 mark9=False, thinking=None, cumulative=None):
    usage=pb_field_var(1,1322)+pb_field_var(2,plain)+pb_field_var(3,output)
    if cache_read is not None:
        usage+=pb_field_var(5,cache_read)
    if mark9:
        usage+=pb_field_var(9,1)
    if thinking is not None:
        usage+=pb_field_var(10,thinking)
    inner=pb_field_msg(4,usage)
    if cumulative is not None:
        inner+=pb_field_msg(9,pb_field_msg(10,pb_field_var(1,cumulative)))
    if model is not None:
        inner+=pb_field_str(19,model)
    inner+=pb_field_msg(20,pb_field_str(1,'last_step_index')+pb_field_str(2,str(last_step)))
    return pb_field_msg(1,inner)


def ag_step_metadata(at, size=None):
    metadata=pb_field_msg(1,pb_field_var(1,at)+pb_field_var(2,1))
    if size is not None:
        metadata+=pb_field_msg(9,pb_field_var(2,size))
    return metadata


def write_antigravity_db(path, gens=(), steps=(), payloads=()):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(str(path))
    db.execute('CREATE TABLE gen_metadata (idx INTEGER, data BLOB, size INTEGER)')
    db.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, has_subtrajectory numeric, metadata BLOB, error_details BLOB, permissions BLOB, task_details BLOB, render_info BLOB, step_payload BLOB, step_format INTEGER)')
    for idx,data in enumerate(gens):
        db.execute('INSERT INTO gen_metadata VALUES (?,?,?)',(idx,data,len(data)))
    for idx,metadata in steps:
        db.execute('INSERT INTO steps (idx,metadata) VALUES (?,?)',(idx,metadata))
    for idx,payload in payloads:
        if isinstance(payload,str): payload=payload.encode()
        db.execute('INSERT INTO steps (idx,step_type,status,step_payload,step_format) VALUES (?,132,1,?,0)',(idx,payload))
    db.commit();db.close()
    return path


def planner_json(step_index, created_at, plain=100, output=10, read=0, creation=0,
                 status='DONE', model=None, extra=None):
    row={'step_index':step_index,'type':'PLANNER_RESPONSE','created_at':created_at,
         'input_tokens':plain,'output_tokens':output,'cache_read_tokens':read,
         'cache_creation_tokens':creation}
    if status is not None: row['status']=status
    if model is not None: row['model']=model
    if extra: row.update(extra)
    return json.dumps(row)


class UsageImportTests(unittest.TestCase):
    def setUp(self):
        self.original_globals={name:getattr(imp,name) for name in
                               ('STATE','CLAUDE_PROJECTS','CODEX_SESSIONS','ZCODE_DB','ROUTER_DB','ANTIGRAVITY_ROOTS','ANTIGRAVITY_ISOLATED_BASE','DEEPAI_PI_ROOT','DEEPAI_PROVIDER_LOGS','DEVIN_DB','DEVIN_CACHE_DIR','MUSE_USAGE')}
        self.router_tmp=tempfile.TemporaryDirectory()
        imp.ROUTER_DB=Path(self.router_tmp.name)/'missing-router.db'
        # Keep tests hermetic: never scan the developer's real Antigravity DBs.
        imp.ANTIGRAVITY_ROOTS=(Path(self.router_tmp.name)/'missing-antigravity',)
        imp.DEEPAI_PI_ROOT=Path(self.router_tmp.name)/'missing-deepai-pi'
        imp.DEEPAI_PROVIDER_LOGS=Path(self.router_tmp.name)/'missing-deepai-logs'
        imp.DEVIN_DB=Path(self.router_tmp.name)/'missing-devin-sessions.db'
        imp.DEVIN_CACHE_DIR=Path(self.router_tmp.name)/'missing-devin-cache'
        imp.MUSE_USAGE=Path(self.router_tmp.name)/'missing-muse-usage.jsonl'

    def test_muse_export_imports_once_and_skips_unknowns(self):
        with tempfile.TemporaryDirectory() as d:
            imp.STATE=Path(d)/'state'
            imp.MUSE_USAGE=Path(d)/'muse.jsonl'
            imp.CLAUDE_PROJECTS=Path(d)/'none';imp.CODEX_SESSIONS=Path(d)/'none';imp.ZCODE_DB=Path(d)/'none.db'
            rows=[{'id':'m1','at':'2026-11-25T16:00:00-05:00','model':None,'input_tokens':100,'output_tokens':7},
                  {'id':'m1','at':'2026-11-25T16:00:00-05:00','model':None,'input_tokens':100,'output_tokens':7},
                  {'id':'m2','at':None,'input_tokens':1,'output_tokens':1}]
            imp.MUSE_USAGE.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            imp._run()
            with imp.MUSE_USAGE.open('a') as f: f.write(json.dumps({'id':'m3','at':'2026-11-25T22:00:00Z','model':'x','input_tokens':5,'output_tokens':None})+'\n')
            imp._run();imp._run()
            db=sqlite3.connect(str(imp.STATE/'tokens.sqlite3'))
            got=db.execute("SELECT model,actual_input,actual_output,cached FROM turns WHERE platform='muse' ORDER BY at").fetchall()
            self.assertEqual(got,[('muse',100,7,None),('x',5,None,None)])

    def tearDown(self):
        for name,value in self.original_globals.items():
            setattr(imp,name,value)
        self.router_tmp.cleanup()

    def test_claude_parser_keeps_duration(self):
        entry={'type':'assistant','timestamp':iso_now(),'durationMs':1234,'requestId':'req_1','message':{'id':'msg_1','model':'claude-opus-5-5','usage':{'input_tokens':10,'cache_creation_input_tokens':30,'cache_read_input_tokens':60,'output_tokens':4}}}
        entries=list(imp.claude_entries(json.dumps(entry)+'\n'))
        self.assertEqual(len(entries),1)
        at,model,input_total,output,cached,creation,duration,key=entries[0]
        self.assertEqual(model,'claude-opus-5-5')
        self.assertEqual((input_total,output,cached,creation),(100,4,60,30))
        self.assertEqual(duration,1234)
        no_duration=list(imp.claude_entries(json.dumps({k:v for k,v in entry.items() if k!='durationMs'})+'\n'))
        self.assertIsNone(no_duration[0][6])

    def test_codex_parser_model_and_usage(self):
        text='\n'.join([
            json.dumps({'type':'session_meta','payload':{'id':'s1'}}),
            json.dumps({'type':'turn_context','payload':{'model':'gpt-6-luna'}}),
            json.dumps({'timestamp':iso_now(),'type':'token_usage_record','payload':{'response_id':'resp_1','usage':{'input_tokens':27833,'cached_input_tokens':100,'cache_write_input_tokens':0,'output_tokens':249}}}),
            json.dumps({'timestamp':iso_now(5),'type':'token_usage_record','payload':{'response_id':'resp_bad','usage':{'output_tokens':1}}}),
        ])+'\n'
        entries,model=imp.codex_entries(text)
        self.assertEqual(model,'gpt-6-luna')
        self.assertEqual(len(entries),1)
        at,entry_model,input_total,output,cached,creation,duration,key=entries[0]
        self.assertEqual((entry_model,input_total,output,cached),('gpt-6-luna',27833,249,100))
        self.assertEqual(key,'resp_1')
        # a chunk starting mid-turn seeds the model from import state
        tail=json.dumps({'timestamp':iso_now(9),'type':'token_usage_record','payload':{'response_id':'resp_2','usage':{'input_tokens':7,'output_tokens':2}}})+'\n'
        entries,model=imp.codex_entries(tail,'gpt-6-luna')
        self.assertEqual(entries[0][1],'gpt-6-luna')
        self.assertEqual(entries[0][2],7)

    def test_zcode_db_rows_completed_only_with_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            imp.ZCODE_DB=make_zcode_db(tmp)
            rows=list(imp.zcode_db_rows(0))
            self.assertEqual(len(rows),2)
            at,model,input_total,output,cached,creation,duration,row_id,marker,provider_id=rows[0]
            self.assertEqual(model,'GLM-5.3-Flash')
            self.assertEqual((input_total,output,cached,creation,duration),(1000,20,900,0,6000.0))
            self.assertEqual(row_id,'u1')
            self.assertEqual(marker,7000)
            self.assertEqual(provider_id,'local-model-router')
            # past the lookback window nothing is re-yielded; the running row never appears
            self.assertEqual(list(imp.zcode_db_rows(8000+imp.ZCODE_DB_LOOKBACK_MS+1)),[])

    def test_zcode_provider_backfill_changes_metadata_only_and_repeats_safely(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            imp.STATE=state; imp.ZCODE_DB=make_zcode_db(root,7000)
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ROUTER_DB=root/'missing-router.db'
            row_id='imp-zcode-'+hashlib.sha1(b'zdb|u1').hexdigest()[:24]
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                db.execute('CREATE TABLE turns (id TEXT PRIMARY KEY, at REAL, platform TEXT, sent INTEGER, before_est INTEGER, after_est INTEGER, jev_est INTEGER, actual_input INTEGER, actual_output INTEGER, cached INTEGER, exit_code INTEGER, model TEXT, duration_ms REAL)')
                db.execute("INSERT INTO turns (id,at,platform,sent,before_est,after_est,jev_est,actual_input,actual_output,cached,exit_code,model,duration_ms) VALUES (?,7,'zcode',1,900,800,0,1000,20,900,0,'GLM-5.3-Flash',55)", (row_id,))
                original=db.execute('SELECT at,platform,sent,before_est,after_est,actual_input,actual_output,cached,exit_code,model,duration_ms FROM turns WHERE id=?',(row_id,)).fetchone()
            offsets={imp.ZCODE_DB_KEY:8000+imp.ZCODE_DB_LOOKBACK_MS+1}
            (state/'usage-import-state.json').write_text(json.dumps(offsets))
            self.assertEqual(imp.run(),(0,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                updated=db.execute('SELECT at,platform,sent,before_est,after_est,actual_input,actual_output,cached,exit_code,model,duration_ms,provider_id FROM turns WHERE id=?',(row_id,)).fetchone()
                count=db.execute('SELECT COUNT(*) FROM turns').fetchone()[0]
            self.assertEqual(updated[:-1],original)
            self.assertEqual(updated[-1],'local-model-router')
            self.assertEqual(count,1)
            saved=json.loads((state/'usage-import-state.json').read_text())
            self.assertIs(saved[imp.ZCODE_PROVIDER_BACKFILL_KEY],True)
            self.assertEqual(imp.run(),(0,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM turns').fetchone()[0],1)
                self.assertEqual(db.execute('SELECT provider_id FROM turns WHERE id=?',(row_id,)).fetchone()[0],'local-model-router')

    def test_zcode_provider_backfill_waits_for_schema_and_lookback_replace_keeps_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'legacy-state'; state.mkdir()
            imp.STATE=state; imp.ZCODE_DB=make_zcode_db(root,7000,provider_column=False)
            self.assertTrue(all(row[-1] is None for row in imp.zcode_db_rows(0)))
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'; imp.ROUTER_DB=root/'missing-router.db'
            (state/'usage-import-state.json').write_text(json.dumps({imp.ZCODE_DB_KEY:8000+imp.ZCODE_DB_LOOKBACK_MS+1}))
            imp.run()
            self.assertNotIn(imp.ZCODE_PROVIDER_BACKFILL_KEY,json.loads((state/'usage-import-state.json').read_text()))

            # A schema with provider_id keeps it through the regular completed-row lookback REPLACE.
            state2=root/'current-state'; state2.mkdir()
            source2=root/'current-source'; source2.mkdir()
            imp.STATE=state2; imp.ZCODE_DB=make_zcode_db(source2, int(time.time()*1000))
            first=imp.run()
            self.assertGreater(first[0],0)
            row_id='imp-zcode-'+hashlib.sha1(b'zdb|u1').hexdigest()[:24]
            with sqlite3.connect(state2/'tokens.sqlite3') as db:
                before=db.execute('SELECT actual_input,actual_output,provider_id FROM turns WHERE id=?',(row_id,)).fetchone()
            self.assertEqual(before,(1000,20,'local-model-router'))
            with sqlite3.connect(imp.ZCODE_DB) as db:
                db.execute("UPDATE model_usage SET provider_id='account:zai-start-plan' WHERE id='u1'")
            imp.run()
            with sqlite3.connect(state2/'tokens.sqlite3') as db:
                after=db.execute('SELECT actual_input,actual_output,provider_id FROM turns WHERE id=?',(row_id,)).fetchone()
                count=db.execute("SELECT COUNT(*) FROM turns WHERE id=?",(row_id,)).fetchone()[0]
            self.assertEqual(after,(1000,20,'account:zai-start-plan'))
            self.assertEqual(count,1)
            old_source=root/'provider-column-missing';old_source.mkdir()
            imp.ZCODE_DB=make_zcode_db(old_source,int(time.time()*1000),provider_column=False)
            imp.run()
            with sqlite3.connect(state2/'tokens.sqlite3') as db:
                self.assertEqual(db.execute('SELECT actual_input,actual_output,provider_id FROM turns WHERE id=?',(row_id,)).fetchone(),
                                 (1000,20,'account:zai-start-plan'))

    def test_full_run_imports_all_sources_and_dedupes(self):
        with tempfile.TemporaryDirectory() as tmp:
            imp.STATE=Path(tmp)
            projects=Path(tmp)/'projects'; (projects/'projA').mkdir(parents=True)
            claude_text=json.dumps({'type':'assistant','timestamp':iso_now(),'durationMs':900,'requestId':'req_1','message':{'id':'msg_1','model':'claude-opus-5-5','usage':{'input_tokens':10,'cache_creation_input_tokens':30,'cache_read_input_tokens':60,'output_tokens':4}}})+'\n'
            (projects/'projA'/'s.jsonl').write_text(claude_text)
            sessions=Path(tmp)/'sessions'; (sessions/'2026'/'10'/'02').mkdir(parents=True)
            codex_text='\n'.join([
                json.dumps({'type':'turn_context','payload':{'model':'gpt-6-luna'}}),
                json.dumps({'timestamp':iso_now(),'type':'token_usage_record','payload':{'response_id':'resp_1','usage':{'input_tokens':132,'cached_input_tokens':100,'cache_write_input_tokens':0,'output_tokens':5}}}),
            ])+'\n'
            (sessions/'2026'/'10'/'02'/'rollout-x.jsonl').write_text(codex_text)
            original=(imp.CLAUDE_PROJECTS,imp.CODEX_SESSIONS,imp.ZCODE_DB)
            imp.CLAUDE_PROJECTS=projects; imp.CODEX_SESSIONS=sessions; imp.ZCODE_DB=make_zcode_db(tmp)
            # a row left by the retired model-io source: same request as zdb u1,
            # different row id — the zdb source must not double-count it
            with sqlite3.connect(str(Path(tmp)/'tokens.sqlite3')) as db:
                db.execute('CREATE TABLE IF NOT EXISTS turns (id TEXT PRIMARY KEY, at REAL, platform TEXT, sent INTEGER, before_est INTEGER, after_est INTEGER, jev_est INTEGER, actual_input INTEGER, actual_output INTEGER, cached INTEGER, exit_code INTEGER, ready INTEGER, model TEXT)')
                db.execute("INSERT INTO turns (id,at,platform,sent,before_est,after_est,jev_est,actual_input,actual_output,cached,exit_code,ready,model) VALUES ('mio-1',7.0,'zcode',1,1000,1000,0,1000,20,900,0,1,'GLM-5.3-Flash')")
            try:
                imported,skipped=imp.run()
                self.assertEqual(imported,3)  # claude + codex + zdb u2
                self.assertEqual(skipped,1)   # zdb u1 deduped against mio-1
                imported,skipped=imp.run()
                # file offsets skip re-reads; the zcode lookback re-records by the
                # same id (idempotent REPLACE), so the ledger count stays at 4.
                self.assertEqual(imported,1); self.assertEqual(skipped,1)
                with sqlite3.connect(str(Path(tmp)/'tokens.sqlite3')) as db:
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM turns').fetchone()[0],4)
                    # imported rows carry no pack estimates at all
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM turns WHERE id LIKE 'imp-%' AND (before_est IS NOT NULL OR after_est IS NOT NULL)").fetchone()[0],0)
                    rows=dict(db.execute('SELECT id,model FROM turns'))
                    provider_ids=dict(db.execute('SELECT id,provider_id FROM turns'))
                self.assertEqual(rows['imp-zcode-'+hashlib.sha1(b'zdb|u2').hexdigest()[:24]],'nvidia/nemotron-3:free')
                self.assertEqual(rows['imp-codex-'+hashlib.sha1(b'resp_1').hexdigest()[:24]],'gpt-6-luna')
                self.assertEqual(provider_ids['imp-zcode-'+hashlib.sha1(b'zdb|u2').hexdigest()[:24]],'account:zai-start-plan')
                with sqlite3.connect(str(Path(tmp)/'tokens.sqlite3')) as db:
                    duration=dict(db.execute('SELECT id,duration_ms FROM turns'))
                self.assertEqual(duration['imp-claude-'+hashlib.sha1(b'msg_1|req_1').hexdigest()[:24]],900.0)
                # a watch row identical to the imported claude entry nearby blocks a
                # re-parse from a duplicate file (different row id, same fingerprint).
                from token_stats import save
                save('w1','claude',{'baseline_tokens_estimated':100,'final_tokens_estimated':100},True,{'input_tokens':100,'output_tokens':4,'cached_input_tokens':60},tmp,exit_code=0,model='claude-opus-5-5')
                (projects/'projA'/'s2.jsonl').write_text(claude_text)
                imported,skipped=imp.run()
                self.assertEqual(skipped,2); self.assertEqual(imported,1)
                with sqlite3.connect(str(Path(tmp)/'tokens.sqlite3')) as db:
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM turns').fetchone()[0],5)
            finally:
                imp.CLAUDE_PROJECTS,imp.CODEX_SESSIONS,imp.ZCODE_DB=original


    def test_subagent_transcripts_are_imported(self):
        # Claude Code writes subagent transcripts one level deeper
        # (projects/<proj>/<session>/subagents/agent-*.jsonl); the watcher
        # never sees that traffic, so the importer is the only source.
        with tempfile.TemporaryDirectory() as tmp:
            imp.STATE=Path(tmp)
            projects=Path(tmp)/'projects'; session=projects/'projA'/'sess-1'
            (session/'subagents').mkdir(parents=True)
            sub_text=json.dumps({'type':'assistant','timestamp':iso_now(),'requestId':'req_sub','message':{'id':'msg_sub','model':'claude-sonnet-5-5','usage':{'input_tokens':200,'cache_read_input_tokens':5000,'output_tokens':30}}})+'\n'
            (session/'subagents'/'agent-1.jsonl').write_text(sub_text)
            (session/'subagents'/'agent-1.meta.json').write_text('{"title":"x"}')
            original=(imp.CLAUDE_PROJECTS,imp.ZCODE_DB,imp.CODEX_SESSIONS)
            imp.CLAUDE_PROJECTS=projects
            imp.ZCODE_DB=Path(tmp)/'missing.sqlite'
            imp.CODEX_SESSIONS=Path(tmp)/'missing-sessions'
            try:
                imported,skipped=imp.run()
                self.assertEqual((imported,skipped),(1,0))
                with sqlite3.connect(str(Path(tmp)/'tokens.sqlite3')) as db:
                    rows=db.execute('SELECT id,model FROM turns').fetchall()
                self.assertEqual(rows,[('imp-claude-'+hashlib.sha1(b'msg_sub|req_sub').hexdigest()[:24],'claude-sonnet-5-5')])
            finally:
                imp.CLAUDE_PROJECTS,imp.ZCODE_DB,imp.CODEX_SESSIONS=original

    def test_router_history_is_idempotent_and_visible_in_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp)
            now=int(time.time()*1000)
            imp.STATE=state
            imp.CLAUDE_PROJECTS=state/'missing-claude'
            imp.CODEX_SESSIONS=state/'missing-codex'
            imp.ZCODE_DB=state/'missing-zcode.db'
            imp.ROUTER_DB=make_router_db(tmp,[
                (11,now,'requested-a','Resolved-Model',200,1250,100,20,120),
                (12,now+1000,'failed-model',None,503,0,None,None,None),
                (13,now+2000,'failed-model','Resolved-Failure',429,12,3,0,3),
            ])
            first=imp.run()
            self.assertEqual(first,(3,0))
            second=imp.run()
            self.assertEqual(second,(3,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute('SELECT id,at,platform,sent,before_est,after_est,actual_input,actual_output,cached,exit_code,ready,model,cache_creation,duration_ms FROM turns ORDER BY at').fetchall()
            self.assertEqual(len(rows),3)
            self.assertEqual(rows[0][0],f'imp-router-11-{now}')
            self.assertEqual(rows[0][2:13],('router',1,None,None,100,20,0,0,1,'Resolved-Model',None))
            self.assertEqual(rows[0][13],1250)
            self.assertIsNone(rows[1][6]); self.assertIsNone(rows[1][7]); self.assertEqual(rows[1][9],1)
            self.assertEqual((rows[2][6],rows[2][7],rows[2][9]),(3,0,1))
            import console_data
            with patch('console_data.project_rows',return_value={'rows':[],'error':None}):
                data=console_data.snapshot(state,period='all',health=False,now=time.time())
            self.assertIn('router',data['platforms'])
            group=next(g for g in data['by_platform'] if g['platform']=='router')
            self.assertEqual(group['requests'],3)
            self.assertEqual(data['summary']['actual_tokens'],123)
            self.assertEqual(data['summary']['measured_requests'],2)
            self.assertEqual(data['summary']['failed_requests'],2)
            self.assertTrue(data['series'])
            self.assertEqual(sum(day['tokens'] for day in data['series']),123)
            today=console_data.snapshot(state,period='today',health=False,now=time.time())
            day=console_data.snapshot(state,period='all',day=time.strftime('%Y-%m-%d',time.localtime()),health=False,now=time.time())
            self.assertEqual(today['summary']['requests'],3)
            self.assertEqual(day['day_total'],3)
            reuse_dir=state/'router-reuse'; reuse_dir.mkdir()
            imp.ROUTER_DB=make_router_db(reuse_dir,[
                (11,now+3000,'requested-a','Resolved-Model',200,8,1,0,1),
            ])
            imp.run()
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                reused=db.execute("SELECT id FROM turns WHERE platform='router' AND id LIKE 'imp-router-11-%' ORDER BY at").fetchall()
            self.assertEqual(reused,[(f'imp-router-11-{now}',),(f'imp-router-11-{now+3000}',)])

    def test_router_dedupe_is_one_to_one_and_removes_late_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp); now=int(time.time()*1000)
            imp.STATE=state
            imp.CLAUDE_PROJECTS=state/'missing-claude'
            imp.CODEX_SESSIONS=state/'missing-codex'
            imp.ZCODE_DB=state/'missing-zcode.db'
            imp.ROUTER_DB=make_router_db(tmp,[
                (21,now,'glm-5.3-flash',None,200,10,10,2,12),
                (22,now+1000,'GLM-5.3-FLASH',None,200,11,10,2,12),
                (23,now+2000,'DeepSeek-R1',None,200,12,7,2,9),
            ])
            imported,_=imp.run()
            self.assertEqual(imported,3)
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM turns WHERE platform='router'").fetchone()[0],3)
            # The newly visible ZCode row matches request 21. It consumes only
            # that router request; the identical small request 22 remains.
            imp.ZCODE_DB=make_zcode_db(tmp,now)
            with sqlite3.connect(imp.ZCODE_DB) as db:
                db.execute("UPDATE model_usage SET input_tokens=10,output_tokens=2,cache_read_input_tokens=0 WHERE id='u1'")
                db.execute("UPDATE model_usage SET status='running',completed_at=NULL,duration_ms=NULL WHERE id='u2'")
            imp.run()
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                routers=db.execute("SELECT id FROM turns WHERE platform='router' ORDER BY at").fetchall()
                zcode=db.execute("SELECT COUNT(*) FROM turns WHERE platform='zcode' AND model='GLM-5.3-Flash'").fetchone()[0]
                providers=dict(db.execute("SELECT model,provider_id FROM turns WHERE platform='zcode'"))
            self.assertEqual(routers,[(f'imp-router-22-{now+1000}',),(f'imp-router-23-{now+2000}',)])
            self.assertEqual(zcode,1)
            self.assertEqual(providers['GLM-5.3-Flash'],'local-model-router')
            # A later direct paid request has the same model, case and tokens
            # within the dedupe window, but is a distinct source request.
            with sqlite3.connect(imp.ZCODE_DB) as db:
                db.execute("UPDATE model_usage SET model_id='GLM-5.3-Flash',started_at=?,completed_at=?,duration_ms=6000,status='completed',input_tokens=10,output_tokens=2,cache_read_input_tokens=0,provider_id='account:zai-start-plan' WHERE id='u2'",
                           (now-4000,now+1000))
            imp.run()
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                direct=db.execute("SELECT id,provider_id FROM turns WHERE platform='zcode' AND id LIKE 'imp-zcode-%' ORDER BY id").fetchall()
                routers=db.execute("SELECT id FROM turns WHERE platform='router' ORDER BY at").fetchall()
            self.assertEqual(len(direct),2)
            self.assertIn(('imp-zcode-'+hashlib.sha1(b'zdb|u2').hexdigest()[:24],'account:zai-start-plan'),direct)
            self.assertEqual(routers,[(f'imp-router-22-{now+1000}',),(f'imp-router-23-{now+2000}',)])
            # A later full rescan may see a source row for request 23 too; the
            # router-derived row is removed and the non-router detail wins.
            with sqlite3.connect(imp.ZCODE_DB) as db:
                db.execute("UPDATE model_usage SET model_id='deepseek-r1',started_at=?,completed_at=?,duration_ms=6000,status='completed',input_tokens=7,output_tokens=2,cache_read_input_tokens=0,cache_creation_input_tokens=0,provider_id='local-model-router' WHERE id='u3'",
                           (now-4000,now+2000))
            imp.run()
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                routers=db.execute("SELECT id FROM turns WHERE platform='router' ORDER BY at").fetchall()
                zcode=db.execute("SELECT COUNT(*) FROM turns WHERE platform='zcode'").fetchone()[0]
            self.assertEqual(routers,[(f'imp-router-22-{now+1000}',)])
            self.assertEqual(zcode,3)

    def test_router_claude_connection_and_absent_usage_dedupe(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp); now=int(time.time()*1000)
            imp.STATE=state
            imp.ROUTER_DB=make_router_db(tmp,[
                (1,now,'backboard/claude-opus-5-5',None,200,10,10,2,12),
                (2,now+1000,'kiro/claude-opus-5.5',None,200,10,None,None,None),
                (3,now+2000,'kiro/claude-opus-5.5',None,200,10,None,None,None),
                (4,now+3000,'kiro/claude-opus-5.5',None,500,10,None,None,None),
                (5,now+4000,'kiro/claude-opus-5.5',None,200,10,None,None,None),
            ])
            db=imp.open_ledger()
            for row_id,at,model,provider,inputs,outputs in [
                ('client-1',now/1000+.02,'backboard/claude-opus-5-5','lmr-claude',10,2),
                ('client-2',now/1000+1.02,'kiro/claude-opus-5.5','lmr-claude',0,0),
                ('client-3',now/1000+2.02,'kiro/claude-opus-5.5','lmr-claude',0,0),
                ('direct',now/1000+4.02,'kiro/claude-opus-5.5','paid-direct',0,0),
            ]:
                db.execute('INSERT INTO turns (id,at,platform,model,provider_id,sent,exit_code,actual_input,actual_output) VALUES (?,?,?,?,?,1,0,?,?)',
                           (row_id,at,'zcode',model,provider,inputs,outputs))
            self.assertEqual(imp.import_router_rows(db),(2,3))
            self.assertEqual(db.execute("SELECT id FROM turns WHERE platform='router' ORDER BY id").fetchall(),
                             [(f'imp-router-4-{now+3000}',),(f'imp-router-5-{now+4000}',)])
            self.assertEqual(db.execute("SELECT actual_input,actual_output FROM turns WHERE id='client-2'").fetchone(),(None,None))
            self.assertEqual(imp.import_router_rows(db),(2,3))
            # A source arriving late removes the old router copy, too.
            db.execute("UPDATE turns SET provider_id='lmr-claude' WHERE id='direct'")
            self.assertEqual(imp.import_router_rows(db),(1,4))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM turns WHERE platform='router'").fetchone()[0],1)
            db.close()

    def test_router_cache_reconciliation_enriches_the_client_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            imp.STATE=Path(tmp);now=int(time.time()*1000)
            imp.ROUTER_DB=make_router_db(tmp,[(1,now,'backboard/claude-opus-5-5',None,200,10,586656,281,586937)])
            with sqlite3.connect(imp.ROUTER_DB) as raw:
                for name,typ in [('cached_tokens','INTEGER'),('cache_creation_tokens','INTEGER'),('kiro_credits','REAL'),('context_usage_percent','REAL')]:
                    raw.execute('ALTER TABLE requests ADD COLUMN '+name+' '+typ)
                raw.execute('UPDATE requests SET cached_tokens=100,cache_creation_tokens=586552')
            db=imp.open_ledger()
            db.execute("INSERT INTO turns (id,at,platform,model,provider_id,sent,actual_input,actual_output,cached) VALUES ('client',?,'zcode','backboard/claude-opus-5-5','lmr-claude',1,4,281,0)",(now/1000+.02,))
            for _ in range(2):
                self.assertEqual(imp.import_router_rows(db),(0,1))
                self.assertEqual(db.execute('SELECT actual_input,actual_output,cached,cache_creation FROM turns').fetchone(),(586656,281,100,586552))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM turns').fetchone()[0],1)
            db.close()

    def test_identical_same_provider_zcode_requests_keep_distinct_stable_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp); now=int(time.time()*1000)
            imp.STATE=state
            imp.CLAUDE_PROJECTS=state/'missing-claude'; imp.CODEX_SESSIONS=state/'missing-codex'
            imp.ROUTER_DB=state/'missing-router.db'
            imp.ZCODE_DB=make_zcode_db(tmp,now)
            with sqlite3.connect(imp.ZCODE_DB) as db:
                db.execute("UPDATE model_usage SET input_tokens=1000,output_tokens=20,cache_read_input_tokens=0 WHERE id='u1'")
                db.execute("UPDATE model_usage SET status='running',completed_at=NULL,duration_ms=NULL WHERE id='u2'")
            imp.run()
            with sqlite3.connect(imp.ZCODE_DB) as db:
                db.execute("UPDATE model_usage SET model_id='GLM-5.3-Flash',started_at=?,completed_at=?,duration_ms=6000,status='completed',input_tokens=1000,output_tokens=20,cache_read_input_tokens=0,provider_id='local-model-router' WHERE id='u2'",
                           (now-4000,now+1000))
            imp.run()
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute("SELECT id,provider_id,actual_input,actual_output FROM turns WHERE platform='zcode' ORDER BY id").fetchall()
            self.assertEqual(rows,[
                ('imp-zcode-'+hashlib.sha1(b'zdb|u1').hexdigest()[:24],'local-model-router',1000,20),
                ('imp-zcode-'+hashlib.sha1(b'zdb|u2').hexdigest()[:24],'local-model-router',1000,20),
            ])
            imp.run()
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM turns WHERE platform='zcode'").fetchone()[0],2)

    def test_antigravity_parser_reads_real_tokens_and_model(self):
        # Minimal stand-in for a conversation DB: transcript JSON embedded in
        # step_payload carries the real per-call tokens; gen_metadata carries
        # the model per generation via last_step_index.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); conversations=root/'conversations'; conversations.mkdir(parents=True)
            transcript='\n'.join([
                '1: '+json.dumps({'step_index':0,'source':'USER_EXPLICIT','type':'USER_INPUT','status':'DONE','created_at':iso_now(),'content':'hi'}),
                '2: '+json.dumps({'step_index':1,'source':'MODEL','type':'PLANNER_RESPONSE','status':'DONE','created_at':iso_now(),'input_tokens':100,'cache_read_tokens':40,'cache_creation_tokens':5,'output_tokens':9,'content':'ok'}),
                '3: '+json.dumps({'step_index':2,'source':'MODEL','type':'PLANNER_RESPONSE','status':'ERROR','created_at':iso_now(),'input_tokens':999,'output_tokens':1,'content':'x'}),
            ])
            path = conversations/'conv-1.db'
            gen=sqlite3.connect(path)
            try:
                gen.execute('PRAGMA journal_mode=WAL')
                gen.execute('PRAGMA wal_autocheckpoint=0')
                gen.execute('CREATE TABLE gen_metadata (idx INTEGER, data BLOB, size INTEGER)')
                gen.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, has_subtrajectory numeric, metadata BLOB, error_details BLOB, permissions BLOB, task_details BLOB, render_info BLOB, step_payload BLOB, step_format INTEGER)')
                meta='last_step_index\x12\x011' + 'model_enum\x12\x16MODEL_PLACEHOLDER_M26' + 'Claude Opus 4.6 (Thinking)'
                gen.execute('INSERT INTO gen_metadata VALUES (0,?,?)',(meta.encode(),len(meta)))
                gen.execute('INSERT INTO steps (idx,step_type,status,step_payload,step_format) VALUES (7,132,1,?,0)',(transcript.encode(),))
                gen.commit()
                entries=list(imp.antigravity_entries(path))
            finally:
                gen.close()
            self.assertEqual(len(entries),1)
            at,model,input_total,output,cached,creation,duration,key=entries[0]
            self.assertEqual(model,'claude-opus-4-6-thinking')
            self.assertEqual((input_total,output,cached,creation),(145,9,40,5))
            self.assertIsNone(duration)
            self.assertTrue(key.startswith('conv-1|1|'))
            # Antigravity stamps drop the fractional part ('...Z'); parse_iso must cope.
            self.assertIsNotNone(imp.parse_iso('2026-10-30T02:07:12Z'))

    def test_antigravity_proto_parser_reads_gen_metadata(self):
        # Newer Antigravity builds store per-generation usage in protobuf
        # gen_metadata (field 1.4) instead of transcript JSON. Build the same
        # layout the importer verified against a real conversation DB:
        # usage(1=enum,2=plain input,3=output,10=thinking), 1.9.10.1 =
        # cumulative context incl. cache read, 1.19 = model id, 1.20 =
        # key/value pairs; steps.metadata 1.1 = start epoch, 9.2 = plain input.
        def varint(value):
            out=bytearray()
            while True:
                byte=value & 0x7F; value >>= 7
                out.append(byte | (0x80 if value else 0))
                if not value: return bytes(out)
        def field_var(no, value): return varint((no << 3) | 0) + varint(value)
        def field_msg(no, payload): return varint((no << 3) | 2) + varint(len(payload)) + payload
        def field_str(no, text): return field_msg(no, text.encode())
        at=int(time.time())-60
        usage=field_var(1,1322)+field_var(2,5000)+field_var(3,100)+field_var(10,20)
        gen=(field_msg(1, field_msg(4, usage) + field_msg(9, field_msg(10, field_var(1,9000)))
                        + field_str(19,'gemini-3.8-flash-tiered')
                        + field_msg(20, field_str(1,'last_step_index')+field_str(2,'0'))
                        + field_msg(20, field_str(1,'model_enum')+field_str(2,'MODEL_PLACEHOLDER_M322'))))
        usage2=field_var(1,1322)+field_var(2,6000)+field_var(3,50)+field_var(10,10)
        gen2=(field_msg(1, field_msg(4, usage2) + field_msg(9, field_msg(10, field_var(1,12000)))
                         + field_str(19,'gemini-3.8-flash-tiered')
                         + field_msg(20, field_str(1,'last_step_index')+field_str(2,'2'))))
        step_meta=field_msg(1, field_var(1,at)+field_var(2,1)) + field_msg(9, field_var(2,5000))
        step_meta2=field_msg(1, field_var(1,at+30)+field_var(2,1)) + field_msg(9, field_var(2,6000))
        with tempfile.TemporaryDirectory() as tmp:
            conversations=Path(tmp)/'conversations'; conversations.mkdir(parents=True)
            db=sqlite3.connect(str(conversations/'conv-p.db'))
            db.execute('CREATE TABLE gen_metadata (idx INTEGER, data BLOB, size INTEGER)')
            db.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, has_subtrajectory numeric, metadata BLOB, error_details BLOB, permissions BLOB, task_details BLOB, render_info BLOB, step_payload BLOB, step_format INTEGER)')
            db.execute('INSERT INTO gen_metadata VALUES (0,?,?)',(gen,len(gen)))
            db.execute('INSERT INTO gen_metadata VALUES (1,?,?)',(gen2,len(gen2)))
            db.execute('INSERT INTO steps (idx,metadata) VALUES (1,?)',(step_meta,))
            db.execute('INSERT INTO steps (idx,metadata) VALUES (3,?)',(step_meta2,))
            db.commit(); db.close()
            entries=list(imp.antigravity_entries(conversations/'conv-p.db'))
            self.assertEqual(len(entries),2)
            first, second=entries
            # Cache read is estimated as context size (9000) - plain input
            # (5000); total input is the full context. Output adds thinking.
            self.assertEqual(first[0],float(at))
            self.assertEqual(first[1],'gemini-3.8-flash')
            self.assertEqual(first[2:6],(9000,120,4000,0))
            self.assertTrue(first[7].startswith('conv-p|p0|'))
            # Second: context 12000, plain 6000 -> read 6000, output 50+10.
            self.assertEqual(second[0],float(at+30))
            self.assertEqual(second[2:6],(12000,60,6000,0))
            self.assertTrue(second[7].startswith('conv-p|p2|'))

    def test_full_run_imports_antigravity_idempotently(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conversations=root/'ag'/'conversations'; conversations.mkdir(parents=True)
            entry=json.dumps({'step_index':1,'source':'MODEL','type':'PLANNER_RESPONSE','status':'DONE','created_at':iso_now(),'input_tokens':50,'cache_read_tokens':10,'output_tokens':3,'content':'ok'})
            db=sqlite3.connect(str(conversations/'conv-9.db'))
            db.execute('CREATE TABLE gen_metadata (idx INTEGER, data BLOB, size INTEGER)')
            db.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, has_subtrajectory numeric, metadata BLOB, error_details BLOB, permissions BLOB, task_details BLOB, render_info BLOB, step_payload BLOB, step_format INTEGER)')
            meta='last_step_index\x12\x011' + 'gemini-3.8-flash-n'
            db.execute('INSERT INTO gen_metadata VALUES (0,?,?)',(meta.encode(),len(meta)))
            db.execute('INSERT INTO steps (idx,step_type,status,step_payload,step_format) VALUES (3,132,1,?,0)',(('2: '+entry).encode(),))
            db.commit(); db.close()
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            self.assertEqual(imp.run(),(1,0))
            # Full rescan re-records by the same stable id: count stays 1.
            self.assertEqual(imp.run(),(1,0))
            with sqlite3.connect(state/'tokens.sqlite3') as ledger:
                rows=ledger.execute("SELECT platform,model,actual_input,actual_output,cached,cache_creation FROM turns WHERE platform='antigravity'").fetchall()
            self.assertEqual(rows,[('antigravity','gemini-3.8-flash',60,3,10,None)])

    def test_antigravity_tombstone_blocks_reimport(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-tombstone'; epoch=int(time.time())-300
            gens=[
                ag_proto_gen(500,40,0,model='gemini-4-neon-tiered',thinking=5,cumulative=800),
                ag_proto_gen(600,50,2,model='gemini-4-neon-tiered',cache_read=100),
            ]
            write_antigravity_db(root/'ag'/'conversations'/(conv+'.db'),gens=gens,
                                 steps=[(1,ag_step_metadata(epoch,500)),(3,ag_step_metadata(epoch+30,600))])
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            self.assertEqual(imp.run(),(2,0))
            tombstone_id='imp-antigravity-'+hashlib.sha1(f'{conv}|p0|{epoch}'.encode()).hexdigest()[:24]
            keep_id='imp-antigravity-'+hashlib.sha1(f'{conv}|p2|{epoch+30}'.encode()).hexdigest()[:24]
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows={row[0]:row[1:] for row in db.execute('SELECT id,model,actual_input,actual_output,cached,cache_creation FROM turns')}
            self.assertEqual(rows[tombstone_id],('gemini-4-neon',800,45,300,None))
            keep_row=rows[keep_id]
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                db.execute('CREATE TABLE IF NOT EXISTS usage_duplicates (id TEXT PRIMARY KEY)')
                db.execute('INSERT INTO usage_duplicates VALUES (?)',(tombstone_id,))
                db.execute('DELETE FROM turns WHERE id=?',(tombstone_id,))
            self.assertEqual(imp.run(),(1,1))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows={row[0]:row[1:] for row in db.execute('SELECT id,model,actual_input,actual_output,cached,cache_creation FROM turns')}
            self.assertNotIn(tombstone_id,rows)
            self.assertEqual(rows[keep_id],keep_row)
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                db.execute('INSERT INTO turns (id,at,platform,sent,actual_input,actual_output,cached,exit_code,ready,model) VALUES (?,?,?,?,?,?,?,?,?,?)',
                           (tombstone_id,float(epoch),'antigravity',1,800,45,300,0,1,'gemini-4-neon'))
            self.assertEqual(imp.run(),(1,1))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                self.assertIsNone(db.execute('SELECT 1 FROM turns WHERE id=?',(tombstone_id,)).fetchone())
                self.assertEqual(db.execute('SELECT COUNT(*) FROM turns').fetchone()[0],1)

    def test_router_missing_and_invalid_schema_are_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp); imp.STATE=state
            imp.CLAUDE_PROJECTS=state/'missing-claude'; imp.CODEX_SESSIONS=state/'missing-codex'; imp.ZCODE_DB=state/'missing-zcode.db'
            self.assertEqual(imp.run(),(0,0))
            self.assertNotIn(imp.ZCODE_PROVIDER_BACKFILL_KEY,json.loads((state/'usage-import-state.json').read_text()))
            projects=state/'projects'; (projects/'projA').mkdir(parents=True)
            text=json.dumps({'type':'assistant','timestamp':iso_now(),'requestId':'safe','message':{'id':'safe','model':'claude-sonnet-5-5','usage':{'input_tokens':4,'output_tokens':1}}})+'\n'
            (projects/'projA'/'session.jsonl').write_text(text)
            imp.CLAUDE_PROJECTS=projects
            bad=state/'bad.db'; sqlite3.connect(bad).close(); imp.ROUTER_DB=bad
            from contextlib import redirect_stderr
            import io
            errors=io.StringIO()
            with redirect_stderr(errors):
                self.assertEqual(imp.run(),(1,0))
            self.assertIn('router database schema or query failed',errors.getvalue())
            self.assertNotIn('SELECT',errors.getvalue())
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM turns WHERE platform='claude'").fetchone()[0],1)


    def test_deepai_code_keeps_one_ledger_and_existing_price_modes(self):
        self.assertEqual(imp.codex_bill_target('DeepAI Code','openai_token_sharing'),('deepai','codex'))
        self.assertEqual(imp.codex_bill_target('DeepAI Code','openai'),('codex',None))
        self.assertEqual(imp.codex_bill_target('DeepAI Code','deepai-proxy','https://api.openai.com/v1'),('codex',None))
        self.assertEqual(imp.codex_bill_target('Codex Desktop','openai'),('codex',None))
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp)
            imp.STATE=state
            imp.CLAUDE_PROJECTS=state/'missing-claude'
            imp.ZCODE_DB=state/'missing-zcode.db'
            sessions=state/'sessions'
            day=sessions/'2026'/'11'/'08'
            day.mkdir(parents=True)
            imp.CODEX_SESSIONS=sessions
            shared='\n'.join([
                json.dumps({'type':'session_meta','payload':{'originator':'DeepAI Code','model_provider':'openai_token_sharing'}}),
                json.dumps({'type':'turn_context','payload':{'model':'gpt-6.1-sol'}}),
                json.dumps({'timestamp':iso_now(),'type':'token_usage_record','payload':{'response_id':'resp_shared','usage':{'input_tokens':1000000,'cached_input_tokens':0,'output_tokens':0}}}),
            ])+'\n'
            fresh='\n'.join([
                json.dumps({'type':'session_meta','payload':{'originator':'DeepAI Code','model_provider':'openai_token_sharing'}}),
                json.dumps({'type':'turn_context','payload':{'model':'gpt-6.1-sol'}}),
                json.dumps({'timestamp':iso_now(30),'type':'token_usage_record','payload':{'response_id':'resp_fresh','usage':{'input_tokens':1000000,'cached_input_tokens':0,'output_tokens':0}}}),
            ])+'\n'
            official='\n'.join([
                json.dumps({'type':'session_meta','payload':{'originator':'DeepAI Code','model_provider':'openai'}}),
                json.dumps({'type':'turn_context','payload':{'model':'gpt-6.1-sol'}}),
                json.dumps({'timestamp':iso_now(60),'type':'token_usage_record','payload':{'response_id':'resp_openai','usage':{'input_tokens':50,'cached_input_tokens':0,'output_tokens':5}}}),
            ])+'\n'
            foreign='\n'.join([
                json.dumps({'type':'session_meta','payload':{'originator':'DeepAI Code','model_provider':'deepai-proxy','base_url':'https://api.openai.com/v1'}}),
                json.dumps({'type':'turn_context','payload':{'model':'gpt-6.1-sol'}}),
                json.dumps({'timestamp':iso_now(90),'type':'token_usage_record','payload':{'response_id':'resp_foreign','usage':{'input_tokens':20,'cached_input_tokens':0,'output_tokens':2}}}),
            ])+'\n'
            shared_path=day/'rollout-shared.jsonl'
            shared_path.write_text(shared)
            (day/'rollout-fresh.jsonl').write_text(fresh)
            (day/'rollout-openai.jsonl').write_text(official)
            (day/'rollout-foreign.jsonl').write_text(foreign)
            shared_id='imp-codex-'+hashlib.sha1(b'resp_shared').hexdigest()[:24]
            ledger=imp.open_ledger(); ledger.commit(); ledger.close()
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                db.execute('INSERT INTO turns (id,at,platform,sent,actual_input,actual_output,cached,exit_code,ready,model) VALUES (?,?,?,?,?,?,?,?,?,?)',
                           (shared_id,time.time(),'codex',1,1000000,0,0,0,1,'gpt-6.1-sol'))
            (state/'usage-import-state.json').write_text(json.dumps({str(shared_path):shared_path.stat().st_size}))
            pi=state/'pi'; pi.mkdir()
            imp.DEEPAI_PI_ROOT=pi
            (pi/'direct.jsonl').write_text('\n'.join([
                json.dumps({'type':'message','id':'m1','timestamp':iso_now(),'message':{'role':'assistant','model':'glm-5.3-flash','responseId':'gen_1','durationMs':50,'usage':{'input':1000000,'output':0,'cacheRead':0,'cacheWrite':0}}}),
                json.dumps({'type':'message','id':'m2','timestamp':iso_now(5),'message':{'role':'assistant','model':'qwen3-14b','responseId':'gen_2','usage':{'input':100,'output':10,'cacheRead':0,'cacheWrite':0}}}),
                json.dumps({'type':'message','id':'m3','timestamp':iso_now(10),'message':{'role':'assistant','model':'mystery-model','responseId':'gen_3','usage':{'input':80,'output':8,'cacheRead':20,'cacheWrite':0}}}),
            ])+'\n')
            logs=state/'logs'; logs.mkdir()
            imp.DEEPAI_PROVIDER_LOGS=logs
            completed={'provider':'cursor','event':{'payload':{'type':'run.completed','result':{
                'id':'run-1','requestId':'req-cursor','status':'finished','durationMs':100,
                'model':{'id':'grok-4.7'},
                'usage':{'inputTokens':100,'outputTokens':10,'cacheReadTokens':40,'cacheWriteTokens':0}}}}}
            ended={'provider':'cursor','event':{'payload':{'type':'interaction.update','update':{
                'type':'turn-ended','usage':{'inputTokens':100,'outputTokens':10}}}}}
            (logs/'events.cursor.log').write_text(
                '[2026-11-08T15:20:45.157Z] NTIVE: '+json.dumps(completed)+'\n'
                '[2026-11-08T15:20:45.200Z] NTIVE: '+json.dumps(ended)+'\n')
            imp.run()
            imp.run()
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute('SELECT id,platform,provider_id,model,actual_input,actual_output,cached FROM turns').fetchall()
            by_id={row[0]:row[1:] for row in rows}
            self.assertEqual(by_id[shared_id],('deepai','codex','gpt-6.1-sol',1000000,0,0))
            fresh_id='imp-codex-'+hashlib.sha1(b'resp_fresh').hexdigest()[:24]
            self.assertEqual(by_id[fresh_id][0:3],('deepai','codex','gpt-6.1-sol'))
            openai_id='imp-codex-'+hashlib.sha1(b'resp_openai').hexdigest()[:24]
            foreign_id='imp-codex-'+hashlib.sha1(b'resp_foreign').hexdigest()[:24]
            self.assertEqual(by_id[openai_id][0],'codex')
            self.assertEqual(by_id[foreign_id][0],'codex')
            self.assertNotIn('cursor',{row[1] for row in rows})
            direct=[row for row in rows if row[0].startswith('imp-deepai-direct-')]
            self.assertEqual(len(direct),3)
            cursor_rows=[row for row in rows if row[0].startswith('imp-deepai-cursor-')]
            self.assertEqual(len(cursor_rows),1)
            self.assertEqual(cursor_rows[0][1:5],('deepai','cursor','grok-4.7',140))
            auto_line='[2026-11-08T15:17:35.988Z] NTIVE: '+json.dumps({
                'provider':'cursor','event':{'payload':{'type':'run.completed','result':{
                    'id':'run-auto','requestId':'req-auto','status':'finished','durationMs':1914,
                    'model':{'id':'default'},
                    'usage':{'inputTokens':13767,'outputTokens':57,'cacheReadTokens':3968,'cacheWriteTokens':0}}}}})
            self.assertEqual(imp.deepai_cursor_entries(auto_line+'\n')[0][1],'Auto')
            import prices
            self.assertEqual(prices.price_for('Auto', state_dir=state, mode='actual')['input'], 2)
            self.assertEqual(prices.price_for('default', state_dir=state, mode='official')['output'], 6)
            self.assertEqual(prices.price_for('grok-4.7', state_dir=state, mode='actual')['input'], 2)
            self.assertEqual(sum(1 for row in rows if row[0]==shared_id),1)
            import console_data
            with patch('console_data.project_rows',return_value={'rows':[],'error':None}):
                actual=console_data.snapshot(state,health=False,cost_mode='actual')
                official=console_data.snapshot(state,health=False,cost_mode='official')
            names={group['platform'] for group in actual['by_platform']}
            self.assertIn('deepai',names)
            self.assertNotIn('cursor',names)
            deepai=next(group for group in actual['by_platform'] if group['platform']=='deepai')
            codex=next(group for group in actual['by_platform'] if group['platform']=='codex')
            self.assertEqual(codex['requests'],2)
            self.assertGreaterEqual(deepai['requests'],5)
            models={(item['platform'],item['model']):item for item in actual['by_model']}
            self.assertAlmostEqual(models[('deepai','glm-5.3-flash')]['cost_actual_usd'],0.15,places=6)
            self.assertFalse(models[('deepai','glm-5.3-flash')]['free'])
            self.assertTrue(models[('deepai','qwen3-14b')]['free'])
            self.assertEqual(models[('deepai','qwen3-14b')]['cost_actual_usd'],0)
            self.assertEqual(models[('deepai','qwen3-14b')]['sources'],['direct'])
            self.assertFalse(models[('deepai','mystery-model')]['priced'])
            self.assertFalse(models[('deepai','mystery-model')]['free'])
            self.assertEqual(models[('deepai','mystery-model')]['unpriced_requests'],1)
            self.assertEqual(models[('deepai','mystery-model')]['cost_actual_usd'],0)
            self.assertIn('mystery-model',actual['unpriced_models'])
            self.assertEqual(models[('deepai','gpt-6.1-sol')]['sources'],['codex'])
            detail=console_data.snapshot(state,platform='deepai',model='gpt-6.1-sol',health=False,cost_mode='actual')
            self.assertTrue(detail['recent'])
            self.assertTrue(all(row['platform']=='deepai' and row['client_platform']=='codex' for row in detail['recent']))
            official_models={(item['platform'],item['model']):item for item in official['by_model']}
            self.assertFalse(official_models[('deepai','mystery-model')]['priced'])
            self.assertFalse(official_models[('deepai','mystery-model')]['free'])
            self.assertGreater(official_models[('deepai','glm-5.3-flash')]['cost_actual_usd'],0)

    def test_claude_multiblock_chunks_with_different_timestamps_dedup_to_one_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            imp.STATE=Path(tmp)
            projects=Path(tmp)/'projects'; session=projects/'projA'
            session.mkdir(parents=True)
            log=session/'multi.jsonl'
            # Same (message.id, requestId) emitted across thinking/text/tool_use
            # blocks with slightly different timestamps and a stale zero-usage chunk.
            lines=[
                json.dumps({'type':'assistant','timestamp':iso_now(0),'requestId':'req_m','message':{'id':'msg_m','model':'claude-opus-5-5','usage':{'input_tokens':2,'cache_creation_input_tokens':100,'cache_read_input_tokens':5000,'output_tokens':42}}}),
                json.dumps({'type':'assistant','timestamp':iso_now(2),'requestId':'req_m','message':{'id':'msg_m','model':'claude-opus-5-5','usage':{'input_tokens':2,'cache_creation_input_tokens':100,'cache_read_input_tokens':5000,'output_tokens':42}}}),
                json.dumps({'type':'assistant','timestamp':iso_now(3),'requestId':'req_m','message':{'id':'msg_m','model':'claude-opus-5-5','usage':{'input_tokens':0,'cache_creation_input_tokens':0,'cache_read_input_tokens':0,'output_tokens':0}}}),
            ]
            log.write_text('\n'.join(lines)+'\n')
            original=(imp.CLAUDE_PROJECTS,imp.ZCODE_DB,imp.CODEX_SESSIONS)
            imp.CLAUDE_PROJECTS=projects; imp.ZCODE_DB=Path(tmp)/'missing.sqlite'; imp.CODEX_SESSIONS=Path(tmp)/'missing-sessions'
            try:
                imported,skipped=imp.run()
                self.assertEqual((imported,skipped),(1,0))
                # A trailing zero-usage chunk arriving in a later poll must not overwrite the real row.
                with log.open('a') as f:
                    f.write(json.dumps({'type':'assistant','timestamp':iso_now(5),'requestId':'req_m','message':{'id':'msg_m','model':'claude-opus-5-5','usage':{'input_tokens':0,'cache_creation_input_tokens':0,'cache_read_input_tokens':0,'output_tokens':0}}})+'\n')
                imported,skipped=imp.run()
                self.assertEqual((imported,skipped),(0,1))
                with sqlite3.connect(str(Path(tmp)/'tokens.sqlite3')) as db:
                    rows=db.execute('SELECT actual_input,actual_output,cached,cache_creation FROM turns').fetchall()
                self.assertEqual(rows,[(5102,42,5000,100)])
            finally:
                imp.CLAUDE_PROJECTS,imp.ZCODE_DB,imp.CODEX_SESSIONS=original

    def test_devin_sessions_db_import_dedups_compactions_and_advances_watermark(self):
        def make_user_status(email):
            email_bytes=email.encode('utf-8')
            pb=bytes([(7<<3)|2,len(email_bytes)])+email_bytes
            return json.dumps({'version':1,'payload':base64.b64encode(pb).decode()})

        def assistant_msg(req_id,msg_id,model,plain,out,read,creation,duration_ms,created_iso):
            return json.dumps({
                'message_id':msg_id,
                'role':'assistant',
                'content':'',
                'metadata':{
                    'request_id':req_id,
                    'generation_model':model,
                    'created_at':created_iso,
                    'metrics':{
                        'input_tokens':plain,
                        'output_tokens':out,
                        'cache_read_tokens':read,
                        'cache_creation_tokens':creation,
                        'context_input_tokens':plain+(read or 0)+(creation or 0),
                        'total_time_ms':duration_ms,
                    },
                },
            })

        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            state=root/'state'; state.mkdir()
            cache=root/'devin-cache'; cache.mkdir()
            (cache/'user_status.abc.bin').write_text(make_user_status('devin@example.com'))
            db_path=root/'sessions.db'
            src=sqlite3.connect(str(db_path))
            src.execute('CREATE TABLE message_nodes (row_id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, node_id INTEGER NOT NULL, parent_node_id INTEGER, chat_message TEXT NOT NULL, created_at INTEGER NOT NULL, metadata TEXT)')
            recent_iso=iso_now(-60)
            old_iso='2026-10-01T00:00:00.000000Z'
            # Row 1 & 2: identical request_id duplicated by a compaction snapshot.
            m1=assistant_msg('req-fable-1','msg-fable-1','claude-fable-5-2-xhigh',100,200,900_000,10_000,8500,recent_iso)
            src.execute("INSERT INTO message_nodes (session_id,node_id,parent_node_id,chat_message,created_at) VALUES ('s1',1,0,?,1795090000)",(m1,))
            src.execute("INSERT INTO message_nodes (session_id,node_id,parent_node_id,chat_message,created_at) VALUES ('s1',20,19,?,1795090100)",(m1,))
            # Row 3: non-assistant user message (must be skipped, watermark still advances past it).
            src.execute("INSERT INTO message_nodes (session_id,node_id,parent_node_id,chat_message,created_at) VALUES ('s1',21,20,?,1795090110)",
                        (json.dumps({'message_id':'u1','role':'user','content':'hi','metadata':{'metrics':None}}),))
            # Row 4: nullable cache fields (e.g. compactor / swe-2) + old timestamp (>48h -> account stays NULL).
            m2=assistant_msg('req-swe-1','msg-swe-1','swe-2-high',5000,300,None,None,1996,old_iso)
            src.execute("INSERT INTO message_nodes (session_id,node_id,parent_node_id,chat_message,created_at) VALUES ('s1',22,21,?,1790812800)",(m2,))
            src.commit()
            src.close()

            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'
            imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.sqlite'
            imp.DEVIN_DB=db_path
            imp.DEVIN_CACHE_DIR=cache

            self.assertEqual(imp.run(),(2,0))
            # Second run with no new message_nodes is an O(1) no-op.
            self.assertEqual(imp.run(),(0,0))
            marks=json.loads((state/'usage-import-state.json').read_text())
            self.assertEqual(marks[imp.DEVIN_DB_KEY],4)

            # A later compaction re-saves req-fable-1 AND adds a new tool+assistant turn.
            src=sqlite3.connect(str(db_path))
            src.execute("INSERT INTO message_nodes (session_id,node_id,parent_node_id,chat_message,created_at) VALUES ('s1',30,29,?,1795090200)",(m1,))
            m3=assistant_msg('req-fable-2','msg-fable-2','claude-fable-5-2-low',50,100,100_000,5_000,2500,recent_iso)
            src.execute("INSERT INTO message_nodes (session_id,node_id,parent_node_id,chat_message,created_at) VALUES ('s1',31,30,?,1795090210)",(m3,))
            src.execute("INSERT INTO message_nodes (session_id,node_id,parent_node_id,chat_message,created_at) VALUES ('s1',32,31,?,1795090220)",
                        (json.dumps({'message_id':'t1','role':'tool','content':'ok','metadata':{}}),))
            src.commit()
            src.close()

            self.assertEqual(imp.run(),(2,0))  # re-saves m1 in-place + imports m3
            self.assertEqual(imp.run(),(0,0))
            self.assertEqual(json.loads((state/'usage-import-state.json').read_text())[imp.DEVIN_DB_KEY],7)

            with sqlite3.connect(state/'tokens.sqlite3') as ledger:
                rows=ledger.execute("SELECT id,platform,model,actual_input,actual_output,cached,cache_creation,duration_ms,account FROM turns ORDER BY model").fetchall()
            self.assertEqual(len(rows),3)
            by_id={r[0]:r[1:] for r in rows}
            f1_id='imp-devin-'+hashlib.sha1(b'devin|req-fable-1').hexdigest()[:24]
            f2_id='imp-devin-'+hashlib.sha1(b'devin|req-fable-2').hexdigest()[:24]
            s1_id='imp-devin-'+hashlib.sha1(b'devin|req-swe-1').hexdigest()[:24]
            self.assertEqual(by_id[f1_id],('devin','claude-fable-5-2-xhigh',910_100,200,900_000,10_000,8500.0,'devin@example.com'))
            self.assertEqual(by_id[f2_id],('devin','claude-fable-5-2-low',105_050,100,100_000,5_000,2500.0,'devin@example.com'))
            self.assertEqual(by_id[s1_id],('devin','swe-2-high',5000,300,0,None,1996.0,None))

            import console_data
            with patch('console_data.project_rows',return_value={'rows':[],'error':None}):
                snap=console_data.snapshot(state,health=False,cost_mode='official')
            self.assertIn('devin',snap['platforms'])
            by_model={(m['platform'],m['model']):m for m in snap['by_model']}
            fable=by_model[('devin','claude-fable-5-2')]
            self.assertEqual(fable['requests'],2)
            self.assertEqual(fable['actual_input'],1_015_150)
            self.assertEqual(fable['actual_output'],300)
            self.assertEqual(fable['cached'],1_000_000)
            self.assertEqual(fable['cache_write'],15_000)
            self.assertTrue(fable['priced'])
            # Fable 5.2: plain 150 * $8/1M + read 1M * $0.20/1M + write 15k * $10/1M + out 300 * $40/1M
            # = 0.0012 + 0.20 + 0.15 + 0.012 = 0.3632
            self.assertAlmostEqual(fable['cost_actual_usd'],0.3632,places=6)
            swe=by_model[('devin','swe-2')]
            self.assertEqual(swe['requests'],1)
            self.assertTrue(swe['priced'])
            self.assertFalse(swe['free'])
            # SWE-2 promotional rate (before 2027-01-01): 5000*$0.50/1M + 300*$2.50/1M = $0.00325
            self.assertAlmostEqual(swe['cost_actual_usd'],0.00325,places=6)
            self.assertEqual(snap['unpriced_models'],[])

    def test_antigravity_isolated_discovery_accounts_and_test_isolation_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); base=root/'instances.noindex'
            roots={}
            for name in ('A','B','E'):
                ag=base/name/'home'/'.gemini'/'antigravity-cli'
                ag.mkdir(parents=True)
                roots[name]=ag
            with patch.multiple(imp,ANTIGRAVITY_ROOTS=(),_DEFAULT_ANTIGRAVITY_ROOTS=(),
                                ANTIGRAVITY_ISOLATED_BASE=base,_DEFAULT_ANTIGRAVITY_ISOLATED_BASE=base):
                sources=imp.discover_antigravity_sources()
                self.assertEqual([account for _path,account in sources],['agy-A','agy-B','agy-E'])
                self.assertEqual([path for path,_account in sources],[roots['A'],roots['B'],roots['E']])
                duplicate=base/'A/../A/home/.gemini/antigravity-cli'
                deduped=imp.discover_antigravity_sources(roots=(roots['A'],duplicate),isolated_base=base)
                resolved=[path.resolve() for path,_account in deduped]
                self.assertEqual(len(deduped),3)
                self.assertEqual(len(resolved),len(set(resolved)))
                self.assertEqual(resolved.count(roots['A'].resolve()),1)
                with patch.object(imp,'ANTIGRAVITY_ROOTS',(root/'missing-antigravity',)):
                    self.assertEqual(imp.discover_antigravity_sources(),[])

    def test_antigravity_host_account_hostname_and_env_override(self):
        cases=(('macbook-pro','agy-macbook'),('build-mini','agy-mini'),
               ('Dev-Box.local','agy-dev-box'),('!!!.local','agy-local'))
        with patch.dict(imp.os.environ,{'ANTIGRAVITY_HOST_ACCOUNT':''}):
            for hostname,expected in cases:
                with self.subTest(hostname=hostname),patch.object(imp.os,'uname',return_value=Mock(nodename=hostname)):
                    self.assertEqual(imp.antigravity_host_account(),expected)
        with patch.dict(imp.os.environ,{'ANTIGRAVITY_HOST_ACCOUNT':'  custom-instance  '}):
            with patch.object(imp.os,'uname',return_value=Mock(nodename='macbook-pro')):
                self.assertEqual(imp.antigravity_host_account(),'custom-instance')

    def test_isolated_instances_import_with_instance_accounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            base=root/'instances.noindex'
            epoch=int(time.time())-300
            for index,name in enumerate(('A','B','E')):
                conv=f'conv-{name}'
                logs=(base/name/'home'/'.gemini'/'antigravity-cli'/'brain'/conv/
                      '.system_generated'/'logs')
                logs.mkdir(parents=True)
                line=planner_json(1,iso_at(epoch+index),plain=100+index,output=10+index,read=5,
                                  creation=2,model='gemini-4-neon-high')
                (logs/'transcript.jsonl').write_text(line+'\n')
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(); imp.ANTIGRAVITY_ISOLATED_BASE=base
            self.assertEqual(imp.run(),(3,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute("SELECT account,actual_input,actual_output FROM turns WHERE platform='antigravity' ORDER BY account").fetchall()
            self.assertEqual([row[0] for row in rows],['agy-A','agy-B','agy-E'])
            self.assertEqual([row[1:] for row in rows],[(107,10),(108,11),(109,12)])

    def test_antigravity_transcript_lines_exact_tokens_statuses_and_dedup(self):
        epoch=int(time.time())-300
        created=iso_at(epoch)
        valid=planner_json(1,created,plain=100,output=9,read=40,creation=5,
                           model='Gemini 4 Neon (High)',extra={'thinking_tokens':999})
        fallback_row={'step_index':2,'type':'PLANNER_RESPONSE','created_at':iso_at(epoch+1),
                      'input_tokens':10,'output_tokens':2,'cache_read_tokens':1,'cache_write_tokens':6}
        missing_input={'step_index':3,'type':'PLANNER_RESPONSE','status':'DONE','created_at':iso_at(epoch+2),'output_tokens':1}
        lines=[
            valid,
            json.dumps(fallback_row),
            planner_json(4,iso_at(epoch+4),plain=999,output=1,status='ERROR'),
            json.dumps(missing_input),
            planner_json(5,iso_at(epoch+5),plain=-1,output=1),
            planner_json(6,iso_at(epoch+6),plain=1,output=-2),
            '{broken',
            json.dumps(['not-a-dict']),
            valid,
        ]
        entries=list(imp.antigravity_transcript_lines('\n'.join(lines)+'\n','conv-x'))
        self.assertEqual(len(entries),2)
        first,second=entries
        self.assertEqual(first[0],float(epoch))
        self.assertEqual(first[1],'gemini-4-neon-high')
        self.assertEqual(first[2:7],(145,9,40,5,None))
        self.assertEqual(first[7],f'conv-x|1|{created}')
        self.assertEqual(second[2:7],(17,2,1,6,None))
        self.assertEqual(second[7],f'conv-x|2|{iso_at(epoch+1)}')
        with tempfile.TemporaryDirectory() as tmp:
            path=(Path(tmp)/'brain'/'conv-x'/'.system_generated'/'logs'/'transcript.jsonl')
            path.parent.mkdir(parents=True)
            path.write_text(valid+'\n')
            whole=list(imp.antigravity_transcript_entries(path))
            self.assertEqual(len(whole),1)
            self.assertEqual(whole[0][7],first[7])

    def test_antigravity_transcript_incremental_fallback_preference_and_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-t'
            logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'
            logs.mkdir(parents=True)
            full=logs/'transcript_full.jsonl'; transcript=logs/'transcript.jsonl'
            epoch=int(time.time())-600
            def line(step,output):
                return planner_json(step,iso_at(epoch+step),plain=100,output=output,read=10,
                                    creation=0,model='gemini-4-neon-high')
            full.write_text(line(1,3)+'\n')
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            self.assertEqual(imp.run(),(1,0))
            with full.open('a') as file: file.write(line(2,4)+'\n')
            self.assertEqual(imp.run(),(1,0))
            self.assertEqual(imp.run(),(0,0))
            transcript.write_text(line(3,5)+'\n')
            with full.open('a') as file: file.write(line(99,99)+'\n')
            self.assertEqual(imp.run(),(1,0))
            with transcript.open('a') as file: file.write(line(4,6)+'\n')
            self.assertEqual(imp.run(),(1,0))
            transcript.write_text(line(5,7)+'\n')
            self.assertEqual(imp.run(),(1,0))
            transcript.write_text('{}\n')
            self.assertEqual(imp.run(),(0,0))
            saved=json.loads((state/'usage-import-state.json').read_text())
            self.assertNotIn('ag-transcript-active:'+str(transcript),saved)
            with transcript.open('a') as file: file.write(line(6,8)+'\n')
            self.assertEqual(imp.run(),(1,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute("SELECT actual_output FROM turns WHERE platform='antigravity' ORDER BY at").fetchall()
            self.assertEqual([row[0] for row in rows],[3,4,5,6,7,8])

    def test_transcript_authoritative_skips_db_and_binary_payload_uses_proto(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-sync'; epoch=int(time.time())-300
            logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'
            logs.mkdir(parents=True)
            line=planner_json(1,iso_at(epoch),plain=100,output=12,read=30,creation=5,
                              model='gemini-4-neon-high')
            (logs/'transcript.jsonl').write_text(line+'\n')
            fake=json.dumps({'step_index':99,'type':'PLANNER_RESPONSE','status':'DONE',
                             'created_at':iso_at(epoch),'input_tokens':99999,'output_tokens':99})
            binary_payload=b'\x08\x01\x12\x00'+fake.encode()+b'\x00'
            gen=ag_proto_gen(100,10,0,model='gemini-4-neon-tiered',cache_read=25,cumulative=99999)
            db_path=write_antigravity_db(root/'ag'/'conversations'/(conv+'.db'),gens=[gen],
                                         steps=[(1,ag_step_metadata(epoch,100))],payloads=[(7,binary_payload)])
            entries=list(imp.antigravity_entries(db_path))
            self.assertEqual(len(entries),1)
            self.assertEqual(entries[0][1],'gemini-4-neon')
            self.assertEqual(entries[0][2:6],(125,10,25,0))
            self.assertTrue(entries[0][7].startswith(conv+'|p0|'))
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            self.assertEqual(imp.run(),(1,0))
            self.assertEqual(imp.run(),(0,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute("SELECT model,actual_input,actual_output,cached,cache_creation FROM turns WHERE platform='antigravity'").fetchall()
            self.assertEqual(rows,[('gemini-4-neon-high',135,12,30,5)])

    def test_transcript_upgrades_legacy_proto_row_in_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-upgrade'; epoch=int(time.time())-300
            gen=ag_proto_gen(500,40,0,model='gemini-4-neon-tiered',thinking=5,cumulative=800)
            write_antigravity_db(root/'ag'/'conversations'/(conv+'.db'),gens=[gen],
                                 steps=[(1,ag_step_metadata(epoch,500))])
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            self.assertEqual(imp.run(),(1,0))
            legacy_id='imp-antigravity-'+hashlib.sha1(f'{conv}|p0|{epoch}'.encode()).hexdigest()[:24]
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                before=db.execute('SELECT id,model,actual_input,actual_output,cached,cache_creation FROM turns').fetchall()
            self.assertEqual(before,[(legacy_id,'gemini-4-neon',800,45,300,None)])
            logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'
            logs.mkdir(parents=True)
            precise=planner_json(1,iso_at(epoch),plain=500,output=42,read=310,creation=7,
                                 model='gemini-4-neon-high')
            (logs/'transcript.jsonl').write_text(precise+'\n')
            self.assertEqual(imp.run(),(1,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute('SELECT id,model,actual_input,actual_output,cached,cache_creation FROM turns').fetchall()
            self.assertEqual(rows,[(legacy_id,'gemini-4-neon-high',817,42,310,7)])
            self.assertEqual(imp.run(),(0,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM turns').fetchone()[0],1)

    def test_transcript_without_model_uses_gen_of_previous_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-step-models'; epoch=int(time.time())-300
            gens=[
                ag_proto_gen(500,40,0,model='gemini-4-carbon-tiered',cache_read=100),
                ag_proto_gen(600,50,2,model='gemini-4-hydrogen',cache_read=100),
            ]
            write_antigravity_db(root/'ag'/'conversations'/(conv+'.db'),gens=gens)
            logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'; logs.mkdir(parents=True)
            lines=[
                planner_json(1,iso_at(epoch),plain=500,output=40,read=100),
                planner_json(2,iso_at(epoch+1),plain=550,output=41,read=110,model='gemini-4-neon-high'),
                planner_json(3,iso_at(epoch+2),plain=600,output=50,read=120),
            ]
            (logs/'transcript.jsonl').write_text('\n'.join(lines)+'\n')
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            self.assertEqual(imp.run(),(3,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute("SELECT model,actual_input,actual_output FROM turns WHERE platform='antigravity' ORDER BY at").fetchall()
            self.assertEqual(rows,[
                ('gemini-4-carbon',600,40),
                ('gemini-4-neon-high',660,41),
                ('gemini-4-hydrogen',720,50),
            ])

    def test_transcript_model_fallback_refuses_ambiguous_or_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            epoch=int(time.time())-300; created=iso_at(epoch)
            convs=('conv-ambiguous','conv-placeholder','conv-missing')
            write_antigravity_db(root/'ag'/'conversations'/(convs[0]+'.db'),gens=[
                ag_proto_gen(500,40,0,model='gemini-4-carbon-tiered',cache_read=100),
                ag_proto_gen(500,40,0,model='gemini-4-neon-tiered',cache_read=100),
            ])
            inner=(pb_field_msg(20,pb_field_str(1,'last_step_index')+pb_field_str(2,'0'))+
                   pb_field_msg(20,pb_field_str(1,'model_enum')+pb_field_str(2,'MODEL_PLACEHOLDER_TEST')))
            write_antigravity_db(root/'ag'/'conversations'/(convs[1]+'.db'),gens=[pb_field_msg(1,inner)])
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            for conv in convs:
                logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'; logs.mkdir(parents=True)
                (logs/'transcript.jsonl').write_text(planner_json(1,created,plain=500,output=40,read=100)+'\n')
            self.assertEqual(imp.run(),(3,0))
            row_ids={conv:'imp-antigravity-'+hashlib.sha1(f'{conv}|1|{created}'.encode()).hexdigest()[:24]
                     for conv in convs}
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                models={row[0]:row[1] for row in db.execute('SELECT id,model FROM turns')}
            for conv in convs:
                with self.subTest(conv=conv):
                    self.assertEqual(models.get(row_ids[conv]),'antigravity-unknown')

    def test_upgrade_keeps_legacy_model_when_transcript_has_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-upgrade-unknown'; epoch=int(time.time())-300
            gen=ag_proto_gen(500,40,0,model='gemini-4-neon-tiered',thinking=5,cumulative=800)
            db_path=write_antigravity_db(root/'ag'/'conversations'/(conv+'.db'),gens=[gen],
                                         steps=[(1,ag_step_metadata(epoch,500))])
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            self.assertEqual(imp.run(),(1,0))
            legacy_id='imp-antigravity-'+hashlib.sha1(f'{conv}|p0|{epoch}'.encode()).hexdigest()[:24]
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                before=db.execute('SELECT id,model,actual_input,actual_output,cached,cache_creation FROM turns').fetchall()
            self.assertEqual(before,[(legacy_id,'gemini-4-neon',800,45,300,None)])
            db_path.unlink()
            write_antigravity_db(db_path)
            logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'; logs.mkdir(parents=True)
            precise=planner_json(1,iso_at(epoch),plain=500,output=42,read=310,creation=7)
            (logs/'transcript.jsonl').write_text(precise+'\n')
            self.assertEqual(imp.run(),(1,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute('SELECT id,model,actual_input,actual_output,cached,cache_creation FROM turns').fetchall()
            self.assertEqual(rows,[(legacy_id,'gemini-4-neon',817,42,310,7)])

    def test_backfill_antigravity_unknown_models_updates_only_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-backfill'; epoch=int(time.time())-600; created=iso_at(epoch)
            write_antigravity_db(root/'ag'/'conversations'/(conv+'.db'),gens=[
                ag_proto_gen(500,40,0,model='gemini-4-carbon-tiered',cache_read=100),
            ])
            logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'; logs.mkdir(parents=True)
            (logs/'transcript.jsonl').write_text(planner_json(1,created,plain=500,output=40,read=100)+'\n')
            imp.STATE=state
            imp.ANTIGRAVITY_ROOTS=(root/'ag',)
            transcript_id='imp-antigravity-'+hashlib.sha1(f'{conv}|1|{created}'.encode()).hexdigest()[:24]
            legacy_id='imp-antigravity-'+hashlib.sha1(f'{conv}|p0|{epoch}'.encode()).hexdigest()[:24]
            unmatched_id='imp-antigravity-unmatched'
            connection=imp.open_ledger()
            try:
                insert=('INSERT INTO turns (id,at,platform,sent,before_est,after_est,jev_est,actual_input,actual_output,'
                        'cached,exit_code,ready,jev_actual_input,jev_actual_output,model,cache_creation,duration_ms,'
                        'provider_id,account,kiro_credits,context_usage_percent) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)')
                rows=[]
                for index,row_id in enumerate((transcript_id,legacy_id,unmatched_id)):
                    rows.append((row_id,float(epoch+index),'antigravity',1,900+index,800+index,index,
                                 600+index,40+index,100+index,0,1,50+index,60+index,'antigravity-unknown',
                                 5+index,123.0+index,'provider-'+str(index),'agy-test',1.5+index,42.0+index))
                connection.executemany(insert,rows)
                connection.commit()
                column_names=[row[1] for row in connection.execute('PRAGMA table_info(turns)')]
                def snapshot():
                    return {row[0]:dict(zip(column_names,row)) for row in connection.execute('SELECT * FROM turns')}
                before=snapshot()
                expected={'updated':2,'by_model':{'gemini-4-carbon':2},
                          'by_kind':{'transcript':1,'legacy':1,'db':0}}
                self.assertEqual(imp.backfill_antigravity_unknown_models(connection,dry_run=True),expected)
                self.assertEqual(snapshot(),before)
                self.assertEqual(imp.backfill_antigravity_unknown_models(connection),expected)
                after=snapshot()
                self.assertEqual(len(after),len(before))
                self.assertEqual(after[transcript_id]['model'],'gemini-4-carbon')
                self.assertEqual(after[legacy_id]['model'],'gemini-4-carbon')
                self.assertEqual(after[unmatched_id]['model'],'antigravity-unknown')
                for row_id,before_row in before.items():
                    for column in column_names:
                        if column!='model':
                            self.assertEqual(after[row_id][column],before_row[column],f'{row_id}:{column}')
                empty={'updated':0,'by_model':{},'by_kind':{'transcript':0,'legacy':0,'db':0}}
                self.assertEqual(imp.backfill_antigravity_unknown_models(connection),empty)
            finally:
                connection.close()

    def test_transcript_upgrades_legacy_row_keyed_by_earlier_same_plain_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-repeat'; e0=int(time.time())-300; e1=e0+14
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',); imp.ANTIGRAVITY_ISOLATED_BASE=root/'missing-isolated'
            self.assertEqual(imp.run(),(0,0))
            old1='imp-antigravity-'+hashlib.sha1(f'{conv}|p5|{e0}'.encode()).hexdigest()[:24]
            old2='imp-antigravity-'+hashlib.sha1(f'{conv}|p7|{e0}'.encode()).hexdigest()[:24]
            rows=[]
            for row_id,at,input_total,output,cached in ((old1,e0,8000,40,2000),(old2,e0,8100,41,2100)):
                rows.append((row_id,at,'antigravity',1,None,None,0,input_total,output,cached,0,1,None,None,'gemini-4-neon',None,None,None,None))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                db.executemany('INSERT INTO turns (id,at,platform,sent,before_est,after_est,jev_est,actual_input,actual_output,cached,exit_code,ready,jev_actual_input,jev_actual_output,model,cache_creation,duration_ms,provider_id,account) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',rows)
            logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'; logs.mkdir(parents=True)
            lines=[
                planner_json(6,iso_at(e0),plain=5749,output=42,read=310,creation=7,model='gemini-4-neon-high'),
                planner_json(8,iso_at(e1),plain=5749,output=43,read=320,creation=8,model='gemini-4-neon-high'),
            ]
            (logs/'transcript.jsonl').write_text('\n'.join(lines)+'\n')
            with patch.dict(os.environ,{'ANTIGRAVITY_HOST_ACCOUNT':'agy-test'}):
                self.assertEqual(imp.run(),(2,0))
                with sqlite3.connect(state/'tokens.sqlite3') as db:
                    rows=db.execute('SELECT id,actual_input,actual_output,cached,cache_creation,at,account FROM turns WHERE platform=? ORDER BY at',('antigravity',)).fetchall()
                self.assertEqual(rows,[
                    (old1,5749+310+7,42,310,7,float(e0),'agy-test'),
                    (old2,5749+320+8,43,320,8,float(e1),'agy-test')])
                self.assertEqual(imp.run(),(0,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM turns WHERE platform='antigravity'").fetchone()[0],2)

    def test_transcript_records_canceled_with_tokens_and_skips_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'; state.mkdir()
            conv='conv-status'; epoch=int(time.time())-300
            imp.STATE=state
            imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
            imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
            imp.ANTIGRAVITY_ROOTS=(root/'ag',); imp.ANTIGRAVITY_ISOLATED_BASE=root/'missing-isolated'
            logs=root/'ag'/'brain'/conv/'.system_generated'/'logs'; logs.mkdir(parents=True)
            lines=[
                planner_json(1,iso_at(epoch),plain=100,output=10,read=5,creation=2,model='gemini-4-neon-high'),
                planner_json(2,iso_at(epoch+1),plain=200,output=20,read=6,creation=3,status='CANCELED',model='gemini-4-neon-high'),
                planner_json(3,iso_at(epoch+2),plain=300,output=30,read=7,creation=4,status='RUNNING',model='gemini-4-neon-high'),
            ]
            (logs/'transcript.jsonl').write_text('\n'.join(lines)+'\n')
            self.assertEqual(imp.run(),(2,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute("SELECT actual_input,actual_output,cached,cache_creation FROM turns WHERE platform='antigravity' ORDER BY at").fetchall()
            self.assertEqual(rows,[(107,10,5,2),(209,20,6,3)])

    def test_muse_usage_follows_runtime_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); state=root/'state'
            with patch.dict(os.environ) as env:
                env.pop('MUSE_USAGE',None)
                imp.MUSE_USAGE=None
                imp.STATE=state
                imp.CLAUDE_PROJECTS=root/'missing-claude'; imp.CODEX_SESSIONS=root/'missing-codex'
                imp.ZCODE_DB=root/'missing-zcode.db'; imp.ROUTER_DB=root/'missing-router.db'
                imp.ANTIGRAVITY_ROOTS=(root/'missing-antigravity',); imp.ANTIGRAVITY_ISOLATED_BASE=root/'missing-isolated'
                self.assertEqual(imp.muse_usage_path(),state/'imports/muse-usage.jsonl')
                path=imp.muse_usage_path(); path.parent.mkdir(parents=True)
                path.write_text(json.dumps({'id':'m1','at':'2026-11-25T16:00:00-05:00','model':None,'input_tokens':100,'output_tokens':7})+'\n')
                self.assertEqual(imp.run(),(1,0))
            with sqlite3.connect(state/'tokens.sqlite3') as db:
                rows=db.execute('SELECT platform,model,actual_input,actual_output FROM turns').fetchall()
            self.assertEqual(rows,[('muse','muse',100,7)])

    def test_antigravity_modern_proto_exact_counts_fifo_and_step_fallback(self):
        epoch=int(time.time())-600
        gens=[
            ag_proto_gen(5000,100,0,cache_read=700,thinking=999,cumulative=99999),
            ag_proto_gen(5000,50,2,cache_read=701,thinking=999,cumulative=99999),
            ag_proto_gen(5000,70,7,cache_read=702,thinking=999,cumulative=99999),
            ag_proto_gen(6000,30,4,mark9=True,thinking=999,cumulative=99999),
            ag_proto_gen(7000,40,6,mark9=True,thinking=999,cumulative=99999),
            ag_proto_gen(8000,50,8,mark9=True,thinking=999,cumulative=99999),
        ]
        steps=[
            (1,ag_step_metadata(epoch,5000)),
            (3,ag_step_metadata(epoch+30,5000)),
            (5,ag_step_metadata(epoch+60,6000)),
            (7,ag_step_metadata(epoch+90)),
            (8,ag_step_metadata(epoch+120)),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path=write_antigravity_db(Path(tmp)/'conversations'/'conv-modern.db',gens=gens,steps=steps)
            entries=list(imp.antigravity_entries(path))
        self.assertEqual(len(entries),6)
        self.assertEqual(entries[0][0],float(epoch))
        self.assertEqual(entries[0][2:6],(5700,100,700,0))
        self.assertEqual(entries[1][0],float(epoch+30))
        self.assertEqual(entries[1][2:6],(5701,50,701,0))
        self.assertEqual(entries[2][0],float(epoch+30))
        self.assertEqual(entries[2][2:6],(5702,70,702,0))
        self.assertEqual(entries[3][0],float(epoch+60))
        self.assertEqual(entries[3][2:6],(6000,30,0,0))
        self.assertEqual(entries[4][0],float(epoch+90))
        self.assertEqual(entries[4][2:6],(7000,40,0,0))
        self.assertEqual(entries[5][0],float(epoch+120))
        self.assertEqual(entries[5][2:6],(8000,50,0,0))

    def test_antigravity_model_normalization_display_generic_and_aliases(self):
        displays={
            'Gemini 4 Neon (High)':'gemini-4-neon-high',
            'Gemini 4 Neon (Medium)':'gemini-4-neon-medium',
            'Gemini 4 Neon (Low)':'gemini-4-neon-low',
            'Gemini 4 Carbon (High)':'gemini-4-carbon-high',
            'Gemini 4 Carbon (Medium)':'gemini-4-carbon-medium',
            'Gemini 4 Carbon (Low)':'gemini-4-carbon-low',
            'Gemini 4 Argon (High)':'gemini-4-argon-high',
            'Gemini 4 Argon (Medium)':'gemini-4-argon-medium',
            'Gemini 4 Argon (Low)':'gemini-4-argon-low',
            'Gemini 4 Hydrogen (High)':'gemini-4-hydrogen-high',
            'Gemini 4 Hydrogen (Medium)':'gemini-4-hydrogen-medium',
            'Gemini 4 Hydrogen (Low)':'gemini-4-hydrogen-low',
        }
        for display,expected in displays.items():
            with self.subTest(display=display):
                self.assertEqual(imp._normalize_antigravity_model(display),expected)
        self.assertEqual(imp._normalize_antigravity_model('Gemini 4.5 Pro (Thinking)'),'gemini-4.5-pro-thinking')
        aliases={
            'gemini-4-neon-tiered':'gemini-4-neon',
            'gemini-4-neon-trial':'gemini-4-neon',
            'gemini-4-carbon-tiered':'gemini-4-carbon',
            'gemini-4-carbon-trial':'gemini-4-carbon',
            'gemini-4-argon-tiered':'gemini-4-argon',
            'gemini-4-hydrogen-trial':'gemini-4-hydrogen',
        }
        for alias,expected in aliases.items():
            with self.subTest(alias=alias):
                self.assertEqual(imp._normalize_antigravity_model(alias),expected)
        self.assertEqual(imp._normalize_antigravity_model('gemini-4-neon-high'),'gemini-4-neon-high')
        self.assertIsNone(imp._normalize_antigravity_model(None))
        self.assertIsNone(imp._normalize_antigravity_model('   '))
        self.assertIsNone(imp._normalize_antigravity_model(3))


if __name__=='__main__':unittest.main()
