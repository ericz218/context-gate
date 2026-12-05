import subprocess
import tempfile
import unittest

from console import quota_ui


PLATFORMS = ['codex', 'claude', 'agy-a', 'agy-b', 'agy-c', 'agy-d', 'devin', 'kiro']


class QuotaUIVisibilityTests(unittest.TestCase):
    def run_js(self, source):
        result = subprocess.run(['node'], input=source, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def check_js(self, source):
        with tempfile.NamedTemporaryFile('w', suffix='.js', encoding='utf-8') as handle:
            handle.write(source)
            handle.flush()
            result = subprocess.run(['node', '--check', handle.name], text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_syntax_html_css_translations_and_slice_anchors(self):
        self.check_js(quota_ui.JS)
        for ident in ('quota-empty-linked', 'quota-unlinked-bar', 'quota-toggle-unlinked', 'quota-unlinked-grid'):
            self.assertIn('id="' + ident + '"', quota_ui.HTML)
        self.assertIn('aria-controls="quota-unlinked-grid"', quota_ui.HTML)
        self.assertNotIn('quota-seg', quota_ui.HTML)
        self.assertIn(
            '.quota-unlinked-bar[hidden],.quota-unlinked-grid[hidden],#quota-empty-linked[hidden]{display:none}',
            quota_ui.CSS,
        )
        for key, value in {
            '显示未链接平台': 'Show unlinked platforms',
            '收起未链接平台': 'Hide unlinked platforms',
            '未链接 / 无数据': 'Unlinked / No data',
            '暂无已链接且获取到具体额度的平台': 'No linked platforms with quota figures yet',
            '月度额度': 'Monthly quota',
            '未获取到具体额度数字': 'No quota figures available',
            '原因：': 'Reason: ',
        }.items():
            self.assertEqual(quota_ui.EN.get(key), value)
        notify = quota_ui.JS[quota_ui.JS.index('function quotaNotify('):quota_ui.JS.index('async function loadQuota(){')]
        self.assertNotIn('quotaHasNumbers', notify)
        self.assertNotIn('quotaIsLinked', notify)
        self.assertNotIn('QUOTA_NAMES', notify)
        self.assertIn('quotaWindowUsage(w.usage,d.usage_sync)', quota_ui.JS)

    def test_visibility_classifiers_cover_all_platforms(self):
        start = quota_ui.JS.index('function quotaHasNumbers(')
        end = quota_ui.JS.index('let quotaShowUnlinked', start)
        helpers = quota_ui.JS[start:end]
        self.run_js(r"""const assert=require('node:assert/strict');const T=s=>s;
""" + helpers + r"""
const platforms=['codex','claude','agy-a','agy-b','agy-c','agy-d','devin','kiro'];
for(const p of platforms){
 for(const status of ['unlinked','error','not_checked']){
  assert.equal(quotaIsLinked({status,windows:[{remaining:42.5}]}),false,p+':'+status);
 }
 assert.equal(quotaIsLinked({status:'ok',linked:false,windows:[{remaining:42.5}]}),false,p+':linked=false');
 assert.equal(quotaIsLinked({status:'ok',windows:[]}),false,p+':empty');
 assert.equal(quotaIsLinked({status:'ok',windows:[{remaining:null}]}),false,p+':null');
 assert.equal(quotaIsLinked({status:'ok',windows:[{remaining:'NaN'}]}),false,p+':NaN');
 assert.equal(quotaIsLinked({status:'ok',windows:[{remaining:''}]}),false,p+':empty string');
 assert.equal(quotaIsLinked({status:'ok',windows:[{remaining:true}]}),false,p+':boolean');
 assert.equal(quotaIsLinked({status:'ok',windows:[{remaining:0}]}),true,p+':zero is a number');
 assert.equal(quotaIsLinked({status:'ok',windows:[{remaining:42.5}]}),true,p+':float');
 assert.equal(quotaIsLinked({status:'ok',windows:[{remaining:'42.5'}]}),true,p+':numeric string');
 assert.equal(quotaHasNumbers({windows:[{remaining:null},{remaining:'7'}]}),true,p+':any valid window');
}
assert.equal(quotaUnlinkedReason({unlinked_reason:'custom reason',error:'backend error',status:'error'}),'custom reason');
assert.equal(quotaUnlinkedReason({error:'backend error',status:'error'}),'backend error');
assert.equal(quotaUnlinkedReason({status:'not_checked'}),'尚未检查');
assert.equal(quotaUnlinkedReason({status:'error'}),'未获取到具体额度数字');
assert.equal(quotaUnlinkedReason(null),'未获取到具体额度数字');
""")

    def test_dom_rendering_toggle_migration_monthly_windows_and_login_scope(self):
        start = quota_ui.JS.index('const QUOTA_NAMES=')
        end = quota_ui.JS.index('async function loadQuotaLog(){', start)
        fragment = quota_ui.JS[start:end]
        harness = r"""const assert=require('node:assert/strict');
let quotaBusy=false,quotaPrefs=null;const quotaAlertSeen={};
const quotaIntervals=[[5,'每5秒检查'],[15,'15秒'],[30,'30秒'],[60,'1分钟'],[180,'3分钟'],[300,'5分钟'],[600,'10分钟'],[1800,'30分钟']];
const T=s=>s;
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
function quotaStamp(v){return v?String(v):T('未知');}
function quotaWindowUsage(){return '';}
function quotaCheckStatus(s){return s.error||(s.refreshing?'检查中…':'');}
function quotaSyncSummary(){return '';}
function quotaStopDetail(){return '';}
function quotaProtectionDetail(){return '';}
const stored={};
const sessionStorage={getItem:k=>stored[k]??null,setItem:(k,v)=>stored[k]=v};
const window={};
const byId=new Map();
function registerTree(el){if(el.id)byId.set(el.id,el);for(const child of el.children)registerTree(child);}
function matches(el,sel){
 if(sel==='.quota-card')return el.classList.contains('quota-card');
 if(sel==='[data-quota-login]')return el.dataset.quotaLogin!==undefined;
 if(sel==='[data-quota-refresh]')return el.dataset.quotaRefresh!==undefined;
 if(sel.startsWith('.quota-card[data-platform=')){
  const prefix='.quota-card[data-platform="';
  return el.classList.contains('quota-card')&&el.dataset.platform===sel.slice(prefix.length,-2);
 }
 return false;
}
function query(root,sel){
 for(const child of root.children){
  if(matches(child,sel))return child;
  const found=query(child,sel);
  if(found)return found;
 }
 return null;
}
function parseCard(html){
 const platform=(html.match(/data-platform="([^"]*)"/)||[])[1]||'';
 const card=new El('article');
 card.rawHTML=html;
 card.dataset.platform=platform;
 card.classList.add('quota-card');
 card.titleText=(html.match(/<h3>(.*?)<span/)||[])[1]||'';
 const add=(parent,tag,id)=>{const el=new El(tag,id);parent.appendChild(el);return el;};
 add(card,'span','quota-'+platform+'-account');
 add(card,'div','quota-'+platform+'-values');
 add(card,'div','quota-'+platform+'-status');
 add(card,'p','quota-'+platform+'-sync');
 if(html.includes('data-quota-login')){
  const login=add(card,'button');
  login.dataset.quotaLogin='1';
  login.hidden=true;
 }
 const form=add(card,'form');
 form.dataset.quotaForm=platform;
 const refresh=add(form,'button');
 refresh.dataset.quotaRefresh=platform;
 return card;
}
class El{
 constructor(tag,id=''){
  this.tagName=tag.toUpperCase();
  this.id=id;
  this.children=[];
  this.parentElement=null;
  this.hidden=false;
  this.textContent='';
  this.innerHTML='';
  this.dataset={};
  this.attrs={};
  this.listeners={};
  this.disabled=false;
  this.rawHTML='';
  this.titleText='';
  this.classes=new Set();
  this.classList={
   add:(...names)=>names.forEach(name=>this.classes.add(name)),
   remove:(...names)=>names.forEach(name=>this.classes.delete(name)),
   contains:name=>this.classes.has(name),
   toggle:(name,force)=>{
    const wanted=force===undefined?!this.classes.has(name):!!force;
    if(wanted)this.classes.add(name);else this.classes.delete(name);
    return wanted;
   }
  };
 }
 appendChild(child){
  if(child.parentElement){
   const index=child.parentElement.children.indexOf(child);
   if(index>=0)child.parentElement.children.splice(index,1);
  }
  child.parentElement=this;
  this.children.push(child);
  registerTree(child);
  return child;
 }
 insertAdjacentHTML(position,html){
  if(position!=='beforeend')throw new Error('unsupported insertion position');
  this.appendChild(parseCard(html));
 }
 setAttribute(name,value){this.attrs[name]=String(value);}
 getAttribute(name){return this.attrs[name]??null;}
 addEventListener(type,listener){(this.listeners[type]||(this.listeners[type]=[])).push(listener);}
 click(){for(const listener of this.listeners.click||[])listener({target:this,preventDefault(){}});}
 querySelector(sel){return query(this,sel);}
 closest(sel){let node=this;while(node){if(matches(node,sel))return node;node=node.parentElement;}return null;}
 after(el){
  if(!this.parentElement)return;
  const parent=this.parentElement,index=parent.children.indexOf(this);
  if(el.parentElement){
   const old=el.parentElement.children.indexOf(el);
   if(old>=0)el.parentElement.children.splice(old,1);
  }
  el.parentElement=parent;
  parent.children.splice(index+1,0,el);
  registerTree(el);
 }
}
const root=new El('div','root');
const document={
 getElementById:id=>byId.get(id)||null,
 querySelector:sel=>query(root,sel),
 createElement:tag=>new El(tag),
};
const $=id=>document.getElementById(id);
function mount(id,hidden){
 const el=new El(id==='quota-toggle-unlinked'?'button':'div',id);
 el.hidden=!!hidden;
 root.appendChild(el);
 return el;
}
const grid=mount('quota-grid',false);grid.classList.add('quota-grid');
const empty=mount('quota-empty-linked',true);
const bar=mount('quota-unlinked-bar',true);
const toggle=mount('quota-toggle-unlinked',false);toggle.setAttribute('aria-expanded','false');toggle.textContent='显示未链接平台';
const unlinked=mount('quota-unlinked-grid',true);unlinked.classList.add('quota-grid','quota-unlinked-grid');
mount('quota-note',false);
function reconcile(el,html){if(!el)throw new Error('missing reconcile target');el.innerHTML=html;}
function baseSettings(extra){return Object.assign({enabled:true,interval:30,five_hour_threshold:10,weekly_threshold:8,notify:false,stop_all:false,resume_paused:false},extra||{});}
function okState(p,windows,extra){return Object.assign({status:'ok',checked_at:100,account:p+'@example.com',settings:baseSettings(),alerts:[],windows},extra||{});}
function badState(p,status,extra){return Object.assign({status,checked_at:status==='not_checked'?null:100,account:p+'@example.com',settings:baseSettings(),alerts:[],windows:[]},extra||{});}
let data={usage_sync:{},platforms:{
 codex:okState('codex',[
  {window:'five_hour',bucket:'codex',remaining:42.5,resets_at:100},
  {window:'weekly',bucket:'Team Bucket',remaining:80,resets_at:200},
 ]),
 claude:badState('claude','error',{error:'登录已过期'}),
 'agy-a':badState('agy-a','error',{error:'<script>alert(1)</script>'}),
 'agy-b':badState('agy-b','not_checked'),
 'agy-c':badState('agy-c','ok',{windows:[]}),
 'agy-d':badState('agy-d','ok',{windows:[{window:'five_hour',remaining:'NaN',resets_at:100}]}),
 devin:okState('devin',[
  {window:'monthly',bucket:'Devin Credits',remaining:4,resets_at:300},
  {bucket:'Backup Credits',remaining:90,resets_at:301},
 ],{settings:baseSettings({monthly_threshold:3})}),
 kiro:okState('kiro',[{window:'monthly',bucket:'Kiro Credits',remaining:4,resets_at:400}]),
}};
let centerApi=q=>{
 assert.equal(q,'quota');
 return Promise.resolve(data);
};
"""
        script = harness + fragment + r"""
$('quota-toggle-unlinked').addEventListener('click',quotaToggleUnlinked);
(async()=>{
 await loadQuota();
 const cardOf=p=>$('quota-'+p+'-values').closest('.quota-card');
 for(const p of ['codex','devin','kiro']){
  assert.equal(cardOf(p).parentElement,grid,p+' linked parent');
  assert.equal(cardOf(p).classList.contains('quota-card-unlinked'),false,p+' linked class');
 }
 for(const p of ['claude','agy-a','agy-b','agy-c','agy-d']){
  assert.equal(cardOf(p).parentElement,unlinked,p+' unlinked parent');
  assert.equal(cardOf(p).classList.contains('quota-card-unlinked'),true,p+' unlinked class');
 }
 assert.equal(bar.hidden,false,'unlinked bar visible');
 assert.equal(unlinked.hidden,true,'unlinked grid collapsed');
 assert.equal(toggle.getAttribute('aria-expanded'),'false');
 assert.equal(toggle.textContent,'显示未链接平台 (5)');
 assert.equal(empty.hidden,true,'linked empty message hidden');
 assert.equal(cardOf('agy-a').titleText,'agy-A');
 assert.equal(cardOf('agy-b').titleText,'agy-B');
 assert.equal(cardOf('agy-c').titleText,'agy-C');
 assert.equal(cardOf('agy-d').titleText,'agy-D');
 const agyAHtml=$('quota-agy-a-values').innerHTML;
 assert(agyAHtml.includes('未链接 / 无数据'));
 assert(agyAHtml.includes('&lt;script&gt;alert(1)&lt;/script&gt;'));
 assert(!agyAHtml.includes('<script>'));
 const codexHtml=$('quota-codex-values').innerHTML;
 assert(codexHtml.includes('42.5%'));
 assert(codexHtml.includes('Team Bucket'));
 assert(!codexHtml.includes(' · codex'),'codex bucket equal to the platform is not repeated');
 const devinHtml=$('quota-devin-values').innerHTML;
 assert(devinHtml.includes('月度额度'));
 assert(devinHtml.includes('Devin Credits'));
 assert(devinHtml.includes('Backup Credits'));
 assert(!devinHtml.includes('5小时'),'monthly platforms do not get five-hour placeholders');
 assert(!devinHtml.includes('quota-low'),'monthly_threshold overrides weekly fallback');
 const kiroHtml=$('quota-kiro-values').innerHTML;
 assert(kiroHtml.includes('月度额度'));
 assert(kiroHtml.includes('Kiro Credits'));
 assert(kiroHtml.includes('quota-low'),'monthly falls back to weekly_threshold');
 const login=cardOf('claude').querySelector('[data-quota-login]');
 assert(login,'Claude login button exists');
 assert.equal(login.hidden,false,'Claude login button remains visible after later platforms render');
 assert.equal(cardOf('devin').querySelector('[data-quota-login]'),null);
 toggle.click();
 assert.equal(toggle.getAttribute('aria-expanded'),'true');
 assert.equal(unlinked.hidden,false);
 assert.equal(toggle.textContent,'收起未链接平台 (5)');
 toggle.click();
 assert.equal(toggle.getAttribute('aria-expanded'),'false');
 assert.equal(unlinked.hidden,true);
 assert.equal(toggle.textContent,'显示未链接平台 (5)');
 const agyCard=cardOf('agy-a');
 data.platforms['agy-a']=okState('agy-a',[
  {window:'five_hour',bucket:'Gemini Models',remaining:66.6,resets_at:500},
  {window:'weekly',bucket:'Claude and GPT models',remaining:77.7,resets_at:600},
 ]);
 await loadQuota();
 assert.equal(cardOf('agy-a'),agyCard,'upgrading moves the same DOM card');
 assert.equal(agyCard.parentElement,grid);
 assert.equal(agyCard.classList.contains('quota-card-unlinked'),false);
 const agyUpgradeHtml=$('quota-agy-a-values').innerHTML;
 assert(agyUpgradeHtml.includes('Gemini Models'));
 assert(agyUpgradeHtml.includes('Claude and GPT models'));
 assert(agyUpgradeHtml.includes('66.6%'));
 const codexCard=cardOf('codex');
 data.platforms.codex={status:'error',linked:false,checked_at:100,account:'codex@example.com',settings:baseSettings(),alerts:[],windows:[{window:'five_hour',bucket:'codex',remaining:20,resets_at:100}],error:'读取失败'};
 await loadQuota();
 assert.equal(cardOf('codex'),codexCard,'downgrading moves the same DOM card');
 assert.equal(codexCard.parentElement,unlinked);
 assert.equal(codexCard.classList.contains('quota-card-unlinked'),true);
 assert($('quota-codex-values').innerHTML.includes('读取失败'));
 for(const p of Object.keys(data.platforms)){
  data.platforms[p]=okState(p,[{window:'five_hour',bucket:p,remaining:50,resets_at:100}]);
 }
 await loadQuota();
 assert.equal(bar.hidden,true,'bar hides when nothing is unlinked');
 assert.equal(unlinked.hidden,true,'unlinked grid hides when nothing is unlinked');
 assert.equal(toggle.getAttribute('aria-expanded'),'false');
 assert.equal(toggle.textContent,'显示未链接平台 (0)');
 assert.equal(empty.hidden,true);
 for(const p of Object.keys(data.platforms))assert.equal(cardOf(p).parentElement,grid);
 for(const p of Object.keys(data.platforms)){
  data.platforms[p]={status:'error',linked:false,checked_at:100,account:p+'@example.com',settings:baseSettings(),alerts:[],windows:[],error:'offline '+p};
 }
 await loadQuota();
 assert.equal(empty.hidden,false,'empty linked message appears');
 assert.equal(bar.hidden,false,'bar remains available when every platform is unlinked');
 assert.equal(toggle.textContent,'显示未链接平台 (8)');
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
        self.run_js(script)

    def test_notify_monthly_threshold_fallback_and_no_five_hour_fallback(self):
        code = quota_ui.JS[quota_ui.JS.index('function quotaNotify('):quota_ui.JS.index('async function loadQuota(){')]
        self.run_js(r"""const assert=require('node:assert/strict'),quotaAlertSeen={},stored={};let sent=0;
const localStorage={getItem:k=>stored[k]??null,setItem:(k,v)=>stored[k]=v},window={Notification:true},T=s=>s;
function Notification(){sent++;}Notification.permission='granted';
""" + code + r"""
const monthly={status:'ok',checked_at:1,account:'monthly-a',settings:{notify:true,weekly_threshold:8},alerts:['monthly'],windows:[{window:'monthly',remaining:4,resets_at:100}]};
quotaNotify('devin',monthly);
assert.equal(sent,1,'monthly falls back to weekly_threshold');
quotaNotify('devin',{...monthly,account:'monthly-b',settings:{notify:true,weekly_threshold:1,monthly_threshold:3}});
assert.equal(sent,1,'monthly_threshold wins over weekly_threshold');
quotaNotify('codex',{status:'ok',checked_at:1,account:'five-a',settings:{notify:true},alerts:['five_hour'],windows:[{window:'five_hour',remaining:4,resets_at:100}]});
assert.equal(sent,1,'five_hour never falls back to weekly_threshold');
""")


if __name__ == '__main__':
    unittest.main()
