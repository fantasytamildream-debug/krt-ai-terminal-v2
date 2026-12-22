// Run from the project root with node tests/test_v227_ui.js
const fs = require("node:fs"), vm = require("node:vm"), assert = require("node:assert/strict");
const page = fs.readFileSync("web/index.html","utf8");
const js = page.split("<script>")[1].split("</script>")[0];
new vm.Script(js);
const summary={time:"2026-12-22 11:03",sample:127,counts:{TRIAL:1,ACTIVE:1,ROLLBACK:1},skipped:2,estimated:0};
const data={time:"11:03:17",age:3,checked:true,active:true,info:{stamp:"11:03:14",requested:48,received:45},
   adapt:{clock:"11:03:14",guard:"2 SL",summary,paper:[{name:"Gamma <x>",symbol:"ABC",side:"PE",strike:305,time:"11:02",ltp:42,reason:"Monitor"},
    {symbol:"DEF",name:"Top Movers",reason:"PAPER",side:"CE",strike:300,time:"11:01",ltp:12,entry:12,sl:10,targets:[15],pref:1,label:"CE"}]}};
const ctx=vm.createContext({data,summary,SPS:{}, Date, n2:String,SX:(label,fn)=>fn(),esc:x=>String(x).replaceAll("<","&lt;"),
  localStorage:{getItem:()=>null},setTimeout(){},setInterval(){},document:{addEventListener(){}}, $:()=>null});
const run=s=>vm.runInContext(s,ctx);
run(js.slice(js.indexOf("let RNF="),js.indexOf("/* v189 🚀🎰 RISING JACKPOT")));
run("RN_DATA=data;RN_TIME=Date.now()");
const html=run("rnContent({})");
// v230 (old style): the Watch paper / Strategy review / Paper bell panel is no longer in Rising NOW
for(const text of ["WATCH PAPER","Paper bell","Paper tracking ON"]) assert.ok(!html.includes(text),"v230 removed: "+text);
assert.ok(!html.includes("<x>"));
// the panel code itself still works (kept for later use)
const panel=run("RN_PANEL='paper';rnAdaptive(RN_DATA)");
for(const text of ["2 SL","PAPER · 2","Ref ₹12","SL ₹10"]) assert.ok(panel.includes(text),text);
const stats={n:24,wins:12,net:100,avg:4.17,win:50,dd:75};
ctx.rows=["TRIAL","ACTIVE","ROLLBACK","REVIEW","LEARNING"].map(mode=>({mode,name:"Strategy "+mode,stats,shadow:3,
 label:"PE",recent:150,progress:{base:stats,pick:stats},holdout:{base:stats,pick:stats},since:"2026-12-15 10:00"}));
const review=run("RN_PANEL='review';RN_REPORT={rows,summary};rnAdaptive(RN_DATA)");
for(const text of ["Strategy TRIAL","Strategy ACTIVE","Forward paper","History test","Strategy ROLLBACK","Strategy LEARNING","Max drawdown ₹75"]) assert.ok(review.includes(text),text);
assert.ok(!run("RN_TIME=1;rnContent({})").includes("Strategy ACTIVE"));   // never in Rising NOW now
assert.ok(!run("rnAdaptive({adapt:{clock:'11:04',summary:{time:'later'}}})").includes("Strategy ACTIVE"));
console.log("v227 UI passed: after-loss observation feed, guard, escaping, test states, history freshness and stale quote suppression");
