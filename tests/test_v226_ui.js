// Offline UI test. Run with node tests/test_v226_ui.js
const fs=require("node:fs"), vm=require("node:vm"), assert=require("node:assert/strict");
const page=fs.readFileSync("web/index.html","utf8");
const js=page.split("<script>")[1].split("</script>")[0];
new vm.Script(js);
const box={innerHTML:""};
const saved={};
const ctx=vm.createContext({
  Date, localStorage:{getItem:k=>saved[k],setItem:(k,v)=>saved[k]=v}, SPS:{},
  setInterval(){},setTimeout(){},document:{addEventListener(){},querySelectorAll:s=>s===".rn226"?[box]:[]},
  $:()=>null, n2:v=>String(v), SX:(label,f)=>f(), bestCard:r=>r.symbol, esc:v=>String(v).replaceAll("<","&lt;"),
  data:{time:"11:02:03",info:{stamp:"11:02:01",received:44,requested:50,pool:90,candle:53},age:2,checked:true,flow:{n:6,
    best:[{tier:"RISKY",symbol:"low",token:1},{tier:"GOOD",symbol:"mid",token:2},{tier:"BEST",symbol:"high",token:3}],
    watch:[{symbol:"fast",token:4,side:"PE",ltp:45,why:["chart wait"]},{symbol:"waiting",token:5,side:"CE",ltp:10,q10:7.2}]},
    live:[{symbol:"fast",side:"PE",token:4,ltp:46,chg3m:6,ai:72},{symbol:"high",token:3},{symbol:"<test>",token:6,side:"CE",ltp:21,ai:20}],
    movers:{n:218,up:[{symbol:"UP1",pct:3}],dn:[{symbol:"DN1",pct:-4}],crash:[{symbol:"DN1",pct:-4,drop:-1.4}]},
    health:{gamma:{checked:2,contracts:12},v4:{CQSMC:true}}}
});
box.querySelectorAll=()=>[];
function run(s){return vm.runInContext(s,ctx)}
run(js.slice(js.indexOf("let RNF="),js.indexOf("/* v189 🚀🎰 RISING JACKPOT")));
run("RN_DATA=data; RN_TIME=Date.now(); rnRefresh()");
for(const needle of ["BEST SETUP","GOOD","RISKY","எல்லாம் (","53s","Gamma 2/12"]){
  assert.ok(box.innerHTML.includes(needle),needle);
}
// v237: the Gainers / Losers rows are removed from the top box on request (old style)
for(const gone of ["Gainers","Losers"]) assert.ok(!box.innerHTML.includes(gone),gone);
assert.ok(box.innerHTML.indexOf("high")<box.innerHTML.indexOf("mid"));
run("rnSelect('BEST')");
assert.ok(box.innerHTML.includes("high")&&!box.innerHTML.includes("mid")&&!box.innerHTML.includes("Momentum 72/100"));
run("rnSelect('GOOD')");
assert.ok(box.innerHTML.includes("high")&&box.innerHTML.includes("mid")&&!box.innerHTML.includes("RISKY"));
assert.equal(saved.krt_rn226,"GOOD");
run("RN_TIME=1;rnSelect('ALL')");
assert.ok(box.innerHTML.includes("Feed waiting")&&!box.innerHTML.includes("BEST SETUP")&&!box.innerHTML.includes("DN1"));
run("RN_TIME=Date.now();RN_DATA={live:data.live,checked:false};rnRefresh()");
assert.ok(box.innerHTML.includes("Spider checking")&&!box.innerHTML.includes("Momentum 72/100"));   // v230: WATCH list removed (old style)
assert.ok(!box.innerHTML.includes("இன்னும் entry confirm"));
console.log("Rising UI OK: syntax, ratings, filters, deduplication, movers, waiting, expiry and escaping");
