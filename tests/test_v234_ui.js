// v234 → v236 per-card MOVE light: blink ONLY on ✅ எடு (market + sector + stock agree) · CE green · PE red · no light on ⏳/❌ · MCX after 15:30 · exit after stop
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8");
const js=html.split("<script>").slice(1).map(x=>x.split("</script>")[0]).join("\n");
const a=js.indexOf("const RM_SEEN={};"), b=js.indexOf("function riserHTML(");
const ctx=vm.createContext({Date,n2:String,Map,esc:x=>String(x),RS_MCX:["CRUDEOIL"]}); vm.runInContext(js.slice(a,b),ctx);
const run=s=>vm.runInContext(s,ctx);
run(`M=rmLive([{id:"W|1",token:"1",side:"CE",state:"STRONG",chg3m:9,ltp:300,jackpot:true},{id:"W|2",token:"2",side:"PE",state:"RISING",chg3m:4.2,ltp:50},{id:"W|3",token:"3",side:"CE",symbol:"CRUDEOIL",state:"RISING",chg3m:5,ltp:9}])`);
let r=run(`rmMove({id:"W|1",side:"CE"},M,{v:"TAKE",jack:true,sn:"Auto",S:{pct:0.8}})`); assert.ok(r.cls.includes("rmove")&&r.cls.includes("jk")&&r.html.includes("JACKPOT MOVE")&&r.html.includes("Auto +0.80%"));
r=run(`rmMove({id:"W|2",side:"PE"},M,{v:"TAKE",sn:"Bank",S:{pct:-0.9}})`); assert.ok(r.cls.includes("rmove")&&r.cls.includes("dn")&&r.html.includes("CRASH MOVE"));   // PE + sector crashing → red
r=run(`rmMove({id:"W|2",side:"PE"},M,{v:"WAIT",why:"sector flat"})`); assert.equal(r.cls,""); assert.ok(r.html.includes("light இல்லை")&&r.html.includes("sector flat"));
r=run(`rmMove({id:"W|2",side:"PE"},M,{v:"NO",why:"market எதிர்"})`); assert.equal(r.cls,"");
r=run(`rmMove({id:"W|2",side:"PE"},M,null)`); assert.equal(r.cls,"");                                  // no AI check → no light
r=run(`rmMove({id:"W|1",side:"CE"},rmLive([]),null)`); assert.equal(r.cls,""); assert.ok(r.html.includes("exit"));
r=run(`rmMove({id:"W|9",token:"1",side:"CE"},M,{v:"TAKE"})`); assert.ok(r.cls.includes("rmove"));   // matched by token
const before=run(`istHM()<"15:30"`);
r=run(`rmMove({id:"W|3",side:"CE",symbol:"CRUDEOIL"},M,{v:"TAKE"})`); assert.equal(r.cls.includes("rmove"),!before);   // MCX light only after 15:30
assert.ok(html.includes("@keyframes rmvd{")&&html.includes("function rnMoves(v,RMT)")&&html.includes("mcxOn=istHM()>=\"15:30\""));
console.log("v236 move-light UI passed.");
