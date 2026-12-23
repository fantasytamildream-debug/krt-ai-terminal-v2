// v237 per-card MOVE light: premium climbing + answer not ❌ + side matches NIFTY direction → CE green / PE red · ❌ or against → none · MCX after 15:30
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8");
const js=html.split("<script>").slice(1).map(x=>x.split("</script>")[0]).join("\n");
const a=js.indexOf("const RM_SEEN={};"), b=js.indexOf("function riserHTML(");
const ctx=vm.createContext({Date,n2:String,Map,esc:x=>String(x),RS_MCX:["CRUDEOIL"],LAST_S:{riser:{ctx:{nifty:-0.57,n15:-0.31}}}}); vm.runInContext(js.slice(a,b),ctx);
const run=s=>vm.runInContext(s,ctx);
assert.equal(run("niftyDir().dir"),"DOWN");
run(`M=rmLive([{id:"W|1",token:"1",side:"CE",state:"STRONG",chg3m:9,ltp:300,jackpot:true},{id:"W|2",token:"2",side:"PE",state:"RISING",chg3m:4.2,ltp:50},{id:"W|3",token:"3",side:"CE",symbol:"CRUDEOIL",state:"RISING",chg3m:5,ltp:9}])`);
let r=run(`rmMove({id:"W|2",side:"PE",symbol:"ASTRAL"},M,{v:"WAIT",sn:"Metal",S:{pct:-0.9}})`); assert.ok(r.cls.includes("rmove")&&r.cls.includes("dn")&&r.html.includes("ASTRAL CRASH ALERT"));   // PE climbing → red crash alert
r=run(`rmMove({id:"W|2",side:"PE"},M,{v:"NO",why:"sector எதிர்"})`); assert.equal(r.cls,""); assert.ok(r.html.includes("sector எதிர்"));   // ❌ → none
r=run(`rmMove({id:"W|1",side:"CE"},M,{v:"WAIT"})`); assert.ok(r.cls.includes("rmove")&&!r.cls.includes("dn")&&r.html.includes("JACKPOT MOVE"));   // v238: CE climbing → green jackpot (old style)
run(`LAST_S.riser.ctx={nifty:0.6,n15:0.3}`); assert.equal(run("niftyDir().dir"),"UP");
r=run(`rmMove({id:"W|1",side:"CE"},M,{v:"TAKE",jack:true})`); assert.ok(r.cls.includes("rmove")&&r.cls.includes("jk")&&r.html.includes("JACKPOT MOVE"));
r=run(`rmMove({id:"W|1",side:"CE"},rmLive([]),null)`); assert.equal(r.cls,""); assert.ok(r.html.includes("exit"));
const before=run(`istHM()<"15:30"`);
r=run(`rmMove({id:"W|3",side:"CE",symbol:"CRUDEOIL"},M,{v:"TAKE"})`); assert.equal(r.cls.includes("rmove"),!before);
assert.ok(html.includes("@keyframes rmvd{")&&html.includes("function rnLocal(v)")&&html.includes("NIFTY FALLING")&&html.includes("mcxOn=istHM()>=\"15:30\""));
console.log("v238 move-light UI passed.");
