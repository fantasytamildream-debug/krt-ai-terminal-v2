// v239 card light = rating: strong (lots + volume + OI + market + sector) → 🔥 fire · PIIND-like (vol 0.33×, short covering, flat market) → no light
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8");
const js=html.split("<script>").slice(1).map(x=>x.split("</script>")[0]).join("\n");
const a=js.indexOf("const RM_SEEN={};"), b=js.indexOf("function riserHTML(");
const ctx=vm.createContext({Date,n2:String,Map,esc:x=>String(x),RS_MCX:["CRUDEOIL"],LAST_S:{riser:{ctx:{nifty:-0.57,n15:-0.31,n30:-0.4,pct:{ASTRAL:-1.9,PIIND:2.4}}}}});
vm.runInContext(js.slice(a,b),ctx);
const run=s=>vm.runInContext(s,ctx);
// clock-independent: pin the time to 11:00 IST
run(`istHM=()=>"11:00"`);
assert.equal(run("niftyDir().dir"),"DOWN");
run(`M=rmLive([{id:"S",token:"1",side:"PE",symbol:"ASTRAL",state:"STRONG",chg3m:11,ltp:16.7,lots3m:600,lots_x:3.4,vr:2.3,oi:"Short Built Up",from_entry:2},
  {id:"W",token:"2",side:"CE",symbol:"PIIND",state:"STRONG",chg3m:8.8,ltp:24.8,lots3m:46,lots_x:1.1,vr:0.33,oi:"Short Covering · sellers",from_entry:6.7},
  {id:"C",token:"3",side:"CE",symbol:"CRUDEOIL",state:"RISING",chg3m:5,ltp:9}])`);
const strong=run(`jkRate({side:"PE",symbol:"ASTRAL"},M.get("i:S"),{v:"TAKE",sn:"Building",S:{pct:-0.9,up:1,n:8}})`);
assert.ok(strong.q>=8&&strong.tier==="FIRE"&&strong.conf==="HIGH",JSON.stringify(strong));
let r=run(`rmMove({id:"S",side:"PE",symbol:"ASTRAL"},M,{v:"TAKE",sn:"Building",S:{pct:-0.9}})`);
assert.ok(r.cls.includes("rmove")&&r.cls.includes("dn")&&r.cls.includes("fire")&&r.html.includes("ASTRAL CRASH ALERT")&&r.html.includes("firefx")&&r.html.includes("/10"));
const weak=run(`jkRate({side:"CE",symbol:"PIIND"},M.get("i:W"),{v:"WAIT",sn:"Chemicals",S:{pct:0.47,up:3,n:5}})`);
assert.ok(weak.q<5&&weak.tier==="SKIP",JSON.stringify(weak));                                 // the PIIND card that lost money → no light
r=run(`rmMove({id:"W",side:"CE",symbol:"PIIND"},M,{v:"WAIT",sn:"Chemicals",S:{pct:0.47}})`); assert.equal(r.cls,""); assert.ok(r.html.includes("skip"));
r=run(`rmMove({id:"S",side:"PE",symbol:"ASTRAL"},M,{v:"NO",why:"sector எதிர்"})`); assert.equal(r.cls,"");   // ❌ → none
r=run(`rmMove({id:"S",side:"PE"},rmLive([]),null)`); assert.equal(r.cls,""); assert.ok(r.html.includes("exit"));
r=run(`rmMove({id:"C",side:"CE",symbol:"CRUDEOIL"},M,{v:"TAKE"})`); assert.equal(r.cls,"");                 // MCX before 15:30 → none
// slow grind: 0.45 % off the day's low, 15m +0.10, 30m +0.20 → UP
run(`LAST_S.riser.ctx={nifty:-0.11,n15:0.10,n30:0.20,nfx:{off_lo:0.46,off_hi:-0.12,ltp:25440,lo:25320,hi:25470}}`); assert.equal(run("niftyDir().dir"),"UP");
assert.ok(html.includes("@keyframes rmvf{")&&html.includes("function rnLiveCard(r,V,J)")&&html.includes("bestCard(rnLiveCard(r,V,J))"));
console.log("v239 rating + light UI passed.", strong.q, weak.q);
