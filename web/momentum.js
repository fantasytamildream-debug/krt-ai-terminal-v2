/* v257 🚀 KRT MOMENTUM — Before the Move scanner. Paper only · past patterns do not guarantee the next move. */
(function(){
const P=document.getElementById('p-momentum'); if(!P) return;
const ST={side:'ALL',d:null,sel:null,rp:null,said:new Set()};
const e=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n=(x,d=2)=>x==null||isNaN(x)?'–':(+x).toLocaleString('en-IN',{maximumFractionDigits:d});
const css=`#p-momentum{font-size:14px} #p-momentum .mb{border:2px solid #1e3a5f;border-radius:14px;padding:10px 12px;margin:10px 0;background:#081325}
#p-momentum h3{margin:0 0 6px;font-size:19px} #p-momentum .sub{color:#94a3b8;font-size:12px}
#p-momentum table{width:100%;border-collapse:collapse;font-size:13px} #p-momentum th{color:#93c5fd;text-align:center;padding:5px;border-bottom:1px solid #1e3a5f} #p-momentum th:first-child,#p-momentum td:first-child{text-align:left}
#p-momentum td{padding:5px;text-align:center;border-bottom:1px solid #12233d;font-weight:800} #p-momentum tr.sel td{outline:2px solid #4ade80}
#p-momentum .pill{display:inline-block;border-radius:7px;padding:0 7px;font-weight:900;font-size:12px;border:1px solid}
#p-momentum .ce{border-color:#22c55e;color:#86efac} #p-momentum .pe{border-color:#ef4444;color:#fca5a5}
#p-momentum .tag{background:#7c2d12;border:1px solid #f97316;color:#fed7aa;border-radius:6px;padding:0 6px;font-size:11px;margin-left:4px}
#p-momentum .fb{padding:3px 12px;border-radius:9px;border:1px solid #38bdf8;background:#0b1526;color:#e0f2fe;cursor:pointer;font-weight:800;margin-left:4px} #p-momentum .fb.on{background:#16a34a;border-color:#4ade80}
#p-momentum .stg{display:inline-block;border-radius:8px;padding:2px 9px;font-weight:900;font-size:12px;border:1px solid}
#p-momentum .flow{display:flex;justify-content:space-around;flex-wrap:wrap;font-weight:900;font-size:15px}`;
if(!document.getElementById('mo-css')){ const s=document.createElement('style'); s.id='mo-css'; s.textContent=css; document.head.appendChild(s); }
const heat=v=>v==null?'#0f172a':v>=0?`rgba(22,163,74,${Math.min(.9,.18+v/200)})`:`rgba(220,38,38,${Math.min(.9,.25+Math.abs(v)/60)})`;
const SC={'FORMING':['🟡','#eab308'],'ALMOST READY':['🟠','#f97316'],'CONFIRMED':['🟢','#22c55e'],'BEST SETUP':['🔵','#38bdf8']};

function movers(D){ const M=D.movers||[];
  return '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;align-items:center"><h3>📊 Top Option Movers</h3><div>'+['ALL','CE','PE'].map(s=>'<button class="fb'+(ST.side===s?' on':'')+'" data-side="'+s+'">'+(s==='ALL'?'All':s)+'</button>').join('')+'</div></div>'+
   '<div class="sub">Same strike & expiry · premium change across sessions · 2X/3X/5X/10X = last close ÷ lowest close of 21 sessions · '+D.stored+' contracts stored</div>'+
   '<div class="sub" style="color:#fde68a;margin:4px 0">எப்படி படிக்கணும்: ஒவ்வொரு கட்டமும் = அந்த option premium அத்தனை நாளில் எவ்வளவு % மாறியது (1D = நேற்றிலிருந்து, 3D = 3 நாளில், 1W = 1 வாரம்). பச்சை = ஏறியது, சிவப்பு = இறங்கியது. CE ஏறுது = stock ஏறுது · PE ஏறுது = stock இறங்குது. கீழே ஒவ்வொரு row-க்கும் "என்ன செய்யணும்".</div>'+
   (M.length?'<div style="overflow:auto"><table><tr><th>Contract</th>'+['1D','3D','1W','10D','13D','1M'].map(k=>'<th>'+k+'</th>').join('')+'<th style="min-width:280px;text-align:left">என்ன சொல்லுது / என்ன செய்யணும்</th></tr>'+
    M.map(m=>'<tr data-tk="'+e(m.token)+'" class="'+(ST.sel===m.token?'sel':'')+'" style="cursor:pointer"><td>'+e(m.sym)+' '+n(m.strike,0)+' <span class="pill '+(m.side==='CE'?'ce':'pe')+'">'+m.side+'</span>'+(m.tag?'<span class="tag">'+m.tag+'</span>':'')+'<br><small class="sub">₹'+n(m.last)+' · '+e(m.asof)+'</small></td>'+
     ['1D','3D','1W','10D','13D','1M'].map(k=>{ const v=m.ch[k]; return '<td style="background:'+heat(v)+'">'+(v==null?'—':(v>=0?'+':'')+v+'%')+'</td>'; }).join('')+
     '<td style="text-align:left;white-space:normal;font-size:12.5px;line-height:1.45"><b style="color:'+(m.tcls==='up'?'#4ade80':m.tcls==='dn'?'#f87171':'#facc15')+'">'+e(m.trend||'')+'</b> · '+e(m.stock||'')+'<br>Premium ₹'+n(m.last)+(m.cost?' × lot = ₹'+n(m.cost,0):'')+' · expiry '+e(m.expiry||'')+'<br>👉 '+e(m.act||'')+'<br><span class="sub">'+e(m.chance||'')+'</span></td></tr>').join('')+'</table></div><div class="sub">1W = 5 sessions · 1M = 21 sessions · — = history இல்லை · row-ஐ தொட்டால் "Before the Move" replay</div>':
    '<p class="sub">Option history இன்னும் சேகரிக்கவில்லை. Market முடிந்ததும் (15:45 பிறகு) Angel daily candles-ல் இருந்து current series ATM ± 1 strikes தானா சேரும் — முதல் நாள் ~1 மணி நேரம் ஆகும். நிலை: '+e((D.state||{}).last_msg||'காத்திருக்கு')+'</p>'); }

function svgReplay(R){ const U=R.under||[], Pp=R.prem||[]; if(U.length<3) return '';
  const W=860,H=230,pad=8, lo=Math.min(...U.map(r=>r[3])), hi=Math.max(...U.map(r=>r[2])), y=v=>pad+(hi-v)/((hi-lo)||1)*(H-60), cw=(W-2*pad)/U.length;
  const pv=Pp.map(r=>r?r[4]:null).filter(v=>v!=null), plo=Math.min(...pv), phi=Math.max(...pv), py=v=>H-50+((phi-v)/((phi-plo)||1))*44;
  let g=''; const ei=U.findIndex(r=>r[0]===R.early), bi=U.findIndex(r=>r[0]===R.breakout);
  if(bi>=0) g+='<rect x="'+(pad+bi*cw)+'" y="0" width="'+(W-pad-(pad+bi*cw))+'" height="'+H+'" fill="rgba(34,197,94,.10)"/><text x="'+(W-120)+'" y="16" fill="#86efac" font-size="13" font-style="italic">After trigger</text>';
  U.forEach((r,i)=>{ const x=pad+i*cw+cw/2, up=r[4]>=r[1], c=up?'#22c55e':'#f87171'; g+='<line x1="'+x+'" x2="'+x+'" y1="'+y(r[2])+'" y2="'+y(r[3])+'" stroke="'+c+'"/><rect x="'+(x-cw*.32)+'" width="'+(cw*.64)+'" y="'+Math.min(y(r[1]),y(r[4]))+'" height="'+Math.max(1.5,Math.abs(y(r[1])-y(r[4])))+'" fill="'+c+'"/>'; });
  let pl=''; Pp.forEach((r,i)=>{ if(r) pl+=(pl?' L':'M')+(pad+i*cw+cw/2).toFixed(1)+' '+py(r[4]).toFixed(1); }); if(pl) g+='<path d="'+pl+'" fill="none" stroke="#facc15" stroke-width="2"/><text x="'+(pad+2)+'" y="'+(H-4)+'" fill="#facc15" font-size="11">premium ₹'+n(plo)+' → ₹'+n(phi)+'</text>';
  if(ei>=0){ const x=pad+ei*cw+cw/2; g+='<line x1="'+x+'" x2="'+x+'" y1="20" y2="'+(H-50)+'" stroke="#facc15" stroke-dasharray="4 3"/><rect x="'+(x-46)+'" y="20" width="92" height="20" rx="5" fill="#1c1a05" stroke="#facc15"/><text x="'+x+'" y="34" fill="#fde047" font-size="12" text-anchor="middle">Early watch</text>'; }
  if(bi>=0){ const x=pad+bi*cw+cw/2; g+='<rect x="'+(x-55)+'" y="44" width="110" height="20" rx="5" fill="#052e16" stroke="#22c55e"/><text x="'+x+'" y="58" fill="#86efac" font-size="12" text-anchor="middle">Breakout close</text>'; }
  return '<svg viewBox="0 0 '+W+' '+H+'" width="100%" style="background:#050c1a;border:1px solid #1e3a5f;border-radius:10px">'+g+'</svg>'; }
function before(){ const R=ST.rp; if(!R) return '<h3>🕰 Before the Move</h3><p class="sub">மேலே ஒரு contract-ஐ தொடுங்க — அது ஏறுவதற்கு முன் stock-ல் என்ன நடந்தது (tight range, volume, breakout) பார்க்கலாம்.</p>';
  if(!R.ok) return '<h3>🕰 Before the Move</h3><p class="sub">'+e(R.msg)+'</p>';
  const C=R.checks||{};
  return '<h3>🕰 Before the Move · <span class="'+(R.side==='CE'?'ce':'pe')+'" style="color:'+(R.side==='CE'?'#4ade80':'#f87171')+'">'+e(R.sym)+' '+n(R.strike,0)+' '+R.side+'</span></h3><div class="sub">Stock daily candles (மேலே) + option premium (மஞ்சள் கோடு) · Early watch = tight range + volume / level அருகில் முதலில் தெரிந்த நாள் · peak '+e(R.peak)+'</div>'+svgReplay(R)+
   '<div class="flow" style="margin-top:6px"><span>'+(C.tight?'✅':'❌')+' Tight range</span><span>'+(C.volume?'✅':'❌')+' Volume pickup</span><span>'+(C.level?'✅':'❌')+' Level breakout</span></div>'; }

function learn(D){ const L=D.learn; if(!L) return '<h3>🧠 Past Pattern Learning</h3><p class="sub">Option history சேர்ந்ததும் (evening) தானா கணக்கிடும்.</p>';
  const f=v=>v==null?'–':v+'%';
  return '<h3>🧠 Past Pattern Learning</h3><div class="sub">'+n(L.n,0)+' contract-days · premium '+L.x2+'× ஆனது '+L.fwd+' sessions-க்குள் = '+n(L.hits,0)+' ('+f(L.base)+' base rate) · ஒவ்வொரு pattern-க்கும் WITH vs WITHOUT — fail ஆனவையும் கணக்கில்</div>'+
   '<table><tr><th>Pattern (move-க்கு முன் நாள்)</th><th>WITH: days · 2X %</th><th>WITHOUT</th><th>Lift</th></tr>'+(L.stats||[]).map(s=>'<tr><td>'+e(s.label)+'</td><td>'+n(s.n_with,0)+' · <b class="'+((s.lift||0)>=1.3?'up':'')+'" style="color:'+((s.lift||0)>=1.3?'#4ade80':(s.lift||1)<.9?'#f87171':'#e2e8f0')+'">'+f(s.hit_with)+'</b></td><td>'+n(s.n_without,0)+' · '+f(s.hit_without)+'</td><td>'+(s.lift==null?'–':s.lift+'×')+'</td></tr>').join('')+'</table>'+
   '<div style="margin-top:6px"><b>Combos:</b> '+Object.entries(L.combos||{}).map(([k,v])=>'<span class="pill" style="border-color:#38bdf8;margin:2px;padding:2px 8px">'+e(k)+': '+n(v.n,0)+' days · '+f(v.hit)+'</span>').join('')+'</div>'+
   '<div class="sub" style="margin-top:4px">'+e(L.oi||'')+'</div>'+
   '<details style="margin-top:6px"><summary><b>🏆 Winners ('+(L.wins||[]).length+') · ❌ Same shape but FAILED ('+(L.fails||[]).length+')</b></summary><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:8px">'+
   '<div>'+(L.wins||[]).slice(0,15).map(w=>'<div>✅ '+e(w.sym)+' '+n(w.strike,0)+' '+w.side+' · '+e(w.date)+' ₹'+n(w.prem)+' → ₹'+n(w.peak)+' ('+w.x+'×)</div>').join('')+'</div>'+
   '<div>'+(L.fails||[]).slice(0,15).map(w=>'<div>❌ '+e(w.sym)+' '+n(w.strike,0)+' '+w.side+' · '+e(w.date)+' ₹'+n(w.prem)+' → max ₹'+n(w.peak)+' ('+w.x+'×)</div>').join('')+'</div></div></details>'; }

function watch(D){ const W=D.watch||[], R=D.record||{};
  return '<h3>🔭 Early Jackpot Watchlist <span class="stg" style="border-color:#eab308;color:#fde047">NOT TRIGGERED = entry இல்லை</span></h3><div class="sub">பழைய winners மாதிரி shape இப்போ உருவாகும் stocks · 🟡 FORMING → 🟠 ALMOST READY → 🟢 CONFIRMED → 🔵 BEST SETUP</div>'+
   (W.length?'<div style="overflow:auto"><table><tr><th>Contract</th><th>Pattern</th><th>To level</th><th>Have</th><th>Waiting for</th><th>Stage</th></tr>'+W.map(w=>'<tr><td>'+e(w.sym)+' '+(w.strike!=null?n(w.strike,0):'')+' <span class="pill '+(w.side==='CE'?'ce':'pe')+'">'+w.side+'</span><br><small class="sub">'+e(w.sector||'')+' · '+(w.pct>=0?'+':'')+n(w.pct)+'%</small></td><td>'+e(w.pattern)+'</td><td>'+(w.to_level==null?'–':n(w.to_level)+'%')+'</td>'+
    '<td style="font-size:12px">'+[['tight','Tight'],['vol','Vol'],['near','Level'],['sector','Sector']].map(([k,t])=>(w.have[k]?'✅':'▫️')+t).join(' ')+'</td><td><span class="stg" style="border-color:#eab308;color:#fde047">'+e(w.wait.join(' · '))+'</span></td>'+
    '<td><span class="stg" style="border-color:'+SC[w.stage][1]+';color:'+SC[w.stage][1]+'">'+SC[w.stage][0]+' '+e(w.stage)+'</span>'+(w.best?'<div style="font-size:12px">Entry '+n(w.best.entry)+' · SL '+n(w.best.sl)+' · T '+(w.best.targets||[]).map(x=>n(x)).join('/')+'</div>':'')+'</td></tr>').join('')+'</table></div>':'<p class="sub">Market நேரத்தில் (Sector Radar live data) மட்டும் — இப்போ இல்லை.</p>')+
   '<div class="flow mb" style="margin-top:8px"><span>● Watching</span><span>→</span><span>● 15m close</span><span>→</span><span>● Strike check</span><span>→</span><span>● Best Setups</span></div>'+
   '<div><b>📒 Self-learning record</b> (watchlist names ≥ 3% move within 5 sessions): '+(Object.keys(R).length?Object.entries(R).map(([k,v])=>'<span class="stg" style="border-color:'+((SC[k]||['','#64748b'])[1])+';margin:2px">'+e(k)+' '+v.hit+'% (n '+v.n+')</span>').join(''):'<span class="sub">இன்னும் record இல்லை — ஒவ்வொரு மாலையும் watchlist save ஆகி அடுத்த நாட்களில் சரிபார்க்கப்படும்</span>')+'</div>'; }

function voice(D){ (D.watch||[]).filter(w=>w.stage==='CONFIRMED'||w.stage==='BEST SETUP').forEach(w=>{ const k=w.sym+'|'+w.side+'|'+w.stage; if(ST.said.has(k)) return; ST.said.add(k);
  try{ speechSynthesis.speak(new SpeechSynthesisUtterance(`${w.sym} ${w.side==='CE'?'call':'put'} ${w.stage==='BEST SETUP'?'best setup':'confirmed'}`)); }catch(_){} }); }

function render(D){ ST.d=D; if(!D.ok){ P.innerHTML='<div class="mb">'+e(D.msg||'error')+'</div>'; return; }
  P.innerHTML='<div class="mb" style="border-color:#22c55e">'+movers(D)+'</div><div class="mb" style="border-color:#a855f7">'+before()+'</div>'+
   '<div class="mb" style="border-color:#eab308">'+watch(D)+'</div><div class="mb">'+learn(D)+'</div>'+
   '<div class="mb" style="text-align:center;font-weight:800">PAPER MODE · '+e(D.note||'')+' · job: '+e((D.state||{}).last_msg||'–')+'</div>';
  P.querySelectorAll('.fb').forEach(b=>b.onclick=()=>{ ST.side=b.dataset.side; load(); });
  P.querySelectorAll('tr[data-tk]').forEach(r=>r.onclick=()=>replay(r.dataset.tk));
  voice(D); }
async function replay(tk){ ST.sel=tk; try{ const r=await fetch('/api/momentum/replay?token='+encodeURIComponent(tk),{credentials:'same-origin'}); ST.rp=await r.json(); }catch(err){ ST.rp={ok:false,msg:err.message}; } render(ST.d); }
let BUSY=false;
async function load(){ if(BUSY) return; BUSY=true;                  /* v266: one fetch at a time · 25 s timeout · last data stays · never blank */
  if(!P.innerHTML.trim()) P.innerHTML='<div class="mb">🚀 KRT Momentum ஏற்றுகிறது…</div>';
  const ac=new AbortController(), to=setTimeout(()=>ac.abort(),25000);
  try{ const r=await fetch('/api/momentum?side='+ST.side,{credentials:'same-origin',signal:ac.signal}); const D=await r.json();
    try{ render(D); }catch(er){ P.innerHTML='<div class="mb">Momentum render error: '+e(er.message)+'</div>'; }
    if(!ST.sel&&D.movers&&D.movers.length) replay(D.movers[0].token); }
  catch(err){ if(ST.d){ try{ render(ST.d); }catch(_){} P.insertAdjacentHTML('afterbegin','<div class="mb">⏳ server மெதுவா பதில் — கடைசி data</div>'); }
    else P.innerHTML='<div class="mb">Momentum load error: '+e(err.message)+' — சில நொடியில் மறுபடி</div>'; }
  finally{ clearTimeout(to); BUSY=false; } }
new MutationObserver(()=>{ if(!P.hidden){ if(ST.d&&!P.innerHTML.trim()) try{ render(ST.d); }catch(_){} load(); } }).observe(P,{attributes:true,attributeFilter:['hidden']});
setInterval(()=>{ if(!P.hidden) load(); },20000);
window.KRT_MOMENTUM={load,render,replay};
})();
