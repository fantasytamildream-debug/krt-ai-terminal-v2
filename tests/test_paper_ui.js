// Reproduce a populated Calls tab with missing or restored data in other modules.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const page=fs.readFileSync("web/index.html","utf8"), js=page.split("<script>")[1].split("</script>")[0];
new vm.Script(js);
assert.ok(page.includes('<div id="spiderBox"><div class="rn226">') && js.includes('${riseNowBar(S)}<div class="rn-jack">'));
assert.ok(!page.includes('href="#risingTop"') && page.includes('if(b.dataset.p==="pt") paperShow()'));
assert.ok(!js.includes('$("p-pt").innerHTML'));
assert.ok(js.includes('setInterval(()=>paperFetch(),5000)'));
const date="2026-12-22";
const pick={date,time:"12:22",id:"n1",kind:"PICK",symbol:"NIFTY",side:"PE",strike:25400,lot:65,lots:2,entry:51,sl:35.7,
  ltp:55,targets:[74.1,112.55,143.3],hits:[],status:"OPEN",pnl_lot:260,quote_age:6,paper_tick:date+" 12:23:19"};
const rows=[pick,{...pick,id:"c1",symbol:"CUB",strike:190,quote_age:58},
 {...pick,id:"m1",symbol:"M&M",strike:3450,side:"CE",status:"MANUAL EXIT",pnl_lot:-100},
 {...pick,id:"x1",symbol:"CANCELTEST",status:"CANCELLED"},{...pick,id:"x2",symbol:"VOIDTEST",status:"VOID"}];
let book={ok:true,time:"12:23:25",date,rows}, gets=0,fail=false;
const node=()=>({innerHTML:"",textContent:"",querySelector:()=>null,hidden:false});
const nodes={paperAccount:node(),paperHigh:node(),paperState:node(),"p-pt":node()};
let opened="",posts=0;
const ctx=vm.createContext({$,Date,AbortController,clearTimeout,setTimeout,setInterval(){},window:{},
  document:{hidden:false,activeElement:null,addEventListener(){}},localStorage:{getItem:()=>null},
  LAST_S:null, fetch:async url=>{assert.equal(url,"/api/paper-book");gets++; if(fail)throw Error("busy");return {ok:true,json:async()=>book}},
  CALLMAP:new Map([["n1",pick]]),OCCAP:null, goTab:p=>opened=p,post:async()=>{posts++},YSET:new Set(),
  hpHTML:()=>{throw Error("unrelated high profit widget")},console:{error(){}},pick});
function $(k){return nodes[k]}
const run=code=>vm.runInContext(code,ctx);
const span=(a,b)=>{const i=js.indexOf(a),j=js.indexOf(b,i);assert.ok(i>=0&&j>i,a);run(js.slice(i,j))};
for(const s of ["function esc(","const n2 =","const OPEN_ST=","function SX(","function chartBtn("]){
  run(js.split("\n").find(r=>r.startsWith(s)));
}
span("function oldScan(","function scanProgress(");
assert.equal(run('oldScan({market_open:true,now:"2026-12-22",full:{session:"2026-12-22"},full_error:"rescan failed"})'),false);
assert.equal(run('oldScan({market_open:true,now:"2026-12-22",full:{session:"2026-12-21"}})'),true);
span("function simpleTbl(","function newsHTML(");
span("function pinkOf(","function modOf(");
span("function capGet(","function healthModHTML(");
span("function paperOpt(","const AIC=");
span("function rnPaperCard(","function rnReviewCard(");
(async()=>{
  run("paperShow()");
  await new Promise(resolve=>setImmediate(resolve));
  const html=nodes.paperAccount.innerHTML;
  for(const part of ["NIFTY 25400 PE","M&amp;M 3450 CE","CUB 190 PE","Open positions (2)","Trade history (1)","₹1,040","12:23:19","Last price","paperExit(this.dataset.id)"])
    assert.ok(html.includes(part),part);
  assert.ok(!html.includes("CANCELTEST")&&!html.includes("VOIDTEST"));
  run('LAST_S={market_open:true,now:"2026-12-22",full:{restored:true,tracking:{today:[]}}};paperShow()');
  assert.ok(nodes.paperAccount.innerHTML.includes("NIFTY 25400 PE"));
  run('LAST_S.full={session:"2026-12-22"};paperHigh(LAST_S)');
  assert.ok(nodes.paperHigh.innerHTML.includes("unrelated high profit widget"));
  fail=true; await run("paperFetch(true)");
  assert.ok(nodes.paperState.textContent.includes("retry"));
  assert.ok(nodes.paperAccount.innerHTML.includes("Open positions (2)"));
  fail=false; book={...book,rows:[{...pick,status:"SL HIT",exit:34,pnl_lot:-1105}]};
  await run("paperFetch(true)");
  assert.ok(nodes.paperAccount.innerHTML.includes("Open positions (0)"));
  assert.ok(nodes.paperAccount.innerHTML.includes("SL HIT"));
  run("paperFromCall('n1')");
  assert.equal(opened,"pt");assert.equal(posts,0);
  const button=run("rnPaperCard({...pick,name:'X&Y',reason:'PAPER',token:'532'})");
  assert.ok(button.includes("data-pick=")&&button.includes("X&amp;Y"));
  assert.ok(!run("rnPaperCard({...pick,name:'a',reason:'Risk > ₹2,500',token:'532'})").includes("data-pick="));
  const before=gets; nodes["p-pt"].hidden=true;
  await run("paperFetch()");
  assert.equal(gets,before);
  run('PAPER_BOOK=null;LAST_S={full:{tracking:{today:[pick]}}};paperRender(LAST_S)');
  assert.ok(nodes.paperAccount.innerHTML.includes("NIFTY 25400 PE"));
  assert.ok(nodes.paperAccount.innerHTML.includes("snapshot"));
  console.log("Paper UI passed: independent tab, restored scan, stale state, failed fetch, exits, multi-lot P/L, no duplicate pick, snapshot fallback");
})().catch(e=>{console.error(e);process.exitCode=1});
