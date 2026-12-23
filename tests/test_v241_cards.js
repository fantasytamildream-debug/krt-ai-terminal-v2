// Offline JS renderer. Use the response produced by test_v241.py.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8");
const js=html.split("<script>")[1].split("</script>")[0];
new vm.Script(js);
const data=JSON.parse(fs.readFileSync(process.argv[2],"utf8")),sounds=[];
const ctx=vm.createContext({data,Date,SPS:{},LAST_S:null,SX:(_,f)=>f(),APPV:"v245",
  n2:String,SPV:{on:false,mode:"all"},soundOn:()=>true,bellSound:()=>sounds.push("bell"),sirenSound:()=>sounds.push("red"),
  localStorage:{getItem:()=>null},setTimeout(){},setInterval(){},document:{hidden:false,addEventListener(){}},$:()=>null,
  istHM:()=>"11:10",niftyDir:()=>({dir:"DOWN"}),console,CRASHST:null});
const run=s=>vm.runInContext(s,ctx);
function section(start,end){const i=js.indexOf(start),j=js.indexOf(end,i);assert(i>=0&&j>i,start);return js.slice(i,j);}
run(section("function esc(s)","\n"));
run(section("function paperOpt(","const AIC="));
run(section("function chartBtn(","\n"));
run(section("function bestCtx(","/* v189 🚀🎰 RISING JACKPOT"));
run(section("function jkRec(","\n"));
run(section("const RS_IDX=","/* v206 🐋 BIG LOTS EARLY"));
run(section("const OI_CE=","function jkRate(").split("\n").filter(l=>l.startsWith("const OI_")).join("\n"));
run(section("function jkRate(","  return {q,tier,conf,parts:P}; }")+"  return {q,tier,conf,parts:P}; }");
run("RN_DATA=data; RN_TIME=Date.now(); RNF='ALL'");
const all=run("rnContent({})");
const num=(s,re)=>(s.match(re)||[]).length;
assert.equal(num(all,/data-chart=/g),6);
assert.equal(num(all,/data-pick=/g),6);
assert.equal(num(all,/Spider AI analysis/g),6);
assert.equal(num(all,/Market · Sector · History/g),6);
assert.equal(num(all,/Trade plan \(1 lot\)/g),6);
assert.equal(num(all,/class="rmove dn/g),3);
assert.equal(num(all,/class="rmove(?! dn)/g),3);
assert.equal(num(all,/background:#16a34a;color:#fff"><b style="font-size:16px">/g),3);
assert.equal(num(all,/background:#dc2626;color:#fff"><b style="font-size:16px">/g),3);
assert(!/undefined|NaN|Infinity|3:20 exit|T3 |confirmed setup இல்லை/.test(all));
assert(all.includes("23:45 exit")&&all.includes("WATCH · PAPER")&&all.includes("ACTION: BUY"));
const attrs=Array.from(all.matchAll(/data-chart="([^"]+)"/g),v=>JSON.parse(v[1].replaceAll("&quot;",'"')));
for(const [i,x] of attrs.entries()){
 assert.deepEqual(x.targets,[120,140]);assert.equal(x.entry,102);assert.equal(x.sl,90);
 assert.equal(x.exch,data.top.rows[i].exch);assert.equal(x.token,data.top.rows[i].token);
}
assert.equal(num(run("RNF='BEST';rnContent({})"),/data-chart=/g),4);
assert.equal(num(run("RNF='GOOD';rnContent({})"),/data-chart=/g),5);
assert.equal(num(run("RNF='ALL';rnContent({})"),/data-chart=/g),6);
run("rnAlert(data);rnAlert(data)");
assert.deepEqual(sounds,["bell"]);
run("data.events=[{id:'z',kind:'CRASH',exch:'MCX',symbol:'GOLD',drop:-1.4,stamp:'19:06:42'}];rnAlert(data);rnAlert(data)");
assert.deepEqual(sounds,["bell","red"]);assert(run("rnEventLine(data)").includes("rn-crash"));
run("data.events[0].id='y';SPV.mode='silent';rnAlert(data)");
assert.equal(sounds.length,2);
run("data.top.rows=[];data.mcx.moves={GOLD:{n:4,drift:.4,pct:.7}};data.live=[{id:'z',symbol:'GOLD',side:'CE',exch:'MCX',state:'STRONG',token:'9',lot:20,strike:300,ltp:90,sl:80,targets:[100,110],expiry:'2026-12-29',chg3m:9,from_entry:2,lots3m:650,lots_x:4,watch:true}];");
const live=run("rnContent({})");
assert(live.includes("GOLD")&&live.includes("MCX FUT")&&live.includes("WATCH · PAPER")&&!live.includes("ACTION: BUY"));
assert(!run("RN_TIME=1;rnContent({})").includes("GOLD"));
console.log("6 cards PASS · green/red · filters 4/5/6 · SL, targets and chart data · MCX movement · mute and alert dedupe · expired snapshot");
