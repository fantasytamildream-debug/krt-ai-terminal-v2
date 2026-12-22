// Offline rendering and alert deduplication with no network or storage.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const js=fs.readFileSync("web/index.html","utf8").split("<script>")[1].split("</script>")[0];
new vm.Script(js);
const row={symbol:"GOLD",token:"g1",exch:"MCX",side:"CE",strike:100,ltp:10,chg3m:4,preview:true};
const data={age:3,checked:true,active:false,info:{warm:{queued:90,ready:2},charts:3},
  events:[{kind:"CRASH",id:"e1",symbol:"TEST<x>",pct:-3,drop:-1.5,stamp:"13:20:35"}],
  live:[row],mcx:{open:true,watch:[row],charts:[{symbol:"GOLD",at:"17:00",checks:{ORDERFLOW:"READY"},
    mannan:{AVWAP:"SCANNED",RV:"ERROR"},trend:{ok:false,side:"CE",why:["Volume"]}}],
    compare:{all:{n:3,wins:1,gross:-50},filtered:{n:1,wins:1,gross:70}}}};
const sound=[];
const ctx=vm.createContext({data,Date,SPS:{},SX:(label,f)=>f(),esc:x=>String(x).replaceAll("<","&lt;"),
  n2:String,SPV:{on:true,mode:"all"},soundOn:()=>true,bellSound:()=>sound.push("bell"),spSpeak:s=>sound.push(s),
  localStorage:{getItem:()=>null},setTimeout(){},setInterval(){},document:{hidden:false,addEventListener(){}},$:()=>null});
const run=s=>vm.runInContext(s,ctx);
run(js.slice(js.indexOf("let RNF="),js.indexOf("/* v189 🚀🎰 RISING JACKPOT")));
run("RN_DATA=data; RN_TIME=Date.now(); RNF='ALL'");
const html=run("rnContent({})");
for(const text of ["CRASH · TEST&lt;x>","Daily queued 90"]) assert.ok(html.includes(text),text);
// v233: the MCX · WATCH · premiums box is removed from Rising NOW on request; rnCommodity itself still renders
for(const text of ["MCX · WATCH","§10.4 · CE Volume"]) assert.ok(!html.includes(text),text);
const mcx=run("rnCommodity(data.mcx)");
for(const text of ["MCX · WATCH · 1","2/3 checked","RV","§10.4 · CE Volume","GOLD 100 CE","passed 1/1","₹70"]) assert.ok(mcx.includes(text),text);
assert.equal(run("rnGroup(data).W.length"),1);
assert.equal(run("rnGroup(data).A.length"),0);
assert.ok(!html.includes("TEST<x>"));
run("rnAlert(data);rnAlert(data)");
assert.equal(sound.length,2);
assert.ok(sound[1].includes("CRASH")&&sound[1].includes("GOLD CE"));
run("SPV.mode='silent';data.events[0].id='e2';rnAlert(data)");
run("SPV.mode='all';document.hidden=true;data.events[0].id='e3';rnAlert(data)");
run("document.hidden=false;RN_MARKET_BELL=false;data.events[0].id='e4';rnAlert(data)");
assert.equal(sound.length,2);
const stale=run("RN_TIME=1;rnContent({})");
assert.ok(stale.includes("Feed waiting")&&!stale.includes("GOLD")&&!stale.includes("TEST"));
console.log("v228 UI passed. Evening MCX, diagnostics, comparisons, WATCH dedupe, audio controls, stale suppression.");
