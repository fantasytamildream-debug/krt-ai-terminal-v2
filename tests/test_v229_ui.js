// Offline end-to-end rendering against the analysis functions and handlers in server.py.
const fs=require("node:fs"), vm=require("node:vm"), cp=require("node:child_process"), assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8"), js=html.split("<script>")[1].split("</script>")[0];
new vm.Script(js);
const fixtures=JSON.parse(cp.execFileSync("python",["-c",[
  "import sys;sys.path.insert(0,'tests')",
  "from test_v229 import Tabs,pd,json",
  "t=Tabs();t.setUp()",
  "try:",
  " f={s:t.req(s)[1] for s in ('/api/fnoadv','/api/fnoadv?sym=DEMO','/api/intel?list=1','/api/intel?sym=DEMO','/api/intel?sym=NIFTY')}",
  " t.e['now_ist']=lambda:pd.Timestamp('2026-12-22 16:00')",
  " t.e['fa_build']()",
  " f['/api/fnoadv?build=1']=t.req('/api/fnoadv')[1]",
  " print(json.dumps(f,allow_nan=False))",
  "finally:t.doCleanups()"
].join("\n")],{encoding:"utf8",maxBuffer:4e6}));
const ids=Array.from(html.split('<nav class="tabs"')[1].split('</nav>')[0].matchAll(/data-p="([^"]+)"/g),m=>m[1]);
const btns=ids.map(p=>({dataset:{p},setAttribute(k,v){this[k]=v},click(){this.onclick()}}));
const panes=ids.map(id=>({id:"p-"+id,innerHTML:"",hidden:true})), els=Object.fromEntries(panes.map(el=>[el.id,el]));
els.intelM={innerHTML:""};els.intDL={};els.faSym={};
const $=id=>els[id]||null, click=p=>btns.find(b=>b.dataset.p===p).click();
const deferred=[];
const ctx=vm.createContext({console,Date,window:{innerWidth:1400},AbortController,document:{querySelectorAll:q=>q==="#tabs button"?btns:panes},
    $,goTab:click,subTabs(){},paperShow(){els.paper=true},TABPAR:{},n2:String,esc:x=>String(x??""),pc:String,big:String,
    fetch:async url=>{assert.ok(fixtures[url],url);return {json:async()=>fixtures[url]}},
    setTimeout:f=>deferred.push(f.name),setInterval(){},clearTimeout(){},clearInterval(){}});
const run=s=>vm.runInContext(s,ctx);
function part(a,b){const start=js.indexOf(a),end=js.indexOf(b,start+1);assert.ok(end>start&&start>=0);run(js.slice(start,end))}
part('document.querySelectorAll("#tabs button").forEach(b=>b.onclick=','(()=>{ const nav=document.getElementById("tabs")');
part("let FAS=null", 'setTimeout(()=>{ const b=document.querySelector(\'#tabs button[data-p="agent"]\')');
run(js.slice(js.indexOf("const INT={sym:")));
(async()=>{
  click("fa");
  await new Promise(setImmediate);
  assert.match(els["p-fa"].innerHTML,/15:45/);
  await run("faOpen('demo')");
  const detail=els["p-fa"].innerHTML;
  for(const word of ["DEMO","KRT AI INTELLIGENCE","faLC","Multi-timeframe"]) assert.ok(detail.includes(word),word);
  assert.ok(deferred.includes("faDraw"));
  run("intelOpen('DEMO')");
  await new Promise(setImmediate);
  assert.equal(els["p-ki"].hidden,false);
  for(const word of ["DEMO","VOLUME PROFILE","BACKTEST","<svg"]) assert.ok(els.intelM.innerHTML.includes(word),word+" "+els.intelM.innerHTML.slice(-170));
  run("intelClose()");
  await new Promise(setImmediate);
  assert.ok(els.intelM.innerHTML.includes('id="intQ"'));
  assert.match(els.intDL.innerHTML,/DEMO/);
  run("intelOpen('NIFTY')");
  await new Promise(setImmediate);
  assert.equal(run("INT.R.header.symbol"),"NIFTY");
  click("fa");
  await new Promise(setImmediate);
  await run("faLoad(1)");
  assert.ok(els["p-fa"].innerHTML.includes("Strategy backtest"));
  run("FAQ='bt';faRe()");
  assert.ok(els["p-fa"].innerHTML.includes("MFE / MAE"));
  click("pt");
  assert.ok(els.paper);
  assert.deepEqual(panes.filter(p=>!p.hidden).map(p=>p.id),["p-pt"]);
  console.log("v229 UI OK. Original tabs, single-stock chart callback, rebuild, backtest, cross-link, Intelligence charts, new search, Paper.");
})().catch(e=>{console.error(e);process.exitCode=1});
