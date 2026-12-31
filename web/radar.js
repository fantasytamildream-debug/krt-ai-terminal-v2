/* v256 📡 SECTOR RADAR — the user's demo design on live data. Paper only · rules, not win %. */
(function(){
const P=document.getElementById('p-radar'); if(!P) return;
const ST={ex:false,timer:null,said:new Set(),d:null};
const e=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n=(x,d=2)=>x==null||isNaN(x)?'–':(+x).toLocaleString('en-IN',{maximumFractionDigits:d});
const pc=x=>x==null?'–':(x>=0?'+':'')+(+x).toFixed(2)+'%';
const tm=t=>{ if(!t) return ''; const d=new Date((+t+19800)*1000); return String(d.getUTCHours()).padStart(2,'0')+':'+String(d.getUTCMinutes()).padStart(2,'0'); };
const css=`#p-radar{--g:#22c55e;--r:#ef4444;--y:#eab308;--o:#f97316;--b:#38bdf8;font-size:14px}
#p-radar .rbox{border:2px solid #1e3a5f;border-radius:14px;padding:10px 12px;margin:10px 0;background:#081325}
#p-radar h3{margin:0 0 6px;font-size:18px} #p-radar .sub{color:#94a3b8;font-size:12px}
#p-radar .grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:10px}
#p-radar .tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:8px}
#p-radar .tile{border-radius:10px;padding:7px 10px;color:#fff;position:relative;cursor:pointer;min-height:70px}
#p-radar .tile b.nm{font-size:16px;letter-spacing:.5px} #p-radar .tile .pp{font-size:22px;font-weight:900;display:block}
#p-radar .tile svg{position:absolute;right:8px;top:24px;opacity:.95} #p-radar .tile.top{outline:3px solid #bbf7d0}
#p-radar table{width:100%;border-collapse:collapse;font-size:13px} #p-radar th{color:#93c5fd;text-align:left;font-weight:700;border-bottom:1px solid #1e3a5f;padding:4px}
#p-radar td{padding:4px;border-bottom:1px solid #12233d} #p-radar .up{color:#4ade80} #p-radar .dn{color:#f87171} #p-radar .yl{color:#facc15}
#p-radar .pill{display:inline-block;border-radius:999px;padding:1px 9px;font-weight:800;font-size:12px;border:1px solid}
#p-radar .ap{background:#052e16;border-color:#22c55e;color:#86efac} #p-radar .al{background:#2a1a05;border-color:#f97316;color:#fdba74} #p-radar .wt{background:#1c1a05;border-color:#eab308;color:#fde047}
#p-radar .best{border:3px solid var(--g);border-radius:16px;padding:10px 14px;background:linear-gradient(160deg,#052e16,#081325);animation:rdglow 1.2s ease-in-out infinite}
#p-radar .best.pe{border-color:var(--r);background:linear-gradient(160deg,#3b0a0a,#081325);animation-name:rdglowr}
#p-radar .best .big{font-size:30px;font-weight:900;letter-spacing:.5px} #p-radar .tg{display:inline-block;border:2px solid;border-radius:10px;padding:3px 12px;margin:4px 6px 4px 0;font-size:18px;font-weight:900}
@keyframes rdglow{50%{box-shadow:0 0 26px #22c55e}} @keyframes rdglowr{50%{box-shadow:0 0 26px #ef4444}}
#p-radar .stage{display:flex;gap:4px;flex-wrap:wrap;font-size:12px;margin:6px 0} #p-radar .stage span{padding:2px 9px;border-radius:999px;background:#0f1d33;border:1px solid #334155}
#p-radar .stage span.on{background:#1e293b;border-color:#facc15;color:#fde047;font-weight:900}
#p-radar .bar{height:8px;border-radius:5px;background:#1e293b;overflow:hidden} #p-radar .bar i{display:block;height:100%}
#p-radar .chip{display:inline-block;padding:2px 9px;border-radius:9px;border:1px solid #334155;margin:2px;font-size:12px;background:#0b1526}
#p-radar .bub{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;margin:3px;font-weight:800;color:#fff;text-align:center;line-height:1.1;font-size:11px}
#p-radar .gauge{display:inline-block;text-align:center;margin:0 14px} #p-radar .gauge b{font-size:20px}
#p-radar .rbtn{padding:3px 10px;border-radius:9px;border:1px solid #38bdf8;background:#082f49;color:#e0f2fe;cursor:pointer;font-weight:700}`;
if(!document.getElementById('rd-css')){ const s=document.createElement('style'); s.id='rd-css'; s.textContent=css; document.head.appendChild(s); }

function spark(a,w=110,h=34){ if(!a||a.length<2) return ''; const mn=Math.min(...a), mx=Math.max(...a), r=(mx-mn)||1;
  const pts=a.map((v,i)=>(i*(w-2)/(a.length-1)+1).toFixed(1)+','+(h-2-(v-mn)/r*(h-4)).toFixed(1)).join(' ');
  return '<svg width="'+w+'" height="'+h+'"><polyline points="'+pts+'" fill="none" stroke="#fff" stroke-width="1.6"/></svg>'; }
function tileColor(p){ const a=Math.min(1,Math.abs(p)/1.2); return p>=0?`rgba(22,163,74,${.35+.55*a})`:`rgba(220,38,38,${.35+.55*a})`; }
function say(t){ try{ const u=new SpeechSynthesisUtterance(t); u.lang='en-IN'; speechSynthesis.speak(u);}catch(_){}
  try{ const c=new (window.AudioContext||window.webkitAudioContext)(), o=c.createOscillator(), g=c.createGain(); o.connect(g); g.connect(c.destination); o.frequency.value=880; g.gain.value=.15; o.start(); o.stop(c.currentTime+.35);}catch(_){} }
function voice(D){ (D.alerts.events||[]).forEach(x=>{ if(!['CONFIRMED','TARGET HIT','SL HIT'].includes(x.kind)) return; const k=x.kind+'|'+x.sym+'|'+x.side+'|'+Math.floor(x.t);
    if(ST.said.has(k)) return; ST.said.add(k); if(Date.now()/1000-x.t>180) return;
    say(x.kind==='CONFIRMED'?`Confirmed. ${x.sym} ${x.side==='CE'?'call':'put'} setup. All checks pass.`:x.kind==='TARGET HIT'?`${x.sym} target hit.`:`${x.sym} stop loss hit.`); }); }

function sectors(D){ const S=D.sectors||[]; if(!S.length) return '<p class="sub">Live quotes இன்னும் வரவில்லை (market 09:15–15:30).</p>';
  const t=S[0];
  return '<div class="row" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap"><h3>🗺 Sector Rotation Map</h3><label class="sub"><input type="checkbox" id="rd-ex" '+(ST.ex?'checked':'')+'> Exclude biggest mover</label></div>'+
   '<div class="sub">Avg change since open · stocks above VWAP · 40-min sparkline</div><div class="tiles" style="margin-top:6px">'+
   S.map((x,i)=>'<div class="tile'+(i===0?' top':'')+'" style="background:'+tileColor(x.pct)+'" title="'+e(x.members.map(m=>m.sym+' '+pc(m.pct)).join(' · '))+'"><b class="nm">'+e(x.sector.toUpperCase())+(x.warn?' ⚠':'')+(x.m10!=null&&Math.abs(x.m10)>=.25?(x.m10>0?' ⚡▲':' ⚡▼'):'')+'</b><span class="pp">'+pc(x.pct)+'</span>'+
     '<span style="font-size:12px">'+x.vwap_up+'/'+x.n+' above VWAP · '+x.up+'↑</span>'+spark(x.spark)+'</div>').join('')+'</div>'+
   '<div style="margin-top:6px;font-size:13px"><b>'+e(t.sector)+'</b> · With '+e(t.biggest.sym)+' '+pc(t.pct_all)+' | Without '+e(t.biggest.sym)+' '+pc(t.pct_ex)+' | '+(t.broad?'<span class="up">● Broad strength</span>':'<span class="yl">● ஒரு சில stocks மட்டும் (narrow)</span>')+'</div>'; }

function leaders(D){ const S=(D.sectors||[]).slice(0,8); if(!S.length) return '';
  return '<h3>🥇 Sector Leader vs Laggard</h3><table><tr><th>Sector</th><th>Leader</th><th>Laggard</th><th>Spread</th></tr>'+S.map(x=>'<tr><td>'+e(x.sector)+'</td><td class="up">'+e(x.leader.sym)+' '+pc(x.leader.pct)+'</td><td class="dn">'+e(x.laggard.sym)+' '+pc(x.laggard.pct)+'</td><td>'+n(x.leader.pct-x.laggard.pct)+' pp</td></tr>').join('')+'</table>'; }

function sleepers(D){ const L=D.sleepers||[]; return '<h3>😴 Sleeping Stocks</h3><div class="sub">Sector ஓடுது, இந்த stock இன்னும் பின்னால் — ஆனால் VWAP-க்கு சரியான பக்கம் (catch-up வாய்ப்பு)</div>'+
  (L.length?'<table><tr><th>Stock</th><th>Sector</th><th>Change</th><th>Sector gap</th></tr>'+L.map(x=>'<tr><td><b>'+e(x.sym)+'</b> <span class="'+(x.side==='CE'?'up':'dn')+'">'+x.side+'</span></td><td>'+e(x.sector)+'</td><td class="'+(x.pct>=0?'up':'dn')+'">'+pc(x.pct)+'</td><td class="dn">'+n(x.gap)+' pp</td></tr>').join('')+'</table>':'<p class="sub">இப்போ இல்லை.</p>'); }

function distance(D){ const L=D.distance||[]; return '<h3>📶 Breakout Distance</h3><div class="sub">அடுத்த level (PDH / PWH / 5m high / day high) வரை எவ்வளவு %</div>'+
  (L.length?L.map(x=>'<div style="display:grid;grid-template-columns:110px 60px 1fr;gap:8px;align-items:center;margin:3px 0"><b>'+e(x.sym)+'</b><span>'+n(x.dist)+'%</span><span class="bar"><i style="width:'+Math.max(4,100-x.dist*60)+'%;background:'+(x.side==='CE'?'#22d3ee':'#fb7185')+'"></i></span></div>').join(''):'<p class="sub">Levels loading / இல்லை.</p>'); }

function domino(D){ const L=D.domino||[]; return '<h3>🁢 Market Domino Effect</h3><div class="sub">Sector-ல் எந்த stock முதலில் level உடைத்தது → அடுத்து யார்</div>'+
  (L.length?L.map(x=>'<div style="margin:4px 0"><b>'+e(x.sector)+':</b> '+(x.chain.length?x.chain.map(c=>'<span class="chip" style="border-color:#22c55e">'+e(c.sym)+' '+tm(c.t)+'</span>').join(' → '):'<span class="sub">இன்னும் break இல்லை</span>')+
   (x.waiting.length?' → '+x.waiting.map(w=>'<span class="chip" style="border-color:#eab308;color:#fde047">'+e(w)+' waiting</span>').join(''):'')+'</div>').join(''):''); }

function speedo(D){ const B=D.battle, H=D.heat; if(!B) return '<h3>⏱ Premium Speedometer · CE vs PE</h3><p class="sub">Premium data இல்லை (best setup / sector leader-க்கு மட்டும் எடுக்கிறோம்).</p>';
  const g=(v,c)=>{ const a=Math.max(-10,Math.min(10,v||0)), ang=(a+10)/20*180; return '<svg width="120" height="66" viewBox="0 0 120 66"><path d="M10 60 A50 50 0 0 1 110 60" fill="none" stroke="#1e293b" stroke-width="10"/><path d="M10 60 A50 50 0 0 1 110 60" fill="none" stroke="'+c+'" stroke-width="10" stroke-dasharray="'+(ang/180*157).toFixed(0)+' 200"/></svg>'; };
  return '<h3>⏱ Premium Speedometer · CE vs PE Battle</h3><div class="sub">'+e(H.sym)+' ATM '+n(H.atm,0)+' · '+(B.basis||'5 min')+' premium change</div><div><span class="gauge">'+g(B.ce,'#22c55e')+'<br>CE <b class="up">'+(B.ce>=0?'+':'')+n(B.ce,1)+'%</b></span><span class="gauge">'+g(B.pe,'#ef4444')+'<br>PE <b class="dn">'+(B.pe>=0?'+':'')+n(B.pe,1)+'%</b></span></div>'+
   '<div><b>'+(B.win==='CE'?'🟢 CE ஜெயிக்குது':B.win==='PE'?'🔴 PE ஜெயிக்குது':'🟡 சமம்')+'</b></div>'+(H.divergence?'<div class="yl">⚠ Spot vs Premium divergence: '+e(H.divergence)+'</div>':''); }

const STAGES=['FORMING','ALMOST READY','CONFIRMED','TARGET HIT','SL HIT'], SI={'FORMING':'🟡','ALMOST READY':'🟠','CONFIRMED':'🟢','TARGET HIT':'🔵','SL HIT':'🔴'};
function stageBar(c){ return '<div class="stage">'+STAGES.map(s=>'<span class="'+(c.stage===s?'on':'')+'">'+SI[s]+' '+s+'</span>').join('→')+'</div>'; }
function bestBox(D){ const B=D.best||[];
  const head='<h2 style="text-align:center;margin:6px 0">⭐ Best Setups <span class="pill ap">'+B.length+' ALL PASS</span></h2>';
  if(!B.length) return head+'<p class="sub" style="text-align:center">இப்போ எல்லா checks-உம் pass ஆன call இல்லை — கீழே "Almost Ready" பாருங்க. காத்திருப்பதும் ஒரு position.</p>';
  return head+'<div class="grid2">'+B.map(c=>{ const o=c.opt||{}, ce=c.side==='CE', ch=c.checks||[];
    return '<div class="best'+(ce?'':' pe')+'"><div><b class="pill ap">✅ ALL PASS</b> · '+e(c.sector||'')+' · '+tm(c.confirmed)+'</div>'+
     '<div class="big">'+e(c.sym)+' '+(o.strike!=null?n(o.strike,0):'')+' '+c.side+'</div>'+
     '<div style="font-size:16px">Spot entry above <b>'+n(c.entry)+'</b> · SL <b>'+n(c.sl)+'</b> (level '+n(c.level)+')</div>'+
     c.targets.map((t,i)=>'<span class="tg" style="border-color:'+(ce?'#22c55e':'#ef4444')+'">T'+(i+1)+' '+n(t)+(c.hit>i?' ✓':'')+'</span>').join('')+
     (o.premium?'<div style="margin-top:4px">🎯 Option '+e(o.contract||'')+' · premium ≈ ₹'+n(o.premium)+(o.p_sl?' · SL ≈ ₹'+n(o.p_sl):'')+(o.p_t?' · T ≈ ₹'+o.p_t.map(x=>n(x)).join(' / '):'')+(o.lot?' · lot '+o.lot+' = ₹'+n(o.premium*o.lot,0):'')+' <small class="sub">(delta 0.5 estimate)</small></div>':'<div class="sub">Option premium quote காத்திருக்கு</div>')+
     '<div style="border-top:1px solid #334155;margin-top:6px;padding-top:4px;display:flex;flex-wrap:wrap;gap:4px 14px">'+ch.map(x=>'<span title="'+e(x.ta)+'">'+e(x.k)+' '+(x.ok?'✅':'❌')+'</span>').join('')+'</div>'+stageBar(c)+'</div>'; }).join('')+'</div>'; }

function almost(D){ const A=[...(D.almost||[]),...(D.forming||[]).slice(0,6)];
  return '<h3>👑 Almost Ready Calls</h3><div class="sub">எல்லா checks pass ஆகும் முன்னாடியே · 🟡 FORMING → 🟠 ALMOST READY → 🟢 CONFIRMED (voice alert) → 🔵 TARGET / 🔴 SL</div>'+
   (A.length?'<table><tr><th>Stock</th><th>Strike</th><th>Checks</th><th>Pending</th><th>Stage</th></tr>'+A.map(c=>'<tr><td><b>'+e(c.sym)+'</b> <small class="sub">'+e(c.sector||'')+'</small></td><td><span class="pill '+(c.side==='CE'?'ap':'al')+'">'+(c.opt&&c.opt.strike!=null?n(c.opt.strike,0)+' ':'')+c.side+'</span></td><td><b>'+c.n_ok+'/'+c.n+'</b></td><td class="yl">'+e((c.pending||[]).join(' + ')||'—')+'</td><td>'+SI[c.stage]+' '+e(c.stage)+'</td></tr>').join('')+'</table>':'<p class="sub">இப்போ இல்லை.</p>')+
   ((D.done||[]).length?'<div style="margin-top:6px"><b>இன்று முடிந்தவை:</b> '+D.done.map(c=>'<span class="chip" style="border-color:'+(c.stage==='TARGET HIT'?'#38bdf8':'#ef4444')+'">'+SI[c.stage]+' '+e(c.sym)+' '+c.side+' '+tm(c.ended)+'</span>').join('')+'</div>':''); }

function scanner(D){ const L=(D.setups||[]).slice(0,14); const ck=(c,k)=>{ const x=(c.checks||[]).find(z=>z.k===k); return x?(x.ok?'<span class="up" title="'+e(x.ta)+'">'+(k==='Weekly'||k==='First 5m'?(c.side==='CE'?'High':'Low'):'')+' ✓</span>':'<span class="sub" title="'+e(x.ta)+'">—</span>'):''; };
  return '<h3>🧾 Stock to Strike Scanner</h3><div class="sub">Same-side checks · weekly level + first 5 min + VWAP + volume + sector + market</div>'+
   '<div style="overflow:auto"><table><tr><th>Stock</th><th>Strike</th><th>Weekly</th><th>First 5m</th><th>VWAP</th><th>Vol</th><th>Sector</th><th>Market</th><th>Status</th></tr>'+
   L.map(c=>'<tr><td><b>'+e(c.sym)+'</b> <small class="'+(c.pct>=0?'up':'dn')+'">'+pc(c.pct)+'</small></td><td><span class="pill '+(c.side==='CE'?'ap':'al')+'">'+(c.strike!=null?n(c.strike,0)+' ':'')+c.side+'</span></td>'+
    ['Weekly','First 5m','VWAP','Volume','Sector','Market'].map(k=>'<td>'+ck(c,k)+'</td>').join('')+'<td><span class="pill '+(c.status==='ALL PASS'?'ap':c.status==='ALMOST'?'al':'wt')+'">'+e(c.status)+' '+c.n_ok+'/'+c.n+'</span></td></tr>').join('')+'</table></div>'; }

const KN={PWH:'↗ Previous Week High Break',PWL:'↘ Previous Week Low Break',OR5H:'↗ First 5 Min High Break',OR5L:'↘ First 5 Min Low Break',PDH:'↗ Previous Day High Break',PDL:'↘ Previous Day Low Break',
  PMH:'↗ Previous Month High Break',PML:'↘ Previous Month Low Break',H52:'🏔 52 Week High Break',L52:'🕳 52 Week Low Break',OR15H:'↗ First 15 Min High Break',OR15L:'↘ First 15 Min Low Break',OR30H:'↗ First 30 Min High Break',OR30L:'↘ First 30 Min Low Break'};
function alertsBox(D){ const G=(D.alerts||{}).groups||{}, order=['PWH','PWL','OR5H','OR5L','PDH','PDL','OR15H','OR15L','OR30H','OR30L','PMH','PML','H52','L52'];
  const k=order.filter(x=>(G[x]||[]).length);
  return '<h3>🔔 Breakout & Breakdown Alerts</h3><div class="sub">5-min பிறகு: first 5/15/30 min range ≈ அந்த நேரத்தில் வந்த முதல் quote-ன் day high/low · '+(D.lv_loaded?D.lv_loaded+' stocks levels':'levels loading')+'</div>'+
   (k.length?'<div class="grid2" style="margin-top:6px">'+k.map(x=>{ const up=/H$/.test(x); return '<div style="border:2px solid '+(up?'#16a34a':'#dc2626')+';border-radius:12px;padding:6px 10px"><b class="'+(up?'up':'dn')+'">'+e(KN[x]||x)+'</b>'+
     '<table>'+G[x].map(r=>'<tr><td>'+tm(r.t)+'</td><td><b>'+e(r.sym)+'</b></td><td>'+n(r.level)+'</td><td>'+(r.failed?'<span class="sub">❌ failed</span>':r.retest?'<span class="yl">🔁 retest held</span>':'')+'</td></tr>').join('')+'</table></div>'; }).join('')+'</div>':'<p class="sub">இன்று இதுவரை break இல்லை.</p>'); }

function retest(D){ const L=D.retest||[]; return '<h3>🔁 Breakout Retest Scanner</h3><div class="sub">Level உடைந்து, திரும்ப அதை தொட்டு, உடைந்த பக்கமே நிற்கும் stocks (பல traders-க்கு பாதுகாப்பான entry)</div>'+
  (L.length?'<table><tr><th>Stock</th><th>Level</th><th>Break</th><th>Retest</th></tr>'+L.map(b=>'<tr><td><b>'+e(b.sym)+'</b> <span class="'+(b.dir==='UP'?'up':'dn')+'">'+(b.dir==='UP'?'CE':'PE')+'</span></td><td>'+e(b.key)+' '+n(b.level)+'</td><td>'+tm(b.t)+'</td><td>'+tm(b.retest_t)+'</td></tr>').join('')+'</table>':'<p class="sub">இப்போ retest இல்லை.</p>'); }

function heat(D){ const H=D.heat; if(!H) return '<h3>🔥 Strike Heatmap</h3><p class="sub">Best setup / top sector leader வந்ததும் இங்க ATM ± 3 strikes வரும்.</p>';
  const c=v=>v==null?'#0b1526':v>=0?`rgba(22,163,74,${Math.min(.85,.15+Math.abs(v)/20)})`:`rgba(220,38,38,${Math.min(.85,.15+Math.abs(v)/20)})`;
  const cell=x=>x?'<td style="background:'+c(x.p5)+'">₹'+n(x.ltp)+'<br><small>5m '+(x.p5==null?'–':(x.p5>=0?'+':'')+n(x.p5,1)+'%')+' · day '+(x.pday>=0?'+':'')+n(x.pday,1)+'%</small><br><small>vol '+n(x.vol,0)+(x.doi!=null?' · ΔOI '+n(x.doi,0):'')+'</small></td>':'<td>–</td>';
  return '<h3>🔥 Strike Heatmap · '+e(H.sym)+'</h3><div class="sub">Spot '+n(H.spot)+(H.spot5!=null?' ('+pc(H.spot5)+' 5 min)':'')+' · expiry '+e(H.expiry)+' · ATM '+n(H.atm,0)+' · day % = இன்று முதல் பார்த்ததிலிருந்து</div>'+
   '<div style="overflow:auto"><table><tr><th>CE</th><th style="text-align:center">Strike</th><th>PE</th></tr>'+H.grid.map(r=>'<tr>'+cell(r.CE)+'<td style="text-align:center;font-weight:900'+(r.strike===H.atm?';color:#facc15':'')+'">'+n(r.strike,0)+(r.strike===H.atm?' ATM':'')+'</td>'+cell(r.PE)+'</tr>').join('')+'</table></div>'+
   ((H.compression||[]).length?'<div style="margin-top:4px"><b>📦 Premium Compression:</b> '+H.compression.map(x=>'<span class="chip">'+n(x.strike,0)+' '+x.side+' · 15 min range '+n(x.rng,1)+'%</span>').join('')+' <small class="sub">— குறுகிய range, break ஆனால் வேகமான move</small></div>':''); }

function strength(D){ const S=D.strength; if(!S) return '';
  return '<h3>💪 Market Strength Meter</h3><div style="display:flex;height:22px;border-radius:8px;overflow:hidden;font-weight:800;font-size:12px"><div style="width:'+S.bull+'%;background:#16a34a;display:flex;align-items:center;justify-content:center">'+(S.bull>=10?'Bull '+S.bull+'%':'')+'</div><div style="width:'+S.side+'%;background:#a16207;display:flex;align-items:center;justify-content:center">'+(S.side>=10?'Side '+S.side+'%':'')+'</div><div style="width:'+S.bear+'%;background:#dc2626;display:flex;align-items:center;justify-content:center">'+(S.bear>=10?'Bear '+S.bear+'%':'')+'</div></div>'+
   '<div style="margin-top:4px"><b class="'+(S.mood==='BULLISH'?'up':S.mood==='BEARISH'?'dn':'yl')+'">'+e(S.mood)+'</b> · '+S.above_vwap+'% stocks VWAP-க்கு மேல் · '+S.n+' F&O stocks live</div>'; }

function money(D){ const M=D.money||[]; return '<h3>💰 Money Flow Bubbles</h3><div class="sub">சாதாரணத்தை விட அதிக volume (×) — பெரிய bubble = அதிக பணம்</div>'+
  (M.length?M.map(x=>{ const z=Math.min(92,34+x.vr*7); return '<span class="bub" style="width:'+z+'px;height:'+z+'px;background:'+(x.pct>=0?'rgba(22,163,74,.75)':'rgba(220,38,38,.75)')+'">'+e(x.sym)+'<br>'+n(x.vr,1)+'× '+pc(x.pct)+'</span>'; }).join(''):'<p class="sub">இப்போ இல்லை.</p>'); }

function contrib(D){ const C=D.contrib||{}; return '<h3>🧮 Index Contribution</h3><div class="sub">≈ weight × % (approx weights) — எந்த stock index-ஐ இழுக்குது</div>'+
  ['NIFTY','BANKNIFTY'].map(k=>(C[k]||[]).length?'<div style="margin:4px 0"><b>'+k+':</b> '+C[k].map(x=>'<span class="chip" style="border-color:'+(x.pts>=0?'#16a34a':'#dc2626')+'">'+e(x.sym)+' '+pc(x.pct)+' → '+(x.pts>=0?'+':'')+n(x.pts,2)+'</span>').join('')+'</div>':'').join(''); }

function reversal(D){ const R=D.reversal||[]; return '<h3>🔄 Market Reversal Radar</h3>'+(R.length?R.map(x=>'<div class="'+(x.side==='CE'?'up':'dn')+'">⚠ '+e(x.ta)+'</div>').join(''):'<p class="sub">Reversal அறிகுறி இல்லை.</p>'); }

/* v265 🎯 Strike picks — sector leaders / laggards + breakout-retest held, with strike · premium · SL · T1–T3 · CE vs PE speed */
/* v268: setup score from every radar detail (sector strength · stock move · VWAP · breakout distance · retest · CE vs PE speed · 1-lot budget) — a setup-quality rating, NOT a win % */
function pickScore(c,D){ const o=c.opt||{}, B=c.battle, sec=(D.sectors||[]).find(s=>c.why&&c.why.indexOf(s.sector)===0), dd=(D.distance||[]).find(x=>x.sym===c.sym&&x.side===c.side);
  let s=0; const why=[];
  const sp=Math.abs(sec?sec.pct:0); s+=Math.round(25*Math.min(1,sp/1.5)); if(sp>=.8) why.push('sector '+(sec.pct>0?'+':'')+sec.pct+'%');
  const mp=Math.abs(c.pct||0); s+=Math.round(15*Math.min(1,mp/2)); if(mp>=1) why.push('stock '+(c.pct>0?'+':'')+c.pct+'%');
  if(c.kind==='RETEST'){ s+=15; why.push('retest hold'); } else if(c.above_vwap===(c.side==='CE')){ s+=8; why.push('VWAP சரியான பக்கம்'); }
  if(dd&&dd.dist<=.5){ s+=15; why.push('level '+dd.dist+'% அருகில்'); } else if(dd&&dd.dist<=1){ s+=8; }
  if(B&&B.win===c.side){ s+=17; why.push(c.side+' premium வேகம் ஜெயிக்குது'); } else if(B&&B.win!=='EVEN'){ s-=10; why.push('⚠ எதிர் பக்கம் வேகம்'); }
  if(o.premium&&o.cost&&o.cost<=20000){ s+=10; why.push('1 lot ₹'+n(o.cost,0)); } else if(o.cost>20000) s-=5;
  if(c.vr&&c.vr>=1.5){ s+=5; why.push('volume '+n(c.vr,1)+'×'); }
  s=Math.max(0,Math.min(100,s)); return {s,why,fire:s>=70,tag:s>=80?'🔥🔥 BEST SETUP':s>=70?'🔥 GOOD SETUP':s>=55?'👀 WATCH':'⌛ WAIT'}; }
let RDPK=[];
function rdPaper(i){ const c=RDPK[i], o=(c&&c.opt)||{}; if(!o.token||typeof window.paperGo!=='function') return alert('Strike / premium இன்னும் வரல — சில நொடி கழித்து');
  window.paperGo({symbol:c.sym,side:c.side,strike:o.strike,expiry:o.expiry,contract:o.contract,token:o.token,exch:o.exch||'NFO',lot:o.lot,ltp:o.premium,sl:o.p_sl,from_src:'🏭 Sector Radar pick · '+(c.kind||''),src_modules:['🏭 Sector Radar']}); }
window.rdPaper=rdPaper;
function picksBox(D){ const P=(D.picks||{}), R0=P.rows||[];
  const R=R0.map(c=>Object.assign({},c,{sc:pickScore(c,D)})).sort((a,b)=>b.sc.s-a.sc.s); RDPK=R;
  const head='<h2 style="margin:4px 0">🎯 Strike Picks — எந்த strike எடுக்கலாம் <span class="sub">(sector ஏறுது → அதன் top stocks CE · sector இறங்குது → PE · breakout retest hold ஆனது)</span></h2>';
  if(!R.length) return head+'<p class="sub">'+(P.err?e(P.err):'இப்போ pick இல்லை — sector ±0.3% மேல் நகரணும் அல்லது breakout retest hold ஆகணும் (market நேரத்தில்)')+'</p>';
  return head+'<style>@keyframes rdfire{0%,100%{box-shadow:0 0 6px #f97316,inset 0 0 8px rgba(249,115,22,.25)}50%{box-shadow:0 0 22px #facc15,inset 0 0 16px rgba(250,204,21,.35)}}.rdfire{animation:rdfire 1.1s infinite;background:linear-gradient(180deg,rgba(249,115,22,.16),rgba(15,23,42,.4))}@media (prefers-reduced-motion:reduce){.rdfire{animation:none}}</style>'+
   '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:8px">'+R.map((c,i)=>{ const o=c.opt||{}, up=c.side==='CE', B=c.battle, S=c.sc;
    return '<div class="'+(S.fire?'rdfire':'')+'" style="border:'+(S.fire?3:2)+'px solid '+(S.fire?'#f97316':up?'#22c55e':'#ef4444')+';border-radius:10px;padding:8px 10px">'+
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:3px"><b style="font-size:14px;color:'+(S.fire?'#fde047':'#cbd5e1')+'">'+S.tag+'</b><b style="background:'+(S.s>=70?'#f97316':S.s>=55?'#334155':'#1f2937')+';color:#fff;border-radius:8px;padding:1px 8px">'+S.s+'/100</b></div>'+
      '<div style="display:flex;justify-content:space-between"><b class="'+(up?'up':'dn')+'" style="font-size:15px">'+(up?'▲':'▼')+' BUY '+e(c.sym)+' '+(o.strike!=null?n(o.strike,1):'')+' '+c.side+(o.premium?' @ ₹'+n(o.premium):'')+'</b><span class="pill" style="font-size:10.5px">'+(c.kind==='RETEST'?'🔁 RETEST HOLD':'🏭 SECTOR')+'</span></div>'+
      (S.why.length?'<div class="sub" style="color:#fde68a">✔ '+S.why.map(e).join(' · ')+'</div>':'')+
      '<div class="sub">'+e(c.why)+'</div>'+
      '<div>Spot ₹'+n(c.ltp)+' ('+(c.pct>=0?'+':'')+c.pct+'%) · SL <span class="dn">'+n(c.sl)+'</span> · T1 <span class="up">'+n(c.targets[0])+'</span> T2 '+n(c.targets[1])+' T3 '+n(c.targets[2])+'</div>'+
      (o.premium?'<div><b>Premium ₹'+n(o.premium)+'</b> × lot '+(o.lot||'–')+(o.cost?' = ₹'+n(o.cost,0):'')+' · SL ₹<span class="dn">'+n(o.p_sl)+'</span> · T ₹'+o.p_t.map(x=>n(x)).join(' / ')+(o.risk?' · risk ≈ ₹'+n(o.risk,0):'')+' <span class="sub">'+e(o.expiry||'')+'</span></div>'+(o.budget_note?'<div class="sub" style="color:#fde68a">💰 '+e(o.budget_note)+'</div>':''):'<div class="sub">'+(o.strike!=null?'Strike '+n(o.strike,1)+' · premium quote இன்னும் வரல':'strike கிடைக்கல')+'</div>')+
      (B?'<div style="margin-top:3px">⏱ CE vs PE ('+e(B.basis)+'): <b class="'+(up?'up':'dn')+'">'+c.side+' '+(B.mine>=0?'+':'')+n(B.mine,1)+'%</b> · '+(up?'PE':'CE')+' '+(B.other==null?'–':(B.other>=0?'+':'')+n(B.other,1)+'%')+' → <b>'+(B.win===c.side?'✅ '+c.side+' ஜெயிக்குது':B.win==='EVEN'?'🟡 சமம்':'⚠ எதிர் பக்கம் வேகம்')+'</b></div>':'')+
      (o.token?'<div style="margin-top:6px;display:flex;gap:6px;align-items:center"><button class="pickbtn pp" style="padding:5px 14px;font-weight:800" onclick="rdPaper('+i+')">📝 Paper</button><span class="sub">'+e(o.contract||'')+'</span></div>':'')+
      '</div>'; }).join('')+'</div><p class="sub">🔥 = score 70+ (sector + stock + VWAP + breakout distance + retest + CE/PE speed + budget) · score = setup quality, win % இல்லை · Premium SL / targets ≈ delta 0.5 estimate · paper only.</p>'; }
function render(D){ ST.d=D;
  if(!D.ok){ P.innerHTML='<div class="rbox">'+e(D.msg||'radar error')+'</div>'; return; }
  P.innerHTML='<div class="rbox" style="border-color:#22c55e">'+sectors(D)+'</div>'+
   '<div class="rbox" style="border-color:#fbbf24">'+picksBox(D)+'</div>'+
   '<div class="grid2"><div class="rbox">'+sleepers(D)+'</div><div class="rbox">'+distance(D)+'</div></div>'+
   '<div class="grid2"><div class="rbox">'+domino(D)+'</div><div class="rbox">'+speedo(D)+'</div></div>'+
   '<div class="rbox" style="border-color:#22c55e">'+bestBox(D)+'</div>'+
   '<div class="rbox" style="border-color:#f97316">'+almost(D)+'</div>'+
   '<div class="rbox">'+scanner(D)+'</div>'+
   '<div class="rbox" style="border-color:#eab308">'+alertsBox(D)+'</div>'+
   '<div class="grid2"><div class="rbox">'+retest(D)+'</div><div class="rbox">'+leaders(D)+'</div></div>'+
   '<div class="rbox">'+heat(D)+'</div>'+
   '<div class="grid2"><div class="rbox">'+strength(D)+'</div><div class="rbox">'+reversal(D)+'</div></div>'+
   '<div class="grid2"><div class="rbox">'+money(D)+'</div><div class="rbox">'+contrib(D)+'</div></div>'+
   '<div class="rbox" style="text-align:center;font-weight:800">PAPER MODE · '+(D.live?'live quotes':'market closed')+' · '+(D.best||[]).length+' qualified · '+(D.almost||[]).length+' almost · '+e(D.note||'')+'</div>';
  const x=document.getElementById('rd-ex'); if(x) x.onchange=()=>{ ST.ex=x.checked; load(); };
  voice(D); }

let BUSY=false;
async function load(){ if(BUSY) return; BUSY=true;                    /* v266: one fetch at a time · 20 s timeout · last data stays · never blank */
  if(!P.innerHTML.trim()) P.innerHTML=ST.d?'':'<div class="rbox">📡 Sector Radar ஏற்றுகிறது…</div>';
  if(ST.d&&!P.innerHTML.trim()) try{ render(ST.d); }catch(_){}
  const ac=new AbortController(), to=setTimeout(()=>ac.abort(),20000);
  try{ const r=await fetch('/api/radar?ex='+(ST.ex?1:0),{credentials:'same-origin',signal:ac.signal}); const D=await r.json();
    if(D&&D.ok===false&&ST.d){ render(ST.d); P.insertAdjacentHTML('afterbegin','<div class="rbox sub">⏳ '+e(D.msg||'refresh')+' — கடைசி data காட்டுகிறது</div>'); }
    else { try{ render(D); }catch(er){ P.innerHTML='<div class="rbox">Radar render error: '+e(er.message)+'</div>'; } } }
  catch(err){ if(ST.d){ try{ render(ST.d); }catch(_){} P.insertAdjacentHTML('afterbegin','<div class="rbox sub">⏳ server மெதுவா பதில் — கடைசி data ('+e(err.name==='AbortError'?'timeout':err.message)+')</div>'); }
    else P.innerHTML='<div class="rbox">Radar load error: '+e(err.message)+' — சில நொடியில் மறுபடி முயற்சி</div>'; }
  finally{ clearTimeout(to); BUSY=false; } }
function visible(){ return !P.hidden; }
function tick(){ if(visible()) load(); }
new MutationObserver(()=>{ if(visible()){ if(ST.d&&!P.innerHTML.trim()) try{ render(ST.d); }catch(_){} load(); } }).observe(P,{attributes:true,attributeFilter:['hidden']});
ST.timer=setInterval(tick,8000);
window.KRT_RADAR={load,render};
})();
