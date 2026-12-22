// v234 per-card MOVE light: blink while the contract is in the riser LIVE list, jackpot gold edge, no blink on ❌, "exit" after it stops
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8");
const js=html.split("<script>").slice(1).map(x=>x.split("</script>")[0]).join("\n");
const a=js.indexOf("const RM_SEEN={};"), b=js.indexOf("function riserHTML(");
const ctx=vm.createContext({Date,n2:String,Map}); vm.runInContext(js.slice(a,b),ctx);
const run=s=>vm.runInContext(s,ctx);
run(`M=rmLive([{id:"W|1",token:"1",side:"CE",state:"STRONG",chg3m:9,ltp:300,jackpot:true},{id:"W|2",token:"2",side:"PE",state:"RISING",chg3m:4.2,ltp:50}])`);
let r=run(`rmMove({id:"W|1",side:"CE"},M,{v:"TAKE",jack:true})`); assert.ok(r.cls.includes("rmove")&&r.cls.includes("jk")&&r.html.includes("JACKPOT MOVE"));
r=run(`rmMove({id:"W|2",side:"PE"},M,{v:"WAIT"})`); assert.ok(r.cls.includes("rmove")&&!r.cls.includes("jk")&&r.html.includes("MOVING"));
r=run(`rmMove({id:"W|2",side:"PE"},M,{v:"NO"})`); assert.equal(r.cls,""); assert.ok(r.html.includes("புது entry ❌"));
r=run(`rmMove({id:"W|1",side:"CE"},rmLive([]),null)`); assert.equal(r.cls,""); assert.ok(r.html.includes("exit"));
r=run(`rmMove({id:"W|9",token:"2",side:"PE"},M,null)`); assert.ok(r.cls.includes("rmove"));           // matched by token (top Rising NOW cards)
assert.ok(html.includes("@keyframes rmv{")&&html.includes("rmMove(r,RMT,null)")&&html.includes("rmMove(a,RMM,V_)"));
console.log("v234 UI passed. Move light on, jackpot edge, no blink on ❌, exit after stop, token match.");
