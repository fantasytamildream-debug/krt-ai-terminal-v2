/* FOOTDEX v246 — Order Flow & Options screen (inside the KRT FOOTDEX tab). PAPER ONLY.
   Order flow = ESTIMATED from Angel snap quotes (never exchange-verified). Scores = rule agreement, never win %.
   Layout order: header · connection · search · instruments · timeframe · signal card · strike/premium · range/SL/targets ·
   win & 4X rates · paper button · break line · candles · numeric footprint · volume profile · delta/CVD · strategies ·
   OI & gamma · absorption & traps · risk · backtest · history. */
(()=>{
'use strict';
const panel=document.getElementById('p-footdex'), strip=document.getElementById('fd-rising');
if(!panel||!strip)return;
const $=id=>document.getElementById('fd-'+id);
const e=v=>String(v??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]));
const n=x=>x==null||x===''||!isFinite(x)?'–':Number(x).toLocaleString('en-IN',{maximumFractionDigits:2});
const k=x=>x==null||!isFinite(x)?'–':Math.abs(x)>=1e7?(x/1e7).toFixed(2)+'Cr':Math.abs(x)>=1e5?(x/1e5).toFixed(2)+'L':Math.abs(x)>=1e3?(x/1e3).toFixed(1)+'k':String(Math.round(x));
const money=x=>x==null||!isFinite(x)?'–':(x<0?'−₹':'₹')+n(Math.abs(x));
const time=t=>t?new Date(t*1000).toLocaleTimeString('en-GB',{hour12:false,timeZone:'Asia/Kolkata'}):'–';
const col=x=>x>0?'up':x<0?'dn':'';
const pct=x=>x==null?'–':n(x)+'%';
const ls={get(k,d){try{const v=localStorage.getItem('fdx_'+k);return v==null?d:JSON.parse(v)}catch(_){return d}},set(k,v){try{localStorage.setItem('fdx_'+k,JSON.stringify(v))}catch(_){}}};
const ST={auto:ls.get('auto',true),fpv:ls.get('fpv','simple'),sym:ls.get('sym','NIFTY'),tf:ls.get('tf','5'),strat:'ALL',zoom:ls.get('zoom',1),fav:ls.get('fav',[]),replay:null,
  alerts:ls.get('alerts',{sound:true,vib:true,notif:false,flash:true}),boot:true,d:null,fp:null,oi:null,oiT:0,bt:null,uni:[]};
const QUICK=['NIFTY','BANKNIFTY','SENSEX','FINNIFTY','MIDCPNIFTY'];
const CARDC={'STRONG BUY':'green','BUY':'green','STRONG SELL':'red','SELL':'red','PRE-ALERT':'yellow','WAIT FOR CONFIRMATION':'yellow',
  'FALSE BREAKOUT':'purple','EXIT NOW':'purple','NO TRADE':'grey'};
const CARDTA={'STRONG BUY':'பல விதிகள் ஒன்றாக வாங்கும் பக்கம் — CE வாங்கலாம் (paper).','BUY':'வாங்கும் setup உறுதி — CE (paper).',
  'STRONG SELL':'பல விதிகள் ஒன்றாக விற்கும் பக்கம் — PE வாங்கலாம் (paper).','SELL':'விற்கும் setup உறுதி — PE (paper).',
  'PRE-ALERT':'Setup உருவாகிறது — இது entry இல்லை.','WAIT FOR CONFIRMATION':'நிபந்தனைகள் பாதி நிறைவு — 5 நிமிஷ close-க்கு காத்திருக்கவும்.',
  'FALSE BREAKOUT':'Breakout தோல்வி — chase வேண்டாம்.','EXIT NOW':'எதிர் அழுத்தம் வந்துள்ளது — paper trade-ஐ வெளியேற பரிசீலிக்கவும்.',
  'NO TRADE':'இப்போ இந்த symbol-ல் சரியான வாய்ப்பு இல்லை — கீழே உள்ள lines-ஐ பார்த்து காத்திரு, அல்லது வேறு நல்ல setup-ஐ தொடு.'};
panel.innerHTML='<style>'+
'#p-footdex{color:#e2ecf7;background:#071120;border-radius:16px;padding:12px;font:14.5px/1.5 system-ui,"Noto Sans Tamil",sans-serif;max-width:100%;box-sizing:border-box}'+
'#p-footdex *{box-sizing:border-box}#p-footdex h2{font-size:22px;margin:0}#p-footdex h3{font-size:16px;margin:0 0 6px;color:#f4f8fd}'+
'#p-footdex small,.fdh{color:#8fa6bf;font-size:12.5px}#p-footdex .up{color:#4ade80}#p-footdex .dn{color:#f87171}#p-footdex .yl{color:#facc15}#p-footdex .pu{color:#c084fc}#p-footdex .bl{color:#60a5fa}'+
'#p-footdex .box{background:#0c1a2e;border:1px solid #1f3654;border-radius:14px;margin-top:10px;padding:11px;overflow:hidden}'+
'#p-footdex .row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between}'+
'#p-footdex .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:8px}'+
'#p-footdex .kv{background:#0a1526;border:1px solid #1d3350;border-radius:10px;padding:7px 9px}#p-footdex .kv small{display:block;font-size:11.5px}#p-footdex .kv b{font-size:18px;font-variant-numeric:tabular-nums}'+
'#p-footdex button,#p-footdex select,#p-footdex input{background:#12284a;color:#e2f0fc;border:1px solid #33557a;border-radius:9px;padding:7px 10px;font-size:13.5px;cursor:pointer}'+
'#p-footdex button.on{background:#2563eb;border-color:#60a5fa}#p-footdex button:disabled{opacity:.45;cursor:default}'+
'#p-footdex .chips{display:flex;gap:6px;overflow-x:auto;padding-bottom:2px}#p-footdex .chips button{white-space:nowrap;font-weight:700}'+
'#p-footdex .card{border:3px solid;border-radius:16px;padding:13px;margin-top:10px}#p-footdex .card .st{font-size:30px;font-weight:900;letter-spacing:.5px}'+
'.fd-green{border-color:#22c55e!important;background:#08251a}.fd-red{border-color:#ef4444!important;background:#2a0c12}.fd-yellow{border-color:#eab308!important;background:#272006}'+
'.fd-purple{border-color:#a855f7!important;background:#200f36}.fd-grey{border-color:#475569!important;background:#0f1a2a}'+
'.t-green{color:#4ade80}.t-red{color:#f87171}.t-yellow{color:#facc15}.t-purple{color:#c084fc}.t-grey{color:#94a3b8}'+
'#p-footdex .flash{animation:fdxf 1s ease-in-out infinite}@keyframes fdxf{50%{box-shadow:0 0 0 6px rgba(168,85,247,.55)}}'+
'#p-footdex .fd-best{background:#f97316;color:#1a0b00;font-weight:900;border-radius:999px;padding:1px 8px;box-shadow:0 0 10px #f97316;animation:fdglow 1.4s ease-in-out infinite}'+
'#p-footdex .fd-good{background:#16a34a;color:#03140a;font-weight:900;border-radius:999px;padding:1px 8px;box-shadow:0 0 8px #22c55e}'+
'@keyframes fdglow{50%{box-shadow:0 0 20px #fb923c}}'+
'#p-footdex .fd-pkbest{box-shadow:0 0 0 1px #f97316,0 0 14px rgba(249,115,22,.45)}#p-footdex .fd-pkgood{box-shadow:0 0 0 1px #16a34a}'+
'#p-footdex .fd-lights{display:inline-flex;gap:3px}#p-footdex .fd-lights i{width:10px;height:10px;border-radius:50%;display:inline-block}'+
'#p-footdex .fd-lights .lg{background:#22c55e;box-shadow:0 0 6px #22c55e}#p-footdex .fd-lights .lb{background:#f97316;box-shadow:0 0 7px #f97316}#p-footdex .fd-lights .lo{background:#334155}'+
'#p-footdex .fd-pkw{display:flex;gap:4px;align-items:stretch;margin:4px 0}#p-footdex .fd-pkw .fd-pk{margin:0!important}'+
'#p-footdex .fd-side{min-width:52px;border-radius:9px;font-weight:900;font-size:13px;line-height:1.15;padding:4px 2px}#p-footdex .fd-side.ce{background:#052e16;border:2px solid #22c55e;color:#bbf7d0}#p-footdex .fd-side.pe{background:#2a0a0a;border:2px solid #ef4444;color:#fecaca}'+
'#p-footdex .fd-blink i.lb,#p-footdex .fd-blink i.lg{animation:fdbl .55s steps(2,start) infinite}@keyframes fdbl{50%{opacity:.15;box-shadow:none}}'+
'#p-footdex .fd-jk{text-align:left;font-weight:900;font-size:15px;padding:8px 12px;border-radius:12px;animation:fdglow 1s ease-in-out infinite}#p-footdex .fd-jk.up{background:linear-gradient(90deg,#14532d,#a16207);border:2px solid #facc15;color:#fff}#p-footdex .fd-jk.dn{background:linear-gradient(90deg,#7f1d1d,#450a0a);border:2px solid #ef4444;color:#fff}'+
'#p-footdex .fd-sec{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:3px 12px;margin-top:4px}#p-footdex .fd-sec1{display:grid;grid-template-columns:118px 1fr 38px 52px;align-items:center;gap:6px;font-size:12px;padding:2px 0;border-bottom:1px solid #15243a}'+
'#p-footdex .fd-sec1 .nm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:700}#p-footdex .fd-sec1 .bar{height:7px;background:#1e293b;border-radius:4px;overflow:hidden}#p-footdex .fd-sec1 .bar i{display:block;height:100%}#p-footdex .fd-sec1 .pc{font-weight:800;text-align:right}#p-footdex .fd-sec1 .ch{text-align:right}'+
'#p-footdex .fd-mood{display:flex;gap:10px;align-items:center;border:2px solid;border-radius:12px;padding:6px 10px;margin:0 0 8px;background:#0b1626}#p-footdex .fd-mood .em{font-size:38px;line-height:1}'+
'#p-footdex.fd-flup{box-shadow:inset 0 0 0 4px #22c55e;animation:fdflu .5s steps(2,start) 8}#p-footdex.fd-fldn{box-shadow:inset 0 0 0 4px #ef4444;animation:fdfld .5s steps(2,start) 8}@keyframes fdflu{50%{box-shadow:inset 0 0 0 4px transparent}}@keyframes fdfld{50%{box-shadow:inset 0 0 0 4px transparent}}'+
'#p-footdex .fd-wait{border:2px solid #38bdf8;border-radius:12px;padding:8px 10px;margin-top:8px;background:#071a2e}#p-footdex .fd-cd{font-size:22px;font-weight:900;color:#fbbf24}'+
'#p-footdex .fd-board{position:absolute;right:78px;top:72px;z-index:3;max-width:300px;background:rgba(7,17,32,.88);border:2px solid #334155;border-radius:10px;padding:5px 8px;font-size:12px;line-height:1.45}'+
'#p-footdex .fd-bo{display:flex;flex-direction:column;gap:5px;margin:0 0 8px}#p-footdex .fd-bo1{text-align:left;font-weight:800;font-size:14px;padding:7px 10px;border-radius:10px;animation:fdglow 1.4s ease-in-out infinite}'+
'#p-footdex .fd-bo1.up{background:#052e16;border:2px solid #22c55e;color:#bbf7d0}#p-footdex .fd-bo1.dn{background:#2a0a0a;border:2px solid #ef4444;color:#fecaca}'+
'#p-footdex .meter{display:flex;height:24px;border-radius:8px;overflow:hidden;border:1px solid #334155}#p-footdex .meter div{display:flex;align-items:center;justify-content:center;font-weight:800;color:#04130b;font-size:12.5px;min-width:0;white-space:nowrap;overflow:hidden}'+
'#p-footdex .pill{display:inline-block;border-radius:999px;padding:1px 9px;font-size:12px;font-weight:700;border:1px solid currentColor}'+
'#p-footdex .big{font-size:22px;font-weight:800}#p-footdex .warn{background:#3a2a05;border:1px solid #eab308;color:#fde68a;border-radius:10px;padding:8px;font-weight:700}'+
'#p-footdex .delay{background:#3b0d12;border:2px solid #ef4444;color:#fecaca;border-radius:10px;padding:8px;font-weight:800;text-align:center}'+
'#p-footdex details.box>summary{cursor:pointer;font-weight:800;font-size:15.5px}'+
'#p-footdex .scroll{overflow:auto}#p-footdex table{border-collapse:collapse;width:100%;font:12.5px/1.4 ui-monospace,monospace}'+
'#p-footdex td,#p-footdex th{padding:5px 7px;text-align:right;white-space:nowrap;border-bottom:1px solid #1f3550}#p-footdex th{position:sticky;top:0;background:#10233a;color:#9db4ca}'+
'#p-footdex td:first-child,#p-footdex th:first-child{text-align:left}#p-footdex .w1 td:first-child{white-space:normal;min-width:150px;max-width:230px}#p-footdex .pass{color:#4ade80;font-weight:800}#p-footdex .fail{color:#f87171;font-weight:800}'+
'#p-footdex .fp{display:flex;font:12px/1 ui-monospace,monospace;min-width:max-content}#p-footdex .fp .col{border-left:1px solid #1d3350;padding:0 2px}'+
'#p-footdex .fp .c{display:flex;height:var(--h,18px);align-items:center}#p-footdex .fp .c span{width:var(--w,46px);text-align:center;padding:0 2px;border-radius:3px;margin:1px}'+
'#p-footdex .fp .poc{outline:2px solid #facc15;outline-offset:-1px;border-radius:4px}#p-footdex .fp .ps{position:sticky;left:0;background:#071120;z-index:2;min-width:84px}'+
'#p-footdex .fp .ps .c{justify-content:flex-start;position:relative}#p-footdex .fp .ps .vb{position:absolute;left:0;top:2px;bottom:2px;background:#1d4ed8;opacity:.55;border-radius:2px}'+
'#p-footdex .fp .ps .c b{position:relative;font-weight:600;padding-left:3px}#p-footdex .fp .hd{height:30px;display:flex;align-items:center;justify-content:center;font-weight:700}'+
'#p-footdex .fp .ft{font-size:11px;color:#a5b8cc;text-align:center;padding:2px 0;border-top:1px solid #1d3350}'+
'#p-footdex .arrow{font-weight:900;border-radius:6px;padding:1px 6px}'+
'#fd-rising button{width:100%;text-align:left;margin:6px 0;line-height:1.6;background:#13294a;color:#e2f0fc;border:1px solid #33557a;border-radius:9px;padding:8px;font-size:13px;cursor:pointer}'+
'.fdx-badge{background:#a855f7;color:#fff;border-radius:999px;padding:0 7px;margin-left:6px;font-size:11px;font-weight:800}'+
'@media (max-width:600px){#p-footdex .card .st{font-size:25px}#p-footdex .kv b{font-size:16px}}'+
'</style>'+
'<div class="row"><h2>FOOTDEX <span style="color:#4ade80">Order Flow</span></h2><span class="pill yl">PAPER MODE · ESTIMATED FLOW</span></div>'+
'<div id="fd-conn" class="box" style="padding:8px"></div>'+
'<div class="box" style="padding:8px"><input id="fd-q" list="fd-ql" placeholder="🔍 Search stocks, indices & futures (F&O / MCX)" style="width:100%" autocomplete="off"><datalist id="fd-ql"></datalist>'+
'<div class="chips" id="fd-quick" style="margin-top:8px"></div><div class="row" style="margin-top:8px"><span class="chips" id="fd-tf"></span>'+
'<span class="fdh">Alerts <button id="fd-a-sound">🔊</button><button id="fd-a-vib">📳</button><button id="fd-a-notif">🔔</button><button id="fd-a-flash">✨</button></span></div></div>'+
'<div id="fd-picks"></div><div id="fd-card"></div><div id="fd-break"></div><div id="fd-edge"></div><div id="fd-candles"></div><div id="fd-fp"></div><div id="fd-vp"></div><div id="fd-dstat"></div>'+
'<div id="fd-strat"></div><div id="fd-oi"></div><div id="fd-det"></div><div id="fd-risk"></div><div id="fd-bt"></div><div id="fd-hist"></div><p class="fdh" id="fd-foot"></p>';
/* ───────── helpers ───────── */
const kv=(a,b,c='')=>'<div class="kv"><small>'+e(a)+'</small><b class="'+c+'">'+b+'</b></div>';
const OPEN=new Set(ls.get('open',['oi'])), SHUT=new Set();
const sec=(id,t,b,def)=>'<details class="box" data-k="'+id+'"'+((OPEN.has(id)||(def&&!SHUT.has(id)))?' open':'')+'><summary>'+t+'</summary><div style="margin-top:8px">'+b+'</div></details>';
panel.addEventListener('click',ev=>{ const b=ev.target.closest&&ev.target.closest('.fd-go'); if(b&&b.dataset.s&&!b.onclick){ ev.preventDefault(); pick(b.dataset.s); } });
panel.addEventListener('toggle',ev=>{const t=ev.target,id=t&&t.dataset&&t.dataset.k;if(!id)return;if(t.open){OPEN.add(id);SHUT.delete(id);if(id==='oi')loadOI(true);if(id==='bt')loadBT()}else{OPEN.delete(id);SHUT.add(id)}ls.set('open',[...OPEN])},true);
function setH(el,h){ if(el&&el._h!==h){ const sx=[...el.querySelectorAll('.scroll')].map(x=>[x.scrollLeft,x.scrollTop]); el._h=h; el.innerHTML=h; [...el.querySelectorAll('.scroll')].forEach((x,i)=>{if(sx[i]){x.scrollLeft=sx[i][0];x.scrollTop=sx[i][1]}}); } }
const tbl=(h,rows,cls='')=>'<div class="scroll" style="max-height:380px"><table class="'+cls+'"><thead><tr>'+h.map(x=>'<th>'+e(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>';
const tr=xs=>'<tr>'+xs.map(x=>'<td>'+x+'</td>').join('')+'</tr>';
async function post(url,body){ const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}); return r.json(); }
/* ───────── 3 connection ───────── */
function connHTML(d){ const P=d.pro||{}, L=P.latency||{}, S=(d.insight||{}).scanner||{};
  const ws=P.ws||'–', wc=ws==='CONNECTED'?'up':ws==='STARTING'?'yl':'dn';
  return (P.data_delay?'<div class="delay">⚠ DATA DELAY — '+e(P.delay_why||(n(P.data_age)+' s'))+' · புதிய entry நிறுத்தம்</div>':
          P.quiet?'<div class="fdh" style="text-align:center">🟢 Feed OK · '+e(ST.sym)+' விலை '+n(P.data_age)+' s-ஆக மாறவில்லை (quiet) — இது delay இல்லை</div>':'')+
   '<div class="grid">'+kv('WebSocket','<span class="'+wc+'">'+e(ws)+'</span>')+kv('Exchange time',time(L.exchange_time))+kv('Last tick',time(L.last_tick))+
   kv('Feed latency',L.feed_ms==null?'–':n(L.feed_ms)+' ms')+kv('Processing',L.proc_ms==null?'–':n(L.proc_ms)+' ms')+
   kv('Data age',P.data_age==null?'–':n(P.data_age)+' s'+(P.quiet?' (quiet)':''),P.data_delay?'dn':'')+kv('Data quality',e(S.quality||'–'))+'</div>'+
   '<small>'+e(S.feed||'')+' · live '+n(S.scanning)+'/'+n(S.tapes)+' futures'+(S.missing&&S.missing.length?' · missing '+e(S.missing.join(', ')):'')+'</small>'; }
/* ───────── 5 / 6 instruments + timeframe ───────── */
function quickHTML(){ const uni=ST.uni, stocks=uni.filter(x=>x[1]==='Stock').map(x=>x[0]), mcx=uni.filter(x=>x[1]==='MCX').map(x=>x[0]);
  const b=s=>'<button class="'+(ST.sym===s?'on':'')+'" data-s="'+e(s)+'">'+e(s)+'</button>';
  return QUICK.map(b).join('')+
   '<select id="fd-stk"><option value="">Stocks ▾ ('+stocks.length+')</option>'+stocks.map(s=>'<option'+(ST.sym===s?' selected':'')+'>'+e(s)+'</option>').join('')+'</select>'+
   '<select id="fd-mcx"><option value="">Commodities ▾</option>'+mcx.map(s=>'<option'+(ST.sym===s?' selected':'')+'>'+e(s)+'</option>').join('')+'</select>'+
   '<select id="fd-fav"><option value="">★ Favourites ('+ST.fav.length+')</option>'+ST.fav.map(s=>'<option>'+e(s)+'</option>').join('')+'</select>'+
   '<button id="fd-star" title="add/remove favourite">'+(ST.fav.includes(ST.sym)?'★':'☆')+' '+e(ST.sym)+'</button>'+
   '<button id="fd-auto" class="'+(ST.auto?'on':'')+'" title="நானே தேடி CE 5 / PE 5 கொடுக்கும்">🎯 Auto CE/PE picks</button>'; }
/* v253 timeframes: 1m 3m 5m 15m 30m 1h 1D — candle start aligned like Angel (NSE 09:15, MCX 09:00, daily IST midnight) */
const TFS=['1','3','5','15','30','60','D'], tfl=t=>t==='60'?'1h':t==='D'?'1D':t+'m';
function tsec(){ return ST.tf==='D'?86400:ST.tf==='60'?3600:+ST.tf*60; }
function bt(t){ const s=tsec(), ti=t+19800; if(s<=900) return Math.floor(t/s)*s+19800; const o=ST.tf==='D'?0:(((CH.data||{}).contract||{}).exch==='MCX'?32400:33300); return ti-(((ti-o)%s)+s)%s; }
function tfHTML(){ return TFS.map(t=>'<button class="'+(ST.tf===t?'on':'')+'" data-tf="'+t+'">'+tfl(t)+'</button>').join(''); }
function pick(s){ if(!s) return; s=String(s).toUpperCase().trim(); if(!/^[A-Z0-9&_-]{1,32}$/.test(s)) return; ST.sym=s; ls.set('sym',s); ST.fp=null; ST.oi=null; ST.oiT=0; ST.replay=null; renderQuick(); refresh(); }
function renderQuick(){ setH($('quick'),quickHTML()); setH($('tf'),tfHTML());
  $('quick').querySelectorAll('button[data-s]').forEach(b=>b.onclick=()=>pick(b.dataset.s));
  ['stk','mcx','fav'].forEach(id=>{const s=$(id); if(s) s.onchange=()=>pick(s.value)});
  const au=$('auto'); if(au) au.onclick=()=>{ ST.auto=!ST.auto; ls.set('auto',ST.auto); renderQuick(); if(ST.d){ setH($('picks'),picksHTML(ST.d)); bindPicks(); if(ST.auto) $('picks').scrollIntoView({behavior:'smooth',block:'start'}); } };
  const st=$('star'); if(st) st.onclick=()=>{ const i=ST.fav.indexOf(ST.sym); i<0?ST.fav.push(ST.sym):ST.fav.splice(i,1); ls.set('fav',ST.fav); renderQuick(); };
  $('tf').querySelectorAll('button').forEach(b=>b.onclick=()=>{ST.tf=b.dataset.tf;ls.set('tf',ST.tf);ST.fp=null;ST.replay=null;renderQuick();refresh()}); }
/* ───────── 7-12 signal card ───────── */
function cardHTML(d){ const P=d.pro||{}, C=P.card||{status:'NO TRADE'}, r=d.live&&d.live.symbol===ST.sym?d.live:null, I=d.insight||{}, D=I.detail||{};
  const c=CARDC[C.status]||'grey', fl=ST.alerts.flash&&r&&/BUY|SELL|EXIT/.test(C.status)?' flash':'';
  const arrow=/BUY/.test(C.status)?'▲ ':/SELL/.test(C.status)?'▼ ':'';
  let h='<div class="card fd-'+c+fl+'"><div class="row"><small>'+e(ST.sym)+' FUT · '+e(P.contract||'')+' · '+tfl(ST.tf)+' view · signals on 5m close · '+time(Date.now()/1000)+' IST</small>'+
    '<span class="pill yl">PAPER · NO LIVE ORDER</span></div>'+
    '<div class="row"><div class="st t-'+c+'">'+arrow+(C.status==='NO TRADE'?'⏸ காத்திரு · NO TRADE':e(C.status))+(C.delay?' · DATA DELAY':'')+'</div>'+
    (r?'<div class="big">'+e(r.symbol)+' '+n(r.strike)+' '+e(r.side)+' / '+e(r.expiry)+'</div>':'')+'</div>';
  if(r){ const why=[]; const t=r.tests||{}; Object.keys(t).forEach(x=>{if(t[x]) why.push(x.replace(/_/g,' '))});
    (P.detections||[]).filter(x=>x.on&&x.side===r.side).slice(0,4).forEach(x=>why.push(x.k));
    h+='<div>'+e(r.strategy||'')+' · '+e(r.setup||'')+(why.length?' · '+e(why.slice(0,6).join(' · ')):'')+'</div>'+
    '<div class="grid" style="margin-top:8px">'+kv('Premium (LTP)',money(r.ltp))+kv('Buying range',money(r.trigger)+' – '+money(r.ceiling))+
    kv('Stoploss'+(r.trail_n?' (trailed)':''),money(r.sl),'dn')+(r.targets||[]).map((x,i)=>kv('T'+(i+1)+(r.target_no===i+1?' · EXIT':' (projection)'),money(x),'up')).join('')+
    kv('Lots × qty',n(r.lots||1)+' × '+n((r.lot||0)/(r.lots||1)))+kv('Capital',money((r.ceiling||0)*(r.lot||0)+(r.fees||0)))+kv('Risk',money(r.risk))+
    kv('R:R (T1)',n(r.rr))+kv('Score',n(r.score)+'/100')+(r.entry?kv('Entry',money(r.entry)):'')+(r.mark!=null?kv('Running P&L',money(r.mark),col(r.mark)):'')+'</div>';
    const ps=(P.paper_stats||{}).strategies||{}, pm=ps[r.strategy]||{}, bt=((P.backtest||{}).strategies||{})[r.strategy]||{};
    h+='<div class="grid" style="margin-top:8px">'+kv('Past win rate (paper)',pm.n?pct(pm.win_pct)+' <small>n='+pm.n+(pm.n<30?' · INSUFFICIENT':'')+'</small>':'— No history')+
      kv('4× premium (paper)',pm.n?pct(pm.x4)+' <small>2× '+pct(pm.x2)+' · 3× '+pct(pm.x3)+'</small>':'— No history')+
      kv('Backtest win (VP-only)',bt.n?pct(bt.win_pct)+' <small>n='+bt.n+(bt.n<30?' · INSUFFICIENT':'')+'</small>':'— Not run')+'</div>'+
    '<div class="row" style="margin-top:8px"><button id="fd-pt" '+(r.status==='CONFIRMED'?'':'disabled')+'>📝 Paper trade now</button><button id="fd-px" '+(r.status==='ACTIVE'?'':'disabled')+'>⏹ Exit paper trade</button>'+
    '<button id="fd-tg">📋 Copy Telegram</button></div>'+
    (C.exit_why&&C.exit_why.length?'<div class="warn" style="margin-top:8px">EXIT NOW · '+e(C.exit_why.join(' · '))+'</div>':'')+
    '<small>Option prices in ₹ (live bid/ask) · futures levels in points · '+(r.status==='CONFIRMED'?'ask ₹'+n(r.trigger)+' தொட்டால் தானாக paper entry · expires '+time(r.until):'Paper entry '+time(r.entered))+'</small>';
    h+=easyHTML(r);
    const W=(I.call||{}).why; if(W) h+='<p style="margin:8px 0 0">'+e(W.ta)+'</p>';
  } else {
    const W=D.why_no||{reasons:[]}, BI=P.block_info||{}, G=CH.guide, BD=G&&G.ok?G.board:null, PK=I.picks||{};
    h+='<div style="font-size:16px;margin-top:4px">'+e(CARDTA[C.status]||'')+'</div>'+
      (C.status==='PRE-ALERT'?(I.prealerts||[]).filter(p=>p.symbol===ST.sym).slice(0,3).map(p=>'<div class="yl">⏳ '+e(p.k)+' · '+e(p.side)+' — '+e(p.ta)+'</div>').join(''):'');
    if(BI.code) h+='<div class="fd-wait" style="border-color:#f59e0b"><b>🔒 Entry இப்போ நிறுத்தம்</b><div style="font-size:15px">'+e(BI.ta)+'</div>'+
      (BI.until?'<div class="fd-cd" data-until="'+BI.until+'">'+cd(BI.until)+'</div>':'')+
      '<div class="fdh">இன்று: '+BI.trades+'/'+BI.max_trades+' trades · net '+money(BI.net)+' · மீதி risk '+money(BI.risk_left)+'</div></div>';
    else if(BI.warn) h+='<div class="fd-wait" style="border-color:#f59e0b"><b>'+e(BI.warn)+'</b></div>';
    /* அடுத்து என்ன? — the two lines + historical reach */
    const pv=(BD&&BD.mode==='WAIT'?BD.pre:[])||[];
    h+='<div class="fd-wait"><b>🧭 அடுத்து என்ன செய்யணும்?</b>'+(pv.length?pv.map(p=>'<div style="margin-top:4px"><b class="'+(p.side==='UP'?'up':'dn')+'">'+e(p.ta)+' → '+p.opt+'</b><div class="fdh">'+p.targets.map(t=>'T'+t.k+' '+n(t.price)+(t.p!=null?' ('+t.p+'%)':'')).join(' · ')+' · SL '+n(p.sl)+(p.n?' · history n='+p.n:'')+'</div></div>').join(''):
        (G&&G.ok?'<div>'+e(G.head)+'</div>':'<div class="fdh">Guide loading…</div>'))+
      (PK.mood?'<div style="margin-top:4px">'+PK.mood.emoji+' Market mood <b style="color:'+PK.mood.color+'">'+e(PK.mood.mood)+'</b> — '+e(PK.mood.ta)+'</div>':'');
    const nx=[...(PK.ce||[]),...(PK.pe||[])].filter(r=>r.tier!=='WATCH'&&r.symbol!==ST.sym).sort((a,b)=>(a.tier==='BEST'?0:1)-(b.tier==='BEST'?0:1)||b.rank-a.rank).slice(0,3);
    if(nx.length) h+='<div style="margin-top:6px"><b>👉 இப்போ நல்ல setups (வேறு symbols):</b><div class="chips" style="margin-top:3px">'+nx.map(r=>'<button class="fd-go" data-s="'+e(r.symbol)+'" style="padding:3px 9px">'+(r.tier==='BEST'?'🔥':'✅')+' '+e(r.symbol)+' <span class="'+(r.side==='CE'?'up':'dn')+'">'+r.side+'</span> '+r.lit+'/9</button>').join('')+'</div></div>';
    h+='</div><details style="margin-top:6px"><summary><b>❓ ஏன் call இல்லை? ('+(W.reasons||[]).length+')</b></summary>'+(W.reasons||[]).map(x=>'<div>• '+e(x)+'</div>').join('')+(W.need&&W.need.length?'<small>இன்னும் தேவை: '+e(W.need.join(' · '))+'</small>':'')+'</details>';
  }
  const S=P.score; if(S){ const blk=S.block&&P.block_info&&P.block_info.code;
    h+='<div class="row" style="margin-top:8px"><span>Setup quality <b class="'+(S.block?'dn':S.score>=70?'up':S.score>=60?'yl':'')+'">'+n(S.score)+'/100</b> · '+
      (S.block?'<b class="dn">🔒 '+e(blk?({'Stoploss cooldown':'SL ஓய்வு','Daily loss limit':'நஷ்ட வரம்பு','Daily trade cap':'trade வரம்பு','One setup already in progress':'trade ஓடுது'}[P.block_info.code]||P.block_info.code):String(S.block).replace(/^RISK BLOCK • /,''))+'</b>':'<b>'+e(S.grade)+'</b>')+
      '</span><small>'+e(S.note)+'</small></div>'; }
  return h+'</div>'; }
function cd(u){ const s=Math.max(0,Math.round(u-Date.now()/1000)); return s?'⏱ '+Math.floor(s/60)+':'+String(s%60).padStart(2,'0')+' மீதி':'✅ ஓய்வு முடிந்தது'; }
setInterval(()=>{ document.querySelectorAll('#p-footdex .fd-cd[data-until]').forEach(x=>{ x.textContent=cd(+x.dataset.until); }); },1000);
function breakHTML(d){ const P=d.pro||{}, C=P.card||{}, r=d.live&&d.live.symbol===ST.sym?d.live:null;
  if(!r||r.break_level==null) return '';
  const up=r.side==='CE', c=up?'up':'dn', st=r.break_state||'WAITING FOR BREAK';
  return '<div class="box fd-'+(up?'green':'red')+'" style="border:1px solid"><div class="row"><b class="'+c+'">'+(up?'▲ BREAK ABOVE ':'▼ BREAK BELOW ')+n(r.break_level)+'</b>'+
   '<span class="pill '+(/FAKE|INVALID/.test(st)?'pu':/CONFIRMED|CONTINUATION/.test(st)?c:'yl')+'">'+e(st)+'</span>'+
   '<b class="bl">'+(up?'Next resistance ':'Next support ')+e((r.objectives||[]).map(n).join(' / ')||'–')+'</b></div>'+
   (r.fut_plan?'<div class="grid" style="margin-top:6px">'+kv('Futures SL',n(r.fut_plan.sl),'dn')+r.fut_plan.targets.map(t=>kv('Futures T'+t.n+' ('+n(t.r)+'R)',n(t.price)+(t.premium?' <small>≈₹'+n(t.premium)+'</small>':''),'up')).join('')+'</div>':'')+
   '<small>Break = அடுத்த முடிந்த 5-min candle level-ஐ தாண்டி close ஆனால் மட்டும். Signal candle '+time(r.bar_t)+' · repaint இல்லை.</small></div>'; }
/* ───────── 12b smart alerts & edge ───────── */
/* ───────── v251 Auto picks: top 5 CE + top 5 PE across all live symbols ───────── */
function boHTML(P){ const B=(P&&P.breakouts)||[]; if(!B.length) return '';
  return '<div class="fd-bo">'+B.map(x=>'<button class="fd-go fd-bo1 '+(x.kind==='BREAKOUT'?'up':'dn')+'" data-s="'+e(x.symbol)+'" title="'+e(x.ta)+'">⚡ STRONG VOLUME '+(x.kind==='BREAKOUT'?'BREAKOUT ▲':'BREAKDOWN ▼')+' · <b>'+e(x.symbol)+'</b> '+n(x.price)+' · vol '+x.vx+'× · '+time(x.t+300).slice(0,5)+'</button>').join('')+'</div>'; }
/* v265 🤖 FOOTDEX AUTO CALL — system picks one call from Auto picks, tracked live (paper) */
function autoHTML(A){ if(!A) return ''; if(A.error) return '<div class="fdh">auto call: '+e(A.error)+'</div>';
  const st=x=>x.status==='OPEN'?'🟢 OPEN':x.status==='T1 HIT'?'🎯 T1 HIT (SL → cost)':x.status.startsWith('T2')?'✅ '+x.status:x.status.startsWith('SL')?'❌ SL HIT':x.status.startsWith('T1 →')?'⚪ '+x.status:'⏱ '+x.status;
  const row=x=>{ const up=x.side==='CE'; return '<tr><td>'+e(x.day.slice(5))+' '+e(x.time)+'</td><td><b class="'+(up?'up':'dn')+'">'+(up?'▲':'▼')+' '+e(x.contract)+'</b><div class="fdh">'+e(x.symbol)+' spot '+n(x.spot)+' · '+(x.tier==='BEST'?'<b style="color:#fde047">🎰 JACKPOT</b>':e(x.tier))+' '+(x.lit||'–')+' lights</div></td>'+
    '<td>₹'+n(x.entry)+'</td><td class="dn">₹'+n(x.sl0||x.sl)+'</td><td class="up">₹'+n(x.t1)+' / ₹'+n(x.t2)+'</td><td>₹'+n(x.exit||x.ltp)+'</td><td><b>'+st(x)+'</b>'+(x.closed?'<div class="fdh">'+e(x.closed)+'</div>':'')+'</td><td><b class="'+((x.pnl||0)>=0?'up':'dn')+'">₹'+n(x.pnl,0)+'</b></td></tr>'; };
  const O=(A.open||[])[0], T=A.today||[];
  let h='<style>@keyframes fdjk{0%,100%{box-shadow:0 0 3px #fbbf24}50%{box-shadow:0 0 16px #f59e0b}}.fdjk{animation:fdjk 1.3s infinite}</style><div class="box" style="border:3px solid #fbbf24;margin:0 0 8px;padding:9px 11px"><b style="color:#fde047;font-size:16px">🤖 FOOTDEX AUTO CALL — footprint + volume profile + flow வைத்து நானே தேர்ந்தெடுத்தது</b>'+
    '<div class="fdh">Auto picks-ல் BEST / GOOD (6+ lights) உள்ளதில் முதலாவது · ஒரே நேரத்தில் ஒன்று · premium SL / T1 / T2 = chart plan × 0.5 · T1 → SL cost · 15:20 (MCX 23:20) exit · paper</div>';
  if(O){ const up=O.side==='CE';
    h+='<div style="margin:6px 0;padding:8px;border-radius:10px;background:rgba(15,23,42,.6);border:2px solid '+(up?'#22c55e':'#ef4444')+'">'+
      (O.tier==='BEST'?'<div class="fdjk" style="display:inline-block;margin-bottom:4px;padding:2px 9px;border-radius:8px;background:#b45309;color:#fde047;font-weight:900">🎰 JACKPOT SETUP · '+(O.lit||'–')+' lights · '+e(O.time)+'</div>':'')+
      '<div style="font-size:17px;font-weight:900" class="'+(up?'up':'dn')+'">'+(up?'▲ BUY ':'▼ BUY ')+e(O.contract)+' @ ₹'+n(O.entry)+'</div>'+
      '<div>இப்போ ₹<b>'+n(O.ltp)+'</b> · P&L <b class="'+((O.pnl||0)>=0?'up':'dn')+'">₹'+n(O.pnl,0)+'</b> · SL ₹<span class="dn">'+n(O.sl)+'</span> · T1 ₹<span class="up">'+n(O.t1)+'</span> · T2 ₹<span class="up">'+n(O.t2)+'</span> · lot '+O.lot+' · '+st(O)+'</div>'+
      '<div class="fdh">ஏன்: '+e((O.why||[]).join(' · '))+(O.gates&&O.gates.length?' · ⚠ '+e(O.gates.join(' · ')):'')+' · spot SL '+n(O.spot_sl)+' · T1 '+n(O.spot_t1)+'</div></div>'; }
  else h+='<div class="fdh" style="margin:6px 0">இப்போ open auto call இல்லை — BEST / GOOD pick (6+ lights, option price, plan) வந்ததும் தானா எடுக்கும் (call முடிந்தபின் 10 நிமிடம் காத்திருக்கும்).</div>';
  h+='<div><b>இன்று</b>: '+T.length+' calls · '+A.closed+' closed · '+A.wins+' win · net <b class="'+(A.net>=0?'up':'dn')+'">₹'+n(A.net,0)+'</b>'+((A.past||[]).length?' · முந்தைய நாட்கள் net <b class="'+(A.past_net>=0?'up':'dn')+'">₹'+n(A.past_net,0)+'</b>':'')+'</div>';
  const L=T.concat(A.past||[]);
  if(L.length) h+='<div style="overflow:auto;max-height:320px"><table class="fd-t"><tr><th>நேரம்</th><th>Call</th><th>Entry</th><th>SL</th><th>T1 / T2</th><th>LTP / Exit</th><th>Result</th><th>P&L</th></tr>'+L.map(row).join('')+'</table></div>';
  return h+'</div>'; }
function moodHTML(M){ if(!M) return '';
  return '<div class="fd-mood" style="border-color:'+M.color+'"><span class="em">'+M.emoji+'</span><div style="flex:1;min-width:200px"><b style="color:'+M.color+';font-size:17px">Market Mood: '+e(M.mood)+'</b> <small class="fdh">'+e(M.session)+' · '+M.n+' symbols</small><div>'+e(M.ta)+'</div>'+
   (M.next?'<div class="fdh">'+e(M.next)+' · mood 10 நிமி சராசரி, 3 நிமி நிலைத்தால் மட்டும் மாறும்</div>':'<div class="fdh">mood = 10 நிமி சராசரி · 3 நிமி நிலைத்தால் மட்டும் மாறும்</div>')+'<div class="chips" style="margin-top:3px">'+M.parts.map(p=>'<span class="pill '+(p.ok?'up':p.bad?'dn':'yl')+'">'+e(p.k)+' '+e(p.v)+'</span>').join('')+'</div></div></div>'; }
function jkHTML(P){ const B=[...(P&&P.ce||[]).filter(r=>r.tier==='BEST').map(r=>({...r,jk:'JACKPOT'})),...(P&&P.pe||[]).filter(r=>r.tier==='BEST').map(r=>({...r,jk:'CRASH'}))]; if(!B.length) return '';
  return '<div class="fd-bo">'+B.map(r=>'<button class="fd-go fd-jk '+(r.jk==='JACKPOT'?'up':'dn')+'" data-s="'+e(r.symbol)+'">'+(r.jk==='JACKPOT'?'🎰 JACKPOT CE':'🚨 CRASH PE')+' · <b>'+e(r.symbol)+'</b> '+n(r.ltp)+(r.opt?' · '+e(r.opt.contract):'')+' · '+r.lit+'/9 lights · score '+n(r.score)+'</button>').join('')+'</div>'; }
function advHTML(P){ const A=(P&&P.advance)||[]; if(!A.length) return '';
  return '<div class="box" style="border:1px solid #f97316;margin:0 0 8px"><b style="color:#fdba74">🟠 Advance levels — பெரிய player முன்கூட்டியே (move-க்கு முன்)</b>'+A.map(a=>'<div style="padding:3px 0"><button class="fd-go" data-s="'+e(a.symbol)+'" style="padding:1px 8px">'+e(a.symbol)+'</button> <b class="'+(a.side==='CE'?'up':'dn')+'">'+e(a.kind)+'</b> zone '+n(a.zone[0])+'–'+n(a.zone[1])+' · trigger '+n(a.trigger)+' · SL '+n(a.sl)+'<div class="fdh">'+e(a.ta)+'</div></div>').join('')+'<small>Advance = range-க்குள் ஒரு பக்க delta (estimated). Trigger தாண்டினால் மட்டும் entry · paper.</small></div>'; }
function picksHTML(d){ const P=(d.insight||{}).picks; if(!ST.auto) return boHTML(P)+jkHTML(P);
  if(!P) return sec('pk','🎯 Auto CE / PE picks','<p class="fdh">Picks இன்னும் தயார் இல்லை.</p>');
  const row=(r,i)=>{ const c=r.side==='CE'?'up':'dn', T=r.tier||'WATCH', o=r.opt, pl=r.plan;
    const tierB=T==='BEST'?'<span class="fd-best">🔥 BEST</span>':T==='GOOD'?'<span class="fd-good">✅ GOOD</span>':'<span class="fdh">WATCH</span>';
    const lights='<span class="fd-lights'+(T==='BEST'?' fd-blink':'')+'" title=""'+e((r.lights||[]).map(x=>(x.ok?'🟢 ':'⚫ ')+x.ta).join('\n'))+'">'+(r.lights||[]).map(x=>'<i class="'+(x.ok?(T==='BEST'?'lb':'lg'):'lo')+'"></i>').join('')+'</span>';
    const strike=o?'<div style="font-size:12.5px;margin-top:2px">🎯 <b class="'+c+'">BUY '+e(o.contract)+'</b>'+(o.premium?' · ₹'+n(o.premium):'')+(o.lot?' × '+o.lot+(o.cost?' = ₹'+Math.round(o.cost).toLocaleString('en-IN'):''):'')+
      (o.cost&&o.cost>12000?' <span class="dn">(₹12,000 capital-க்கு மேல்)</span>':'')+(o.liquid?'':' <span class="fdh">(quote / liquidity இன்னும் இல்லை)</span>')+'</div>':'<div class="fdh" style="font-size:12px">🎯 Strike: 🦶 அழுத்தினால் '+e(r.symbol)+' option chain load ஆகி strike வரும்</div>';
    const plan=pl?'<div class="fdh" style="font-size:12px;color:#e2ecf7">▶ '+e(pl.ta)+'</div>':'';
    return '<div class="fd-pkw"><div class="fd-pk'+(T==='BEST'?' fd-pkbest':T==='GOOD'?' fd-pkgood':'')+'" data-s="'+e(r.symbol)+'" style="flex:1;min-width:0;border-left:4px solid '+(T==='BEST'?'#f97316':r.side==='CE'?'#22c55e':'#ef4444')+';background:#0b1626;border-radius:8px;padding:5px 7px;margin:4px 0;cursor:pointer;font-size:12.5px;line-height:1.4">'+
     '<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><b style="min-width:90px">'+(i+1)+'. '+e(r.symbol)+'</b>'+tierB+lights+
     '<span>'+n(r.ltp)+' <span class="'+(r.chg>=0?'up':'dn')+'">'+(r.chg>=0?'+':'')+n(r.chg)+'%</span></span>'+
     '<span class="'+c+'">'+(r.side==='CE'?'B ':'S ')+(r.buy_pct==null?'–':(r.side==='CE'?r.buy_pct:100-r.buy_pct)+'%')+'</span>'+(r.vx!=null?'<span>vol '+r.vx+'×</span>':'')+
     (r.inst?'<span title="institution activity">🏦</span>':'')+
     '<button class="fd-pkfp" data-s="'+e(r.symbol)+'" style="padding:1px 7px;font-size:12px;margin-left:auto" title="Footprint பார்">🦶</button></div>'+
     strike+plan+(r.tier!=='BEST'&&r.gates&&r.gates.length?'<div style="font-size:11.5px;color:#fcd34d">⛔ BEST இல்லை ஏன்: '+e(r.gates.join(' · '))+'</div>':'')+(r.adv?'<div style="font-size:12px;color:#fdba74">🟠 '+e(r.adv.kind)+' zone '+n(r.adv.zone[0])+'–'+n(r.adv.zone[1])+' · trigger '+n(r.adv.trigger)+'</div>':'')+
     '<div class="fdh" style="font-size:11px">'+e(r.sector)+' · '+r.lit+'/'+(r.lights||[]).length+' lights · score '+n(r.score)+'</div></div>'+
     '<button class="fd-pkpt fd-side '+(r.side==='CE'?'ce':'pe')+'" data-s="'+e(r.symbol)+'" data-side="'+r.side+'" title="Paper trade (no real order)">📝<br>'+r.side+'<br><small>paper</small></button></div>'; };
  const col=(t,a,c)=>'<div style="flex:1;min-width:280px"><b class="'+c+'">'+t+'</b>'+(a.length?a.map(row).join(''):'<p class="fdh">இப்போ தகுதியான setup இல்லை — காத்திரு.</p>')+'</div>';
  const S=(P.sectors||[]).filter(x=>x.sector!=='Others'||x.n>1);
  const h='<div style="display:flex;gap:10px;flex-wrap:wrap">'+col('🟢 CE setups (top 5)',P.ce||[],'up')+col('🔴 PE setups (top 5)',P.pe||[],'dn')+'</div>'+
   (S.length?'<div style="margin-top:8px"><b>🏭 Sector படி (live)</b> <small class="fdh">bar = buyers % (கடைசி 5 நிமி) · வலது = இன்று %</small><div class="fd-sec">'+S.map(x=>{ const b=x.buy_pct==null?50:x.buy_pct, c=x.mood==='BUYERS'?'#22c55e':x.mood==='SELLERS'?'#ef4444':'#eab308';
     return '<div class="fd-sec1" title="'+e(x.sector+' · '+x.n+' symbols · '+x.up+' CE / '+x.dn+' PE setups')+'"><span class="nm">'+(x.mood==='BUYERS'?'▲ ':x.mood==='SELLERS'?'▼ ':'• ')+e(x.sector)+'</span><span class="bar"><i style="width:'+b+'%;background:'+c+'"></i></span><span class="pc" style="color:'+c+'">'+(x.buy_pct==null?'–':Math.round(b)+'%')+'</span><span class="ch '+(x.chg>=0?'up':'dn')+'">'+(x.chg>=0?'+':'')+n(x.chg)+'%</span></div>'; }).join('')+'</div></div>':'')+
   '<small>B/S = buyers/sellers % (கடைசி 5 நிமிஷம்) · vol = சாதாரணத்தை விட volume · எண் = score (win % இல்லை) · 🏦 = institution activity · 🦶 = footprint திற · 📝 = paper trade. '+n(P.scanned)+' symbols live scan · '+e(P.note||'')+'</small>';
  return boHTML(P)+jkHTML(P)+moodHTML(P.mood)+autoHTML(P.auto)+advHTML(P)+sec('pk','🎯 Auto CE / PE picks — நானே தேடி கொடுக்கிறேன்','<div class="fdh" style="margin-bottom:4px"><span class="fd-best">🔥 BEST</span> = 7+ lights + score 70+ + எந்த gate-உம் எதிர் இல்லை (mood, 2 candles, நேரம், opening range, late, history) · <span class="fd-good">✅ GOOD</span> = 6+ lights · lights = Flow, 5m candle, Today, Volume, VWAP, 🏦, Sector, Score, Option, History — dots-ஐ தொட்டால் விவரம்.</div>'+h,true); }
function bindPicks(){ const b=$('picks'); if(!b) return;
  b.querySelectorAll('.fd-bo1,.fd-jk').forEach(x=>x.onclick=()=>pick(x.dataset.s));
  b.querySelectorAll('.fd-mood,.fd-pkw .fd-go').forEach(x=>{ if(x.dataset.s) x.onclick=()=>pick(x.dataset.s); });
  b.querySelectorAll('.fd-pk,.fd-pkfp').forEach(x=>x.onclick=ev=>{ if(ev.target.closest('.fd-pkpt')) return; ev.stopPropagation(); pick(x.dataset.s);
    setTimeout(()=>{ const f=$('fp'); if(f){ const dd=f.querySelector('details'); if(dd) dd.open=true; f.scrollIntoView({behavior:'smooth',block:'start'}); } },900); });
  b.querySelectorAll('.fd-pkpt').forEach(x=>x.onclick=async ev=>{ ev.stopPropagation(); x.disabled=true; const r=await post('/api/footdex/paper',{action:'pick',symbol:x.dataset.s,side:x.dataset.side});
    alert0(r); if(r&&r.ok) pick(x.dataset.s); else refresh(); }); }
/* v253: one-line meaning for every alert */
function MEAN(x){ const up=x.side==='CE';
  if(x.kind==='BIG BUYERS') return 'ஒரே நிமிஷத்தில் சாதாரணத்தை விட '+(x.x||'')+'× அதிகமாக வாங்கினாங்க. அடுத்த 5-min candle பச்சையா close ஆனா CE பக்கம் வலு; சிவப்பா ஆனா அது absorption (மேலே seller தடுக்கிறார்).';
  if(x.kind==='BIG SELLERS') return 'ஒரே நிமிஷத்தில் சாதாரணத்தை விட '+(x.x||'')+'× அதிகமாக விற்றாங்க. அடுத்த 5-min candle சிவப்பா close ஆனா PE பக்கம் வலு; பச்சையா ஆனா கீழே buyer தாங்குகிறார்.';
  if(x.kind==='CONFIRMED BREAK') return (up?'மேலே':'கீழே')+' line உடைந்தது + footprint ஆதரவு உண்டு → '+(up?'CE':'PE')+' பக்கம் பார்க்கலாம். SL = உடைந்த line-க்கு '+(up?'கீழே':'மேலே')+'.';
  if(x.kind==='WEAK BREAK') return 'Line உடைந்தது ஆனால் '+(up?'buyers':'sellers')+' பின்னால் இல்லை → fake ஆகலாம். Entry வேண்டாம், அடுத்த close-க்கு காத்திரு.';
  return ''; }
function edgeHTML(d){ const E=(d.pro||{}).edge||{}; if(E.error) return '';
  const T=E.timing||{}, H=E.heavy, R=E.reach, tc={GOOD:'up',OK:'bl',CAUTION:'yl',AVOID:'dn'}[T.state]||'';
  let h='<div class="row"><span class="pill '+tc+'">⏰ '+e(T.state||'–')+'</span><span>'+e(T.ta||'')+'</span></div>';
  if(H){ h+='<div style="margin-top:8px"><b>🏋 Heavyweights · '+e(ST.sym)+'</b> <span class="pill '+(H.verdict==='BUYING'?'up':H.verdict==='SELLING'?'dn':'yl')+'">'+e(H.verdict)+' '+H.buying+'↑ / '+H.selling+'↓</span>'+
    '<div class="chips" style="margin-top:6px">'+H.rows.map(r=>'<span class="pill '+(r.state==='BUYING'?'up':r.state==='SELLING'?'dn':'fdh')+'" title="'+e(r.state)+'">'+e(r.symbol)+(r.buy_pct!=null?' '+r.buy_pct+'%':'')+'</span>').join('')+'</div><small>'+e(H.ta)+'</small></div>'; }
  if(R) h+='<div style="margin-top:8px"><b>🎯 Target reach</b> · '+e(R.ta)+'<div class="chips">'+R.targets.map(t=>'<span class="pill '+(t.ta==='எளிது'?'up':t.ta==='சாத்தியம்'?'yl':'dn')+'">T'+t.n+' '+n(t.price)+' · '+t.atr+' ATR · '+e(t.ta)+'</span>').join('')+'</div></div>';
  const ev=(E.events||[]).slice(0,6), ot=(E.others||[]).slice(0,4), ic=x=>x.kind==='CONFIRMED BREAK'?'⚡':x.kind==='WEAK BREAK'?'⚠':'🐋';
  h+='<div style="margin-top:8px"><b>⚡ '+e(ST.sym)+' alerts (கடைசி 1 மணி)</b>'+(ev.length?ev.map(x=>'<div style="padding:4px 0;border-bottom:1px dashed #22384f"><span class="'+(x.kind==='WEAK BREAK'?'yl':x.side==='CE'?'up':'dn')+'"><b>'+ic(x)+' '+e(x.kind)+'</b> '+time(x.t+(x.kind.startsWith('BIG')?60:300)).slice(0,5)+'</span> — '+e(x.ta)+'<div class="fdh" style="color:#cbd5e1">👉 '+e(MEAN(x))+'</div></div>').join(''):'<div class="fdh">இன்னும் break / burst இல்லை.</div>')+'</div>';
  const I=(E.inst||[]).slice(-5).reverse(), IO=E.inst_others||[];
  const AC=E.inst_acc; h+='<div style="margin-top:8px"><b>🏦 Institution activity · '+e(ST.sym)+'</b>'+(AC&&AC.n?' <small class="fdh">record: '+AC.n+' marks · next candle confirm '+AC.confirmed+'% · 1R move '+AC.worked+'%'+(AC.worked_after_confirm!=null?' (confirm ஆனவற்றில் '+AC.worked_after_confirm+'%)':'')+'</small>':'')+
    '<div class="fdh">🏦 STRONG BUY/SELL = அந்த candle-ல் பெரிய player activity. <b>அதே candle-ல் entry வேண்டாம்</b> — அடுத்த 5-min candle midpoint-க்கு மேல் (கீழ்) close ஆகி ✓ ஆனால் மட்டும். ✗ = failed.</div>'+(I.length?I.map(x=>'<div style="padding:3px 0"><span class="'+(x.status==='FAILED'?'fdh':x.side==='CE'?'up':'dn')+'"><b>'+(x.status==='CONFIRMED'?'✅ ':x.status==='FAILED'?'❌ ':'⏳ ')+e(x.kind)+'</b> '+time(x.t).slice(0,5)+'–'+time(x.t+300).slice(0,5)+'</span> @ '+n(x.price)+' — '+e(x.why.join(' · '))+'</div>').join(''):'<div class="fdh">இன்று இதுவரை strong institution candle இல்லை.</div>')+
    (IO.length?'<div class="chips" style="margin-top:4px">'+IO.map(x=>'<button class="fd-go" data-s="'+e(x.symbol)+'" style="padding:2px 8px">🏦 '+e(x.symbol)+' <span class="'+(x.side==='CE'?'up':'dn')+'">'+e(x.kind)+'</span></button>').join('')+'</div>':'')+'</div>';
  if(ot.length) h+='<div style="margin-top:8px"><b>மற்ற symbols (கடைசி 1 மணி)</b>'+tbl(['நேரம்','Symbol','என்ன','LTP @','யார்'],ot.map(x=>tr([time(x.t+(x.kind.startsWith('BIG')?60:300)).slice(0,5),
      '<button class="fd-go" data-s="'+e(x.symbol)+'" style="padding:2px 8px">'+e(x.symbol)+'</button>','<span class="'+(x.side==='CE'?'up':'dn')+'">'+ic(x)+' '+e(x.kind)+'</span>'+(x.x?' <small>'+x.x+'× normal</small>':''),
      n(x.close!=null?x.close:x.price)+(x.line?' <small>'+e(x.line)+'</small>':''),x.side==='CE'?'<b class="up">🟢 BUYERS அதிகம்</b>':'<b class="dn">🔴 SELLERS அதிகம்</b>'])),'w1')+'</div>';
  return sec('edge','⚡ Smart alerts · heavyweights · timing',h+'<small>'+e(E.note||'')+'</small>',true); }
/* ───────── 13 candles ───────── */
function candleSVG(fp,d){ const C=(fp&&fp.candles)||[]; if(!C.length) return '<p class="fdh">'+e((fp&&fp.msg)||'Candles இன்னும் இல்லை — live tick வந்ததும் உருவாகும்.')+'</p>';
  const L=(d.pro||{}).levels||{}, r=d.live&&d.live.symbol===ST.sym?d.live:null, end=ST.replay==null?C.length:ST.replay+1, B=C.slice(Math.max(0,end-40),end);
  const lines=[['VAH',L.vah,'#60a5fa'],['POC',L.poc,'#facc15'],['VAL',L.val,'#60a5fa'],['VWAP',L.vwap,'#e879f9'],['Prev POC',L.prev&&L.prev.poc,'#fbbf24']];
  if(r&&r.break_level!=null) lines.push([(r.side==='CE'?'BREAK ABOVE ':'BREAK BELOW ')+r.break_level,r.break_level,r.side==='CE'?'#22c55e':'#ef4444']);
  const vals=B.flatMap(b=>[b.h,b.l]); let lo=Math.min(...vals),hi=Math.max(...vals); const pad=(hi-lo)*.08||1; lo-=pad; hi+=pad;
  const W=Math.max(360,B.length*16+110),H=230,X=8,R=W-100, y=v=>8+(H-16)*(hi-v)/(hi-lo), bw=(R-X)/B.length;
  let s='<svg viewBox="0 0 '+W+' '+(H+22)+'" style="width:100%;min-width:'+Math.min(W,900)+'px">';
  lines.forEach(([t,v,c])=>{ if(v==null||v<lo||v>hi) return; s+='<line x1="'+X+'" x2="'+R+'" y1="'+y(v)+'" y2="'+y(v)+'" stroke="'+c+'" stroke-dasharray="'+(/BREAK/.test(t)?'':'4 3')+'" stroke-width="'+(/BREAK/.test(t)?2:1)+'"/><text x="'+(R+4)+'" y="'+(y(v)+4)+'" font-size="10" fill="'+c+'" font-family="monospace">'+e(t.split(' ')[0]+' '+n(v))+'</text>'; });
  const ar=(fp.arrows||[]);
  B.forEach((b,i)=>{ const x=X+i*bw+bw/2, up=b.c>=b.o, c=b.gap?'#64748b':up?'#22c55e':'#ef4444';
    s+='<line x1="'+x+'" x2="'+x+'" y1="'+y(b.h)+'" y2="'+y(b.l)+'" stroke="'+c+'"/><rect x="'+(x-bw*.32)+'" y="'+y(Math.max(b.o,b.c))+'" width="'+(bw*.64)+'" height="'+Math.max(1,Math.abs(y(b.o)-y(b.c)))+'" fill="'+c+'" opacity="'+(b.complete?1:.5)+'"><title>'+e(time(b.t)+' O'+b.o+' H'+b.h+' L'+b.l+' C'+b.c+' Δ'+b.delta)+'</title></rect>';
    ar.filter(a=>a.t===b.t).forEach(a=>{ const buy=a.side==='CE'; s+='<text x="'+x+'" y="'+(buy?y(b.l)+16:y(b.h)-6)+'" text-anchor="middle" font-size="11" font-weight="900" fill="'+(buy?'#22c55e':'#ef4444')+'">'+(buy?'▲BUY':'▼SELL')+(a.strong?'★':'')+'</text>'; });
    if(!(i%Math.ceil(B.length/7))) s+='<text x="'+x+'" y="'+(H+16)+'" font-size="10" fill="#8fa6bf" text-anchor="middle" font-family="monospace">'+e(time(b.t).slice(0,5))+'</text>'; });
  return '<div class="scroll">'+s+'</svg></div>'; }
/* ───────── 13b Angel One chart — full space, zoom, fullscreen, types, indicators, drawing, AI guide ───────── */
const CH={chart:null,series:null,vol:null,ind:{},lines:[],key:'',data:null,t:0,busy:false,guide:null,gT:0,fit:true,draw:false,ai:null,
  opt:ls.get('chopt',{type:'candle',vol:true,vwap:true,ema9:false,ema21:true,ema50:false,bb:false,st:false,rsi:false,guide:true})};
const chH=()=>document.fullscreenElement?window.innerHeight-60:Math.max(420,Math.round(window.innerHeight*.68));
function chartShell(){ const box=$('candles'); if(box._shell) return; box._shell=1;
  const tb=(id,t,tip)=>'<button id="fd-c-'+id+'" title="'+tip+'">'+t+'</button>';
  box.innerHTML='<details class="box" data-k="cd" open id="fd-cdbox"><summary>🕯 Live chart · Angel One candles · AI guide</summary><div id="fd-cwrap" style="margin-top:8px;background:#071120">'+
   '<div class="chips" id="fd-ctf"></div>'+
   '<div class="chips" style="margin-top:6px"><select id="fd-c-type"><option value="candle">Candles</option><option value="ha">Heikin Ashi</option><option value="bar">Bars</option><option value="line">Line</option></select>'+
     ['vol:Vol','vwap:VWAP','ema9:EMA 9','ema21:EMA 21','ema50:EMA 50','bb:BB 20,2','st:Supertrend','rsi:RSI 14','guide:🤖 Guide'].map(x=>{const[k,l]=x.split(':');return '<button class="fd-ci" data-k="'+k+'">'+l+'</button>'}).join('')+'</div>'+
   '<div class="chips" style="margin-top:6px">'+tb('zi','＋','zoom in')+tb('zo','－','zoom out')+tb('fit','⤢ Fit','fit all')+tb('rt','⏵ Live','scroll to now')+tb('dr','✏ Line','tap chart to draw a line')+tb('clr','🗑 Lines','clear my lines')+tb('fs','⛶ Full screen','full screen')+'</div>'+
   '<div id="fd-lcleg" class="fdh" style="margin:6px 0"></div>'+
   '<div style="position:relative"><div id="fd-lc" style="height:'+chH()+'px;border-radius:10px;overflow:hidden"></div>'+
     '<div id="fd-ohlc" style="position:absolute;left:8px;top:6px;z-index:3;font:12px ui-monospace,monospace;color:#cbd5e1;pointer-events:none;text-shadow:0 0 3px #000"></div>'+
     '<div id="fd-gbox" title="tap: திற / மூடு" style="position:absolute;left:8px;top:24px;right:78px;z-index:3;max-width:520px;background:rgba(7,17,32,.82);border:1px solid #334155;border-radius:10px;padding:5px 8px;font-size:12.5px;line-height:1.4;max-height:44px;overflow:hidden;cursor:pointer"></div><div id="fd-board" class="fd-board" style="display:none"></div></div>'+
   '<div id="fd-lcnote" class="fdh" style="margin-top:4px"></div>'+
   '<div class="box" id="fd-aibox"><div class="row"><b>🤖 FOOTDEX AI Guide</b><small>footprint-ஐ படித்து சொல்கிறது · paper only</small></div><div id="fd-gmsg" style="margin-top:6px"></div>'+
     '<div class="row" style="margin-top:8px"><input id="fd-aiq" placeholder="AI கிட்ட கேள்: இப்போ CE எடுக்கலாமா?" style="flex:1;min-width:180px"><button id="fd-aigo">🤖 Ask AI</button></div><div id="fd-aians" style="margin-top:6px"></div></div>'+
   '</div></details>';
  const sel=$('c-type'); sel.value=CH.opt.type; sel.onchange=()=>{CH.opt.type=sel.value;ls.set('chopt',CH.opt);killChart();drawChart(ST.d||{})};
  box.querySelectorAll('.fd-ci').forEach(b=>{ b.className='fd-ci'+(CH.opt[b.dataset.k]?' on':''); b.onclick=()=>{ CH.opt[b.dataset.k]=!CH.opt[b.dataset.k]; ls.set('chopt',CH.opt); b.className='fd-ci'+(CH.opt[b.dataset.k]?' on':''); killChart(); drawChart(ST.d||{}); }; });
  const ts=()=>CH.chart&&CH.chart.timeScale();
  $('c-zi').onclick=()=>{const t=ts(); if(!t) return; const r=t.getVisibleLogicalRange(); if(r){const m=(r.from+r.to)/2,w=(r.to-r.from)/2*.7; t.setVisibleLogicalRange({from:m-w,to:m+w})}};
  $('c-zo').onclick=()=>{const t=ts(); if(!t) return; const r=t.getVisibleLogicalRange(); if(r){const m=(r.from+r.to)/2,w=(r.to-r.from)/2*1.4; t.setVisibleLogicalRange({from:m-w,to:m+w})}};
  $('c-fit').onclick=()=>{const t=ts(); if(t) t.fitContent()}; $('c-rt').onclick=()=>{const t=ts(); if(t) t.scrollToRealTime()};
  $('c-dr').onclick=()=>{CH.draw=!CH.draw; $('c-dr').className=CH.draw?'on':''; $('c-dr').textContent=CH.draw?'✏ chart-ஐ தொடு':'✏ Line'};
  $('c-clr').onclick=()=>{ls.set('hl_'+ST.sym,[]); drawChart(ST.d||{})};
  $('c-fs').onclick=()=>{ const w=$('cwrap'); try{ document.fullscreenElement?document.exitFullscreen():(w.requestFullscreen?w.requestFullscreen():null) }catch(_){} };
  document.addEventListener('fullscreenchange',()=>{ const el=$('lc'); if(el){ el.style.height=chH()+'px'; if(CH.chart) CH.chart.applyOptions({height:chH()}); } });
  window.addEventListener('resize',()=>{ const el=$('lc'); if(el&&!document.fullscreenElement){ el.style.height=chH()+'px'; if(CH.chart) CH.chart.applyOptions({height:chH()}); } });
  const gb=$('gbox'); gb.onclick=()=>{ const big=gb.style.maxHeight!=='44px'; gb.style.maxHeight=big?'44px':'260px'; gb.style.overflow=big?'hidden':'auto'; };
  $('aigo').onclick=askAI; $('aiq').addEventListener('keydown',ev=>{if(ev.key==='Enter') askAI()}); }
function chartTF(){ const b=$('ctf'); if(!b) return; setH(b,TFS.map(t=>'<button class="'+(ST.tf===t?'on':'')+'" data-tf="'+t+'">'+tfl(t)+'</button>').join(''));
  b.querySelectorAll('button').forEach(x=>x.onclick=()=>{ST.tf=x.dataset.tf;ls.set('tf',ST.tf);ST.fp=null;ST.replay=null;renderQuick();killChart();refresh()}); }
function killChart(){ if(CH.chart){ try{CH.chart.remove()}catch(_){} } CH.chart=null; CH.series=null; CH.vol=null; CH.ind={}; CH.lines=[]; CH.fit=true; }
async function loadChart(force){ if(CH.busy) return; const key=ST.sym+'|'+ST.tf; if(!force&&key===CH.key&&Date.now()-CH.t<4000) return;
  CH.busy=true; try{ const r=await fetch('/api/footdex/chart?symbol='+encodeURIComponent(ST.sym)+'&tf='+ST.tf,{cache:'no-store'}); CH.data=await r.json(); CH.t=Date.now();
    if(key!==CH.key) killChart(); CH.key=key; }catch(_){ } finally{ CH.busy=false; } }
async function loadGuide(){ if(!CH.opt.guide||Date.now()-CH.gT<5000) return; CH.gT=Date.now();
  try{ CH.guide=await (await fetch('/api/footdex/guide?symbol='+encodeURIComponent(ST.sym),{cache:'no-store'})).json(); }catch(_){ CH.guide=null; } }
function planLines(d){ const r=d.live&&d.live.symbol===ST.sym?d.live:null, L=(d.pro||{}).levels||{}, out=[];
  if(r&&r.break_level!=null){ const up=r.side==='CE', P=r.fut_plan;
    out.push([r.break_level,up?'#22c55e':'#ef4444',3,0,(up?'▲ BREAK ABOVE ':'▼ BREAK BELOW ')+n(r.break_level)+' → '+r.side,1]);
    if(P){ out.push([P.sl,'#f87171',2,2,'SL '+n(P.sl)]); P.targets.forEach(t=>out.push([t.price,up?'#4ade80':'#fb7185',2,1,'T'+t.n+' '+n(t.price)+(t.premium?' ≈₹'+n(t.premium):'')])); }
    else (r.objectives||[]).forEach((x,i)=>out.push([x,'#4ade80',1,1,'T'+(i+1)+' '+n(x)])); }
  else if(CH.opt.guide&&CH.guide&&CH.guide.ok){ const BD=CH.guide.board;
    if(BD&&BD.mode==='BREAK'&&BD.active&&BD.active.state==='ACTIVE'){ const A=BD.active, up=A.side==='UP';
      out.push([A.level,up?'#22c55e':'#ef4444',3,0,(up?'⚡ BROKE ↑ ':'⚡ BROKE ↓ ')+n(A.level),1]); out.push([A.sl,'#f87171',2,2,'SL '+n(A.sl)]);
      A.targets.forEach(t=>out.push([t.price,up?'#4ade80':'#fb7185',2,1,'T'+t.k+' '+n(t.price)+(t.p!=null?' · '+t.p+'%':'')+(t.hit?' ✓':'')])); }
    else (CH.guide.lines||[]).forEach(l=>out.push([l.price,l.side==='CE'?'#22c55e':'#ef4444',2,0,'⭐ '+l.text,1])); }
  { const KC={PDH:'#f8fafc',PDL:'#f8fafc',PWH:'#2dd4bf',PWL:'#2dd4bf',PMH:'#e879f9',PML:'#e879f9',OR5H:'#facc15',OR5L:'#facc15'}, K=((CH.data||{}).keylv)||[], lt=((CH.data||{}).candles||[]).slice(-1)[0];
    K.forEach(x=>{ const near=lt&&Math.abs(lt[4]-x.price)/x.price<=0.003; out.push([x.price,KC[x.k]||'#94a3b8',near?2:1,/^OR5/.test(x.k)?3:2,x.k+' '+n(x.price)+(near?' ← அருகில்':''),near?1:0]); }); }
  { const A=(((ST.d||{}).pro||{}).edge||{}).adv; if(A){ const up=A.side==='CE'; out.push([A.trigger,'#f97316',2,0,'🟠 '+A.kind+' '+n(A.trigger),1]); out.push([up?A.zone[0]:A.zone[1],'#fdba74',1,2,'advance zone']); } }
  if(CH.opt.guide&&CH.guide&&CH.guide.ok) (CH.guide.zones||[]).forEach(z=>out.push([z.side==='BUY'?z.lo:z.hi,z.side==='BUY'?'#16a34a':'#dc2626',1,3,(z.side==='BUY'?'🟢 Buyers ':'🔴 Sellers ')+k(z.vol)]));
  [['VAH',L.vah,'#60a5fa'],['POC',L.poc,'#facc15'],['VAL',L.val,'#60a5fa'],['Prev POC',L.prev&&L.prev.poc,'#fbbf24']].forEach(([t,v,c])=>{ if(v!=null) out.push([v,c,1,3,t]); });
  (ls.get('hl_'+ST.sym,[])||[]).forEach(p=>out.push([p,'#38bdf8',1,0,'my line '+n(p)]));
  return out; }
function ha(B){ const o=[]; B.forEach((c,i)=>{ const cl=(c[1]+c[2]+c[3]+c[4])/4, op=i?(o[i-1].open+o[i-1].close)/2:(c[1]+c[4])/2; o.push({time:c[0],open:op,high:Math.max(c[2],op,cl),low:Math.min(c[3],op,cl),close:cl}); }); return o; }
/* v262 STRONG BUY / STRONG SELL: completed candle where EMA 9 crosses EMA 21 + volume ≥1.5× 20-candle avg + footprint delta same side
   (when that candle has footprint) + RSI side. T1 = 1R, T2 = 2R (R = ATR 14). History = earlier signals on this same chart: did T1 / T2 come
   before SL within 12 candles? Rules, not a promise. Paper only. */
const KLS={PDH:'நேற்றைய High',PDL:'நேற்றைய Low',PWH:'போன வார High',PWL:'போன வார Low',PMH:'போன மாத High',PML:'போன மாத Low',OR5H:'காலை 5-min High',OR5L:'காலை 5-min Low'};
function strongSig(B){ const out={list:[],last:null,p1:null,p2:null,n:0}; if(!B||B.length<30) return out;
  const e9=ema(B,9).map(x=>x.value), e21=ema(B,21).map(x=>x.value), R=rsi(B), rv={}; R.forEach(x=>rv[x.time]=x.value);
  const fp={}; (((ST.fp||{}).candles)||[]).forEach(f=>{ if(ST.fp.tf===ST.tf){ const tot=(f.buy||0)+(f.sell||0); if(tot>0) fp[f.t+19800]=(f.delta||0)/tot*100; } });
  const tr=B.map((c,i)=>i?Math.max(c[2]-c[3],Math.abs(c[2]-B[i-1][4]),Math.abs(c[3]-B[i-1][4])):c[2]-c[3]);
  const last=B.length-1;          /* last candle may still be forming → never used (no repaint) */
  for(let i=21;i<B.length;i++){ if(i===last) break;
    const up=e9[i-1]<=e21[i-1]&&e9[i]>e21[i], dn=e9[i-1]>=e21[i-1]&&e9[i]<e21[i]; if(!up&&!dn) continue;
    const av=B.slice(Math.max(0,i-20),i).reduce((a,c)=>a+(c[5]||0),0)/Math.min(20,i); if(!(av>0&&B[i][5]>=1.5*av)) continue;
    const d=fp[B[i][0]], r=rv[B[i][0]]; if(d!=null&&(up?d<10:d>-10)) continue; if(r!=null&&(up?r<50:r>50)) continue;
    const atr=tr.slice(Math.max(1,i-13),i+1).reduce((a,b)=>a+b,0)/Math.min(14,i), px=B[i][4], s=up?1:-1;
    const x={t:B[i][0],i,side:up?'BUY':'SELL',px,sl:px-s*atr,t1:px+s*atr,t2:px+s*2*atr,fp:d,vol:+(B[i][5]/av).toFixed(1)};
    let hit=0, done=false; for(let j=i+1;j<=Math.min(B.length-1,i+12);j++){ const hi=B[j][2], lo=B[j][3];
      if(up?lo<=x.sl:hi>=x.sl){ done=true; break; } if(up?hi>=x.t2:lo<=x.t2){ hit=2; done=true; break; } if(up?hi>=x.t1:lo<=x.t1) hit=Math.max(hit,1); }
    x.hit=hit; x.done=done||i+12<=B.length-1; x.res=x.done?(hit===2?'✅T2':hit===1?'✅T1':'❌'):''; out.list.push(x); }
  const past=out.list.filter(x=>x.done); out.n=past.length;
  if(past.length){ out.p1=Math.round(past.filter(x=>x.hit>=1).length/past.length*100); out.p2=Math.round(past.filter(x=>x.hit>=2).length/past.length*100); }
  out.last=out.list[out.list.length-1]||null; return out; }
function strongPanel(){ const S=CH.ss; if(!S) return ''; const L=S.last;
  const hist=S.n?'இந்த chart-ல் முந்தைய '+S.n+' signals: T1 வந்தது <b>'+S.p1+'%</b> · T2 <b>'+S.p2+'%</b>'+(S.n<8?' (குறைவு — நம்ப வேண்டாம்)':''):'முந்தைய signal இல்லை — history இல்லை';
  if(!L) return '<div style="margin-bottom:5px;border-bottom:1px solid #334155;padding-bottom:4px"><b>📌 STRONG BUY / SELL</b> <span class="fdh">இப்போ signal இல்லை (EMA 9/21 cross + volume 1.5× + buyers/sellers + RSI சேரணும்)</span><div class="fdh">'+hist+'</div></div>';
  const up=L.side==='BUY', tm=new Date(L.t*1000).toISOString().slice(11,16);
  return '<div style="margin-bottom:5px;border-bottom:1px solid #334155;padding-bottom:4px"><div style="font-weight:900;font-size:15px" class="'+(up?'up':'dn')+'">'+(up?'🟢 STRONG BUY → CE':'🔴 STRONG SELL → PE')+' · '+tm+(L.done?' · '+(L.hit===2?'✅ T2 வந்தது':L.hit===1?'✅ T1 வந்தது':'❌ SL'):' · நடக்குது')+'</div>'+
    '<div>Entry '+n(L.px)+' · <span class="dn">SL '+n(L.sl)+'</span> · <span class="up">T1 '+n(L.t1)+'</span> · <span class="up">T2 '+n(L.t2)+'</span></div>'+
    '<div class="fdh">ஏன்: EMA 9 '+(up?'மேலே':'கீழே')+' cross · volume '+L.vol+'×'+(L.fp!=null?' · '+(up?'buyers':'sellers')+' '+Math.abs(Math.round(L.fp))+'% அதிகம்':'')+'</div><div class="fdh">'+hist+'</div></div>'; }
function ema(B,n){ const k=2/(n+1); let e=null; return B.map(c=>{ e=e==null?c[4]:c[4]*k+e*(1-k); return {time:c[0],value:+e.toFixed(2)}; }); }
function vwap(B){ let day=null,pv=0,v=0; return B.map(c=>{ const d=Math.floor(c[0]/86400); if(d!==day){day=d;pv=0;v=0} const tp=(c[2]+c[3]+c[4])/3; pv+=tp*(c[5]||0); v+=(c[5]||0); return {time:c[0],value:+(v?pv/v:tp).toFixed(2)}; }); }
function bb(B,n=20,m=2){ const u=[],l=[],mid=[]; B.forEach((c,i)=>{ if(i<n-1) return; const s=B.slice(i-n+1,i+1).map(x=>x[4]), a=s.reduce((p,q)=>p+q,0)/n, sd=Math.sqrt(s.reduce((p,q)=>p+(q-a)**2,0)/n);
  u.push({time:c[0],value:+(a+m*sd).toFixed(2)}); l.push({time:c[0],value:+(a-m*sd).toFixed(2)}); mid.push({time:c[0],value:+a.toFixed(2)}); }); return [u,mid,l]; }
function supertrend(B,n=10,m=3){ const out=[]; let atr=null,up=null,dn=null,dir=1;
  B.forEach((c,i)=>{ const p=B[i-1], tr=p?Math.max(c[2]-c[3],Math.abs(c[2]-p[4]),Math.abs(c[3]-p[4])):c[2]-c[3]; atr=atr==null?tr:(atr*(n-1)+tr)/n;
    const hl=(c[2]+c[3])/2, bu=hl+m*atr, bd=hl-m*atr; up=(up==null||bu<up||(p&&p[4]>up))?bu:up; dn=(dn==null||bd>dn||(p&&p[4]<dn))?bd:dn;
    if(dir===1&&c[4]<dn) dir=-1; else if(dir===-1&&c[4]>up) dir=1; if(i>=n) out.push({time:c[0],value:+(dir===1?dn:up).toFixed(2),color:dir===1?'#22c55e':'#ef4444'}); }); return out; }
function rsi(B,n=14){ const o=[]; let g=0,l=0; B.forEach((c,i)=>{ if(!i) return; const ch=c[4]-B[i-1][4]; if(i<=n){g+=Math.max(ch,0);l+=Math.max(-ch,0); if(i===n){g/=n;l/=n}} else {g=(g*(n-1)+Math.max(ch,0))/n;l=(l*(n-1)+Math.max(-ch,0))/n}
  if(i>=n) o.push({time:c[0],value:+(l===0?100:100-100/(1+g/l)).toFixed(1)}); }); return o; }
async function drawChart(d){ chartShell(); chartTF(); await Promise.all([loadChart(false),loadGuide()]); const D=CH.data, el=$('lc'), leg=$('lcleg'), note=$('lcnote'); if(!el) return;
  const r=d.live&&d.live.symbol===ST.sym?d.live:null, P=r&&r.fut_plan, G=CH.guide;
  leg.innerHTML=r?('<b class="'+(r.side==='CE'?'up':'dn')+'">'+(r.side==='CE'?'▲ BREAK ABOVE ':'▼ BREAK BELOW ')+n(r.break_level)+'</b> · '+e(r.break_state||'')+(P?' · SL '+n(P.sl)+' · '+P.targets.map(t=>'T'+t.n+' '+n(t.price)).join(' · '):''))
    :'Signal இல்லை — guide lines (▲/▼), buyers/sellers zones, VAH / POC / VAL. Signal வந்தால் BREAK · SL · T1 · T2 · T3 தானாக வரும்.';
  guidePanel(G,r);
  if(!D||!D.ok){ el.innerHTML='<p class="fdh" style="padding:16px">'+e((D&&D.msg)||'Chart loading…')+'</p>'; killChart(); return; }
  note.textContent=(D.source||'')+' · '+(D.contract||{}).contract+' · '+D.tf+'m · pinch / scroll = zoom · drag = move · '+(D.note||'');
  const ok=typeof lwcLoad==='function'?await lwcLoad():false;
  if(!ok||!window.LightweightCharts){ el.innerHTML=candleSVG({candles:D.candles.map(c=>({t:c[0]-19800,o:c[1],h:c[2],l:c[3],c:c[4],complete:true,delta:0})),arrows:[]},d); return; }
  const LW=window.LightweightCharts, O=CH.opt, B=D.candles.filter((c,i,a)=>i===0||c[0]>a[i-1][0]);
  if(!CH.chart){ el.innerHTML='';
    CH.chart=LW.createChart(el,{height:chH(),layout:{background:{color:'#0b1220'},textColor:'#cbd5e1',fontSize:12},grid:{vertLines:{color:'#132036'},horzLines:{color:'#132036'}},
      crosshair:{mode:0},rightPriceScale:{borderColor:'#334155',scaleMargins:{top:.06,bottom:O.rsi?.34:.16}},timeScale:{borderColor:'#334155',rightOffset:10,barSpacing:9,timeVisible:true,secondsVisible:false},
      handleScroll:{mouseWheel:true,pressedMouseMove:true,horzTouchDrag:true,vertTouchDrag:false},handleScale:{axisPressedMouseMove:true,mouseWheel:true,pinch:true}});
    const auto=orig=>{ const x=orig(); if(x&&x.priceRange&&CH.ext){ x.priceRange.minValue=Math.min(x.priceRange.minValue,CH.ext[0]); x.priceRange.maxValue=Math.max(x.priceRange.maxValue,CH.ext[1]); } return x; };
    const cs={upColor:'#22c55e',downColor:'#ef4444',borderVisible:false,wickUpColor:'#22c55e',wickDownColor:'#ef4444',autoscaleInfoProvider:auto};
    CH.series=O.type==='line'?CH.chart.addLineSeries({color:'#e2e8f0',lineWidth:2,autoscaleInfoProvider:auto}):O.type==='bar'?CH.chart.addBarSeries({upColor:'#22c55e',downColor:'#ef4444',autoscaleInfoProvider:auto}):CH.chart.addCandlestickSeries(cs);
    if(O.vol){ CH.vol=CH.chart.addHistogramSeries({priceScaleId:'v',priceFormat:{type:'volume'},lastValueVisible:false,priceLineVisible:false}); CH.chart.priceScale('v').applyOptions({scaleMargins:{top:.88,bottom:0}}); }
    const ln=(c,w=1,st=0)=>CH.chart.addLineSeries({color:c,lineWidth:w,lineStyle:st,lastValueVisible:false,priceLineVisible:false,crosshairMarkerVisible:false});
    if(O.vwap) CH.ind.vwap=ln('#e879f9',2); if(O.ema9) CH.ind.e9=ln('#facc15'); if(O.ema21) CH.ind.e21=ln('#38bdf8'); if(O.ema50) CH.ind.e50=ln('#f97316');
    if(O.bb){ CH.ind.bbu=ln('#94a3b8',1,2); CH.ind.bbm=ln('#64748b',1,1); CH.ind.bbl=ln('#94a3b8',1,2); }
    if(O.st) CH.ind.st=CH.chart.addLineSeries({lineWidth:2,lastValueVisible:false,priceLineVisible:false,crosshairMarkerVisible:false});
    if(O.rsi){ CH.ind.rsi=CH.chart.addLineSeries({priceScaleId:'rsi',color:'#a78bfa',lineWidth:1,lastValueVisible:true,priceLineVisible:false});
      CH.chart.priceScale('rsi').applyOptions({scaleMargins:{top:.70,bottom:.13}}); [70,30].forEach(v=>CH.ind.rsi.createPriceLine({price:v,color:'#475569',lineWidth:1,lineStyle:2,axisLabelVisible:false,title:''})); }
    CH.chart.subscribeClick(p=>{ if(!CH.draw&&p&&p.time){ const t=p.time-19800, cols=fpCols(ST.fp), i=cols.findIndex(c=>c.t===t);
        if(i>=0){ CH.sel=t; ST.replay=i>=cols.length-1?null:i; FOLLOW.fp=false; render(ST.d); const fb=$('fp'); if(fb) fb.scrollIntoView({block:'nearest'}); } return; }
      if(!CH.draw||!p.point) return; const pr=CH.series.coordinateToPrice(p.point.y); if(pr==null) return;
      const L=ls.get('hl_'+ST.sym,[]); L.push(+pr.toFixed(2)); ls.set('hl_'+ST.sym,L.slice(-8)); CH.draw=false; const b=$('c-dr'); if(b){b.className='';b.textContent='✏ Line'} drawChart(ST.d||{}); });
    CH.chart.subscribeCrosshairMove(p=>{ const box=$('ohlc'); if(!box) return; const t=p&&p.time, c=t&&(CH.data&&CH.data.candles||[]).find(x=>x[0]===t);
      if(!c){ box.textContent=''; return; } const f=((ST.fp||{}).candles||[]).find(x=>x.t+19800===t&&ST.fp.tf===ST.tf);
      box.innerHTML=e(new Date((t)*1000).toISOString().slice(11,16))+' O '+n(c[1])+' H '+n(c[2])+' L '+n(c[3])+' C <b>'+n(c[4])+'</b> V '+k(c[5])+(f?' · <span class="up">B '+k(f.buy)+'</span> <span class="dn">S '+k(f.sell)+'</span> Δ '+(f.delta>0?'+':'')+k(f.delta):''); });
    try{ new ResizeObserver(()=>{ if(CH.chart) CH.chart.applyOptions({width:el.clientWidth}) }).observe(el); }catch(_){} }
  CH.ib=null;
  if(O.type==='line') CH.series.setData(B.map(c=>({time:c[0],value:c[4]})));
  else { const base=O.type==='ha'?ha(B):B.map(c=>({time:c[0],open:c[1],high:c[2],low:c[3],close:c[4]})), IM=new Map();
    (((d.pro||{}).edge||{}).inst||[]).filter(x=>x.status!=='FAILED').forEach(x=>IM.set(bt(x.t),x.side==='CE'?'#a855f7':'#ff00aa'));
    if(IM.size){ const sp=base.map(x=>IM.has(x.time)?{...x,color:IM.get(x.time),wickColor:IM.get(x.time),borderColor:'#ffffff'}:x); CH.series.setData(sp); CH.ib={a:sp,b:base,on:true}; }
    else CH.series.setData(base); }
  if(CH.vol) CH.vol.setData(B.map(c=>({time:c[0],value:c[5],color:c[4]>=c[1]?'rgba(34,197,94,.35)':'rgba(239,68,68,.35)'})));
  if(CH.ind.vwap) CH.ind.vwap.setData(vwap(B)); if(CH.ind.e9) CH.ind.e9.setData(ema(B,9)); if(CH.ind.e21) CH.ind.e21.setData(ema(B,21)); if(CH.ind.e50) CH.ind.e50.setData(ema(B,50));
  if(CH.ind.bbu){ const [u,m,l]=bb(B); CH.ind.bbu.setData(u); CH.ind.bbm.setData(m); CH.ind.bbl.setData(l); }
  if(CH.ind.st) CH.ind.st.setData(supertrend(B)); if(CH.ind.rsi) CH.ind.rsi.setData(rsi(B));
  const mk=(D.marks||[]).filter(m=>B.some(c=>c[0]===m.t)).map(m=>({time:m.t,position:m.side==='CE'?'belowBar':'aboveBar',color:m.side==='CE'?'#22c55e':'#ef4444',shape:m.side==='CE'?'arrowUp':'arrowDown',text:(m.side==='CE'?'BUY':'SELL')+(m.strong?' ★':'')}));
  if(O.guide&&G&&G.ok){ (G.marks||[]).forEach(m=>{ const t=bt(m.t-19800); if(B.some(c=>c[0]===t)) mk.push({time:t,position:m.side==='BUY'?'belowBar':'aboveBar',color:m.side==='BUY'?'#86efac':'#fca5a5',shape:'circle',text:m.side==='BUY'?'வாங்குபவர் அதிகம்':'விற்பவர் அதிகம்'}); }); }
  if(O.guide){ (((d.pro||{}).edge||{}).events||[]).filter(x=>x.kind!=='WEAK BREAK').slice(0,6).forEach(x=>{ const t=bt(x.t); if(!B.some(c=>c[0]===t)) return;
      mk.push({time:t,position:x.side==='CE'?'belowBar':'aboveBar',color:x.kind==='WEAK BREAK'?'#facc15':x.side==='CE'?'#4ade80':'#f87171',shape:'square',text:x.kind==='CONFIRMED BREAK'?'⚡'+n(x.price):x.kind==='WEAK BREAK'?'⚠':'🐋'}); }); }
  { (((d.pro||{}).edge||{}).inst||[]).forEach(x=>{ const t=bt(x.t); if(!B.some(c=>c[0]===t)) return;
      const st=x.status||'WAIT', bad=st==='FAILED';
      mk.unshift({time:t,position:x.side==='CE'?'belowBar':'aboveBar',color:bad?'#64748b':st==='CONFIRMED'?(x.side==='CE'?'#00e676':'#ff1744'):'#fbbf24',shape:bad?'circle':x.side==='CE'?'arrowUp':'arrowDown',size:bad?1:2,
        text:bad?'✗ '+x.kind+' failed':st==='CONFIRMED'?'🏦 '+x.kind+' ✓':'🏦 '+x.kind+'? confirm காத்திரு'}); }); }
  (((CH.data||{}).kbreaks)||[]).forEach(x=>{ if(!B.some(c=>c[0]===x.t)) return; const up=x.dir==='UP';
    mk.push({time:x.t,position:up?'belowBar':'aboveBar',color:up?'#22d3ee':'#fb7185',shape:up?'arrowUp':'arrowDown',text:(up?'⬆ மேலே உடைந்தது: ':'⬇ கீழே உடைந்தது: ')+(KLS[x.k]||x.k)}); });
  { const SS=strongSig(B); CH.ss=SS; SS.list.forEach(x=>mk.push({time:x.t,position:x.side==='BUY'?'belowBar':'aboveBar',color:x.side==='BUY'?'#00e676':'#ff1744',shape:x.side==='BUY'?'arrowUp':'arrowDown',size:2,
      text:(x.side==='BUY'?'STRONG BUY':'STRONG SELL')+(x.res?' '+x.res:'')})); }
  myLineAlerts(B);
  if(CH.series.setMarkers) CH.series.setMarkers(mk.sort((a,b)=>a.time-b.time));
  const PL=planLines(d), key=PL.filter(x=>/BREAK|SL|^T\d|→/.test(x[4])).map(x=>+x[0]); CH.ext=key.length?[Math.min(...key),Math.max(...key)]:null;
  { const L_=CH.ss&&CH.ss.last; if(L_&&!L_.done){ const up=L_.side==='BUY'; PL.push([L_.t1,'#22c55e',2,0,'T1 '+(up?'▲':'▼')+' '+n(L_.t1)+(CH.ss.p1!=null?' · '+CH.ss.p1+'%':''),0],[L_.t2,'#16a34a',2,0,'T2 '+n(L_.t2)+(CH.ss.p2!=null?' · '+CH.ss.p2+'%':''),0],[L_.sl,'#ef4444',2,2,'SL '+n(L_.sl),0]); } }
  CH.lines.forEach(l=>{try{CH.series.removePriceLine(l)}catch(_){}}); CH.blinkL=[]; CH.lines=PL.map(([p,c,w,st,t,bl])=>{ const L=CH.series.createPriceLine({price:+p,color:c,lineWidth:w,lineStyle:st,axisLabelVisible:true,title:t}); if(bl) CH.blinkL.push({L,c,w}); return L; });
  boardPanel(G);
  if(CH.fit){ const ts=CH.chart.timeScale(); ts.setVisibleLogicalRange({from:Math.max(0,B.length-70),to:B.length+6}); CH.fit=false; } }
function myLineAlerts(B){ const L=ls.get('hl_'+ST.sym,[])||[]; if(!L.length||B.length<3) return; const c=B[B.length-2], p=B[B.length-3];
  L.forEach(x=>{ if((p[4]-x)*(c[4]-x)<0){ const up=c[4]>x; fire('my|'+ST.sym+'|'+x+'|'+c[0],'level','🔔 '+ST.sym+' உங்க line '+n(x)+' '+(up?'மேலே':'கீழே')+' close ('+n(c[4])+')',c[0]-19800+tsec()); } }); }
/* v253 indication board: after a break → where it is going (T1/T2/T3 + historical reach %) · before → both sides */
function boardPanel(G){ const b=$('board'); if(!b) return; const BD=G&&G.ok?G.board:null;
  if(!CH.opt.guide){ b.style.display='none'; return; } if(!BD){ const sp=strongPanel(); if(sp){ setH(b,sp); b.style.display=''; } else b.style.display='none'; return; }
  const pc=p=>p==null?'<span class="fdh">–</span>':'<b class="'+(p>=60?'up':p>=40?'yl':'dn')+'">'+p+'%</b>';
  const rowT=(P)=>P.targets.map(t=>'<div>'+(t.hit?'✅':'🎯')+' T'+t.k+' <b>'+n(t.price)+'</b> · போக வாய்ப்பு '+pc(t.p)+'</div>').join('')+'<div class="fdh">SL '+n(P.sl)+' · R '+n(P.R)+(P.n?' · past breaks n='+P.n+(P.enough?'':' (குறைவு)'):' · history இன்னும் இல்லை')+(P.stop!=null?' · SL first '+P.stop+'%':'')+'</div>';
  let h=''; const r=ST.d&&ST.d.live&&ST.d.live.symbol===ST.sym?ST.d.live:null;
  if(r&&r.fut_plan&&r.break_level!=null){ const up=r.side==='CE', od=((BD.odds||{})[up?'UP':'DN'])||[], ltp=(G&&G.ltp)||0; b.style.borderColor=up?'#22c55e':'#ef4444';
    h='<div style="font-weight:900;font-size:14px" class="'+(up?'up':'dn')+'">'+(up?'🚀 மேலே போகிறது → CE':'🔻 கீழே போகிறது → PE')+' · '+e(r.break_state||'')+'</div><div class="fdh">Break '+n(r.break_level)+' · live paper setup</div>'+
      r.fut_plan.targets.map(t=>{ const p=od[Math.max(0,Math.min(2,Math.round(t.r)-1))]; const hit=(ltp-t.price)*(up?1:-1)>=0;
        return '<div>'+(hit?'✅':'🎯')+' T'+t.n+' <b>'+n(t.price)+'</b> ('+n(t.r)+'R) · போக வாய்ப்பு '+pc(p)+'</div>'; }).join('')+'<div class="fdh">Futures SL '+n(r.fut_plan.sl)+'</div>'; }
  else if(BD.mode==='BREAK'&&BD.active){ const A=BD.active, up=A.side==='UP'; b.style.borderColor=A.state==='FAILED'?'#f59e0b':up?'#22c55e':'#ef4444';
    h='<div style="font-weight:900;font-size:14px" class="'+(A.state==='FAILED'?'yl':up?'up':'dn')+'">'+(A.state==='FAILED'?'❌ BREAK FAILED':up?'🚀 மேலே போகிறது → '+A.opt:'🔻 கீழே போகிறது → '+A.opt)+'</div><div class="fdh">'+e(A.ta)+'</div>'+rowT(A); }
  else { b.style.borderColor='#334155'; h='<div style="font-weight:800">🧭 Break ஆனால் எங்கே போகும்?</div>'+(BD.pre||[]).map(P=>'<div style="margin-top:4px" class="'+(P.side==='UP'?'up':'dn')+'"><b>'+e(P.ta)+' → '+P.opt+'</b></div>'+rowT(P)).join(''); }
  { const K=((CH.data||{}).keylv)||[], lt=((CH.data||{}).candles||[]).slice(-1)[0]; if(K.length&&lt) h+='<div style="margin-top:4px;border-top:1px solid #334155;padding-top:3px"><b>📏 Key levels</b>'+
      K.map(x=>{ const ab=lt[4]>=x.price; return '<div>'+e(x.k)+' '+n(x.price)+' · <span class="'+(ab?'up':'dn')+'">'+(ab?'மேலே ▲':'கீழே ▼')+'</span> <small class="fdh">'+e(KLN[x.k]||x.label||'')+'</small></div>'; }).join('')+'</div>'; }
  h=strongPanel()+h;
  setH(b,h+'<small class="fdh" title="'+e(BD.rule||'')+'">% = past same-type breaks ('+e(BD.src||'')+', '+(BD.days||0)+' நாள்) · promise இல்லை</small>'); b.style.display=''; }
setInterval(()=>{ try{ const on=Math.floor(Date.now()/600)%2===0; (CH.blinkL||[]).forEach(x=>x.L.applyOptions({color:on?x.c:'#ffffff',lineWidth:on?x.w:x.w+1}));
  if(CH.ib&&CH.series){ CH.ib.on=!CH.ib.on; CH.series.setData(CH.ib.on?CH.ib.a:CH.ib.b); } }catch(_){} },650);
function guidePanel(G,r){ const box=$('gbox'), msg=$('gmsg'); if(!box||!msg) return;
  if(!CH.opt.guide){ box.style.display='none'; return; } box.style.display='';
  if(!G||!G.ok){ setH(box,'🤖 <b>AI guide</b> · '+e((G&&G.msg)||'loading…')); setH(msg,''); return; }
  const V=G.verdict;
  setH(box,(V?'<div class="'+(V.gate==='TAKE'?'up':'yl')+'" style="font-weight:800">'+(V.gate==='TAKE'?'✅ TAKE (paper)':'⏳ WAIT')+' · '+e(G.flow_ta)+'</div>':'<div class="'+(G.flow==='BUYERS'?'up':G.flow==='SELLERS'?'dn':'yl')+'">🤖 '+e(G.flow_ta)+'</div>')+
    '<div>'+e(G.head)+'</div>'+(V?'<div>'+e(V.ta)+'</div>':'')+'<small>▾ tap</small>');
  setH(msg,(G.messages||[]).map(m=>'<div style="padding:4px 0;border-bottom:1px dashed #22384f" class="'+(m.side==='BUY'?'up':'dn')+'">'+e(m.ta)+'</div>').join('')+
    (V?'<div style="margin-top:6px"><b>Footprint gate</b><br>'+V.why.map(e).join('<br>')+(V.break_quality&&V.break_quality.length?'<br><b>Break quality</b><br>'+V.break_quality.map(e).join('<br>'):'')+'</div>':'')+
    '<small>'+e(G.note)+'</small>'+(G.ai_last&&!CH.ai?'<div class="box"><small>'+e(G.ai_last.label)+' · '+time(G.ai_last.t)+'</small><div style="white-space:pre-wrap">'+e(G.ai_last.text)+'</div></div>':'')); }
async function askAI(){ const b=$('aigo'), out=$('aians'); if(!b||b.disabled) return; b.disabled=true; out.innerHTML='<span class="yl">🤖 AI யோசிக்கிறது… (10–30 s)</span>';
  try{ const r=await post('/api/footdex/ai',{symbol:ST.sym,q:$('aiq').value}); CH.ai=r;
    out.innerHTML=r.ok?'<div class="box"><small>'+e(r.label)+' · '+e(r.model)+' · today '+r.used+'/'+r.max+'</small><div style="white-space:pre-wrap;font-size:15px">'+e(r.text)+'</div></div>':'<span class="dn">'+e(r.msg)+'</span>';
  }catch(err){ out.innerHTML='<span class="dn">AI call failed</span>'; } finally{ b.disabled=false; } }
/* ───────── easy plan (எப்படி எடுப்பது) ───────── */
function easyHTML(r){ const P=r.fut_plan, up=r.side==='CE', st=r.break_state||'WAITING FOR BREAK';
  const step=(i,t,ok)=>'<div class="row" style="justify-content:flex-start;gap:10px;padding:6px 0;border-bottom:1px dashed #22384f"><b style="font-size:18px;min-width:26px">'+i+'</b><span style="flex:1">'+t+'</span>'+(ok==null?'':'<span class="'+(ok?'pass':'yl')+'">'+(ok?'✓':'⏳')+'</span>')+'</div>';
  const broke=/BREAK CONFIRMED|RETEST|CONTINUATION/.test(st);
  return '<div class="box" style="margin-top:8px;border:2px solid #60a5fa"><h3>🧭 எப்படி எடுப்பது (paper)</h3>'+
   step('1','Futures '+e(r.symbol)+' 5-min candle <b>'+n(r.break_level)+'</b>-க்கு '+(up?'மேல்':'கீழ்')+' close ஆகணும் → <b>'+e(st)+'</b>',broke)+
   step('2','Option <b>'+e(r.symbol)+' '+n(r.strike)+' '+e(r.side)+'</b> premium <b>₹'+n(r.trigger)+' – ₹'+n(r.ceiling)+'</b>-க்குள் மட்டும் வாங்கு · '+n(r.lots||1)+' lot',r.status==='ACTIVE')+
   step('3','Stoploss: premium <b class="dn">₹'+n(r.sl)+'</b>'+(P?' அல்லது futures <b class="dn">'+n(P.sl)+'</b> '+(up?'கீழ்':'மேல்')+' close':''),null)+
   step('4','Targets (futures): '+(P?P.targets.map(t=>'<b class="up">T'+t.n+' '+n(t.price)+'</b>'+(t.premium?' ≈₹'+n(t.premium):'')).join(' · '):e((r.objectives||[]).map(n).join(' / ')))+
     '<br><small>Paper exit = premium T1 ₹'+n((r.targets||[])[0])+' · T2/T3 = trail பண்ணி பிடிக்கலாம் (SL breakeven-க்கு நகரும்)</small>',null)+
   step('5',(r.status==='CONFIRMED'?'Entry expires '+time(r.until)+' — range தாண்டினால் chase வேண்டாம்':'Running P&L '+money(r.mark)),null)+
   '<small>Futures T1/T2/T3 = volume-profile / swing levels (இல்லையெனில் R projection). ≈₹ = delta estimate. Signal-ல் fix ஆனது, மாறாது.</small></div>'; }
/* ───────── 14 numeric footprint ───────── */
function fpCols(fp){ /* Angel One candles (time, OHLC, volume) merged with the FOOTDEX footprint of the same candle */
  const F=(fp&&fp.candles)||[], A=(CH.data&&CH.data.ok&&CH.data.tf===ST.tf)?CH.data.candles:[], byT=new Map(F.map(c=>[c.t,c]));
  if(!A.length) return F.map(c=>({t:c.t,o:c.o,h:c.h,l:c.l,c:c.c,v:null,fp:c,src:'ticks'}));
  const cols=A.map(a=>{const t=a[0]-19800; return {t,o:a[1],h:a[2],l:a[3],c:a[4],v:a[5],fp:byT.get(t)||null,src:'angel'}});
  F.forEach(c=>{ if(!cols.some(x=>x.t===c.t)&&c.t>cols[cols.length-1].t) cols.push({t:c.t,o:c.o,h:c.h,l:c.l,c:c.c,v:null,fp:c,src:'ticks'}); });
  return cols; }
/* எளிய view: each candle in one Tamil line — who won, how strong, what it means */
function fpStory(col,prev,w){ const f=col.fp; if(!f) return null; const tot=(f.buy+f.sell)||1, bp=Math.round(100*f.buy/tot), dp=f.delta_pct||0;
  const win=dp>=8?'BUY':dp<=-8?'SELL':'EVEN', str=Math.abs(dp)>=30?'மிக பலம்':Math.abs(dp)>=15?'பலம்':'லேசா';
  const run=(a)=>{ let best=[],cur=[]; [...a].sort((x,y)=>x-y).forEach(p=>{ cur=cur.length&&Math.abs(p-cur[cur.length-1]-w)<w/2?cur.concat(p):[p]; if(cur.length>best.length) best=cur; }); return best; };
  const sb=run(f.buy_imb), ss=run(f.sell_imb), up=col.c>=col.o, notes=[];
  if(sb.length>=3) notes.push('🟩 '+n(sb[0])+'–'+n(sb[sb.length-1])+'-ல் buyers வரிசையா வாங்கினாங்க → அது support');
  if(ss.length>=3) notes.push('🟥 '+n(ss[0])+'–'+n(ss[ss.length-1])+'-ல் sellers வரிசையா விற்றாங்க → அது resistance');
  if(win==='BUY'&&!up) notes.push('⚠ buyers அதிகம் ஆனா candle சிவப்பு — மேலே sellers தடுக்கிறாங்க (absorption)');
  if(win==='SELL'&&up) notes.push('⚠ sellers அதிகம் ஆனா candle பச்சை — கீழே buyers தாங்குறாங்க (absorption)');
  if(prev&&prev.fp&&Math.sign(prev.fp.delta)!==Math.sign(f.delta)&&Math.abs(dp)>=15) notes.push('🔄 முந்தைய candle-க்கு எதிர் பக்கம் திரும்பியது');
  const say=win==='BUY'?(up?'விலை மேலே போக வாய்ப்பு.':'காத்திரு — விலை இன்னும் ஏறலை.'):win==='SELL'?(!up?'விலை கீழே போக வாய்ப்பு.':'காத்திரு — விலை இன்னும் இறங்கலை.'):'யாரும் ஜெயிக்கலை — காத்திரு.';
  return {win,bp,str,notes,say,dp}; }
/* one candle drawn to scale + buy(green)/sell(red) bar at every price of that candle */
function fpCandleSVG(col,lo,hi,W,H){ const f=col.fp, pad=6, y=p=>pad+(hi-p)/((hi-lo)||1)*(H-2*pad), up=col.c>=col.o, cc=up?'#22c55e':'#ef4444', cx=18;
  let g='<line x1="'+cx+'" x2="'+cx+'" y1="'+y(col.h)+'" y2="'+y(col.l)+'" stroke="'+cc+'" stroke-width="2"/>'+
    '<rect x="'+(cx-9)+'" width="18" y="'+Math.min(y(col.o),y(col.c))+'" height="'+Math.max(2,Math.abs(y(col.o)-y(col.c)))+'" fill="'+cc+'" rx="2"/>';
  if(f&&f.cells&&f.cells.length){ const mx=Math.max(...f.cells.map(x=>Math.max(x[1],x[2])))||1, bw=(W-cx-18)/2, mid=cx+16+bw, rh=Math.max(3,Math.min(14,(H-2*pad)/Math.max(f.cells.length,1)-1));
    g+='<line x1="'+mid+'" x2="'+mid+'" y1="'+pad+'" y2="'+(H-pad)+'" stroke="#334155"/>';
    f.cells.forEach(x=>{ const yy=y(x[0])-rh/2, sw=bw*x[1]/mx, bwid=bw*x[2]/mx, imb=(f.buy_imb||[]).includes(x[0])?'#86efac':(f.sell_imb||[]).includes(x[0])?'#fca5a5':null;
      g+='<rect x="'+(mid-sw)+'" y="'+yy+'" width="'+sw+'" height="'+rh+'" fill="#ef4444" opacity=".85"/><rect x="'+mid+'" y="'+yy+'" width="'+bwid+'" height="'+rh+'" fill="#22c55e" opacity=".85"/>'+(imb?'<rect x="'+(mid-bw)+'" y="'+yy+'" width="'+(2*bw)+'" height="'+rh+'" fill="none" stroke="'+imb+'" stroke-width="1.5"/>':''); });
    if(f.poc) g+='<line x1="'+(cx-12)+'" x2="'+(W-2)+'" y1="'+y(f.poc)+'" y2="'+y(f.poc)+'" stroke="#eab308" stroke-dasharray="3 2" stroke-width="1.5"/>'; }
  return '<svg width="'+W+'" height="'+H+'" style="flex:none">'+g+'</svg>'; }
function fpStrip(cols){ const B=cols.slice(-8), lo=Math.min(...B.map(c=>c.l)), hi=Math.max(...B.map(c=>c.h)), H=120, pad=8, y=p=>pad+(hi-p)/((hi-lo)||1)*(H-2*pad), cw=40;
  let g=''; B.forEach((c,i)=>{ const x=i*cw+cw/2, up=c.c>=c.o, cc=up?'#22c55e':'#ef4444', dp=c.fp?c.fp.delta_pct||0:null, lab=dp==null?'–':dp>=8?'B':dp<=-8?'S':'=', lc=dp==null?'#64748b':dp>=8?'#22c55e':dp<=-8?'#ef4444':'#eab308';
    g+='<g class="fd-fpc" data-t="'+c.t+'" style="cursor:pointer"><rect x="'+(i*cw)+'" y="0" width="'+cw+'" height="'+(H+34)+'" fill="transparent"/><line x1="'+x+'" x2="'+x+'" y1="'+y(c.h)+'" y2="'+y(c.l)+'" stroke="'+cc+'" stroke-width="2"/><rect x="'+(x-8)+'" width="16" y="'+Math.min(y(c.o),y(c.c))+'" height="'+Math.max(2,Math.abs(y(c.o)-y(c.c)))+'" fill="'+cc+'" rx="2"/>'+
      '<circle cx="'+x+'" cy="'+(H+8)+'" r="8" fill="'+lc+'"/><text x="'+x+'" y="'+(H+12)+'" text-anchor="middle" font-size="11" font-weight="800" fill="#04130b">'+lab+'</text><text x="'+x+'" y="'+(H+30)+'" text-anchor="middle" font-size="10" fill="#94a3b8">'+e(time(c.t).slice(0,5))+'</text></g>'; });
  return '<div class="box" style="margin-top:0"><b>📊 கடைசி candles (Angel chart மாதிரி)</b><div class="scroll"><svg width="'+(B.length*cw)+'" height="'+(H+36)+'">'+g+'</svg></div><small>கீழே வட்டம்: <span class="up">B = buyers ஜெயிச்சாங்க</span> · <span class="dn">S = sellers</span> · <span class="yl">= சமம்</span> · candle-ஐ தொட்டால் chart-ல் காட்டும்</small></div>'; }
/* v262 side indicator: ▲ BUY பக்கம் / ▼ SELL பக்கம் / ⏸ WAIT with buyers % vs sellers % (estimated footprint) */
function fpSideBox(bp,mv,lab,big){ const sp=100-bp; let side='WAIT', why='சமம் — காத்திரு';
  if(bp>=60&&mv>=0){ side='BUY'; why='buyers ஜெயிக்கிறாங்க + விலை ஏறுது'; } else if(sp>=60&&mv<=0){ side='SELL'; why='sellers ஜெயிக்கிறாங்க + விலை இறங்குது'; }
  else if(bp>=60){ why='buyers அதிகம் ஆனா விலை இறங்குது (மேலே தடுப்பு) — காத்திரு'; } else if(sp>=60){ why='sellers அதிகம் ஆனா விலை ஏறுது (கீழே தாங்கல்) — காத்திரு'; }
  const c=side==='BUY'?'#22c55e':side==='SELL'?'#ef4444':'#eab308', ar=side==='BUY'?'▲':side==='SELL'?'▼':'⏸', t=side==='BUY'?'BUY பக்கம்':side==='SELL'?'SELL பக்கம்':'WAIT';
  return '<div style="'+(big?'display:flex;gap:12px;align-items:center;margin:0 0 8px;padding:8px 12px;':'flex:0 0 108px;text-align:center;padding:6px;')+'border:2px solid '+c+';border-radius:12px;background:rgba(15,23,42,.6)">'+
    '<div style="font-size:'+(big?34:30)+'px;line-height:1;color:'+c+';font-weight:900">'+ar+'</div><div style="'+(big?'flex:1':'')+'"><div style="font-weight:900;color:'+c+';font-size:'+(big?17:14)+'px">'+t+'</div>'+
    '<div style="font-size:'+(big?14:12)+'px"><span class="up">Buyers '+bp+'%</span> · <span class="dn">Sellers '+sp+'%</span></div>'+
    '<div class="fdh" style="font-size:11px">'+e(lab)+(big?' · '+e(why):'')+'</div></div></div>'; }
function fpSimple(fp){ const cols=fpCols(fp).filter(c=>c.fp); if(!cols.length) return '<p class="fdh">Footprint இன்னும் இல்லை.</p>';
  const w=(fp&&fp.width)||.05, sec=tsec(), now=Date.now()/1000, B=cols.slice(-6).reverse(), G=CH.guide;
  const all=fpCols(fp); let h=(G&&G.ok?'<div class="box" style="border:2px solid #60a5fa;margin-top:0"><b>🧭 இப்போ என்ன?</b><div style="font-size:15px">'+e(G.head)+'</div><div class="'+(G.flow==='BUYERS'?'up':G.flow==='SELLERS'?'dn':'yl')+'">'+e(G.flow_ta)+'</div></div>':'')+fpStrip(all);
  { const D3=cols.filter(c=>now>=c.t+sec).slice(-3); if(D3.length){ const bs=D3.reduce((a,c)=>a+(c.fp.buy||0),0), ss=D3.reduce((a,c)=>a+(c.fp.sell||0),0), bp=bs+ss?Math.round(bs/(bs+ss)*100):50, mv=D3[D3.length-1].c-D3[0].o;
      h+=fpSideBox(bp,mv,'கடைசி '+D3.length+' முடிந்த candles',true); } }
  B.forEach((col,i)=>{ const st=fpStory(col,cols[cols.length-1-i-1],w); if(!st) return; const c=st.win==='BUY'?'#22c55e':st.win==='SELL'?'#ef4444':'#eab308', done=now>=col.t+sec;
    h+='<div class="box fd-fpc" data-t="'+col.t+'" style="border-left:6px solid '+c+';border-radius:12px;cursor:pointer">'+
     '<div class="row"><b style="font-size:16px">'+e(time(col.t).slice(0,5))+'–'+e(time(col.t+sec).slice(0,5))+' '+(done?'✅':'⏳')+'</b>'+
     '<b style="font-size:17px;color:'+c+'">'+(st.win==='BUY'?'🟢 Buyers ஜெயிச்சாங்க':st.win==='SELL'?'🔴 Sellers ஜெயிச்சாங்க':'🟡 சமம்')+'</b></div>'+
     '<div style="display:flex;gap:10px;align-items:flex-start;margin-top:6px">'+fpCandleSVG(col,Math.min(col.l,...(col.fp.cells||[]).map(x=>x[0])),Math.max(col.h,...(col.fp.cells||[]).map(x=>x[0])),120,130)+'<div style="flex:1;min-width:0">'+
     '<div class="meter" style="height:22px;margin:0 0 6px"><div style="width:'+st.bp+'%;background:#22c55e">'+(st.bp>=25?'வாங்கினது '+st.bp+'%':'')+'</div><div style="width:'+(100-st.bp)+'%;background:#ef4444">'+(100-st.bp>=25?'விற்றது '+(100-st.bp)+'%':'')+'</div></div>'+
     '<div>பலம்: <b>'+e(st.str)+'</b> · delta '+(col.fp.delta>0?'+':'')+k(col.fp.delta)+' · candle '+(col.c>=col.o?'<span class="up">பச்சை ▲</span>':'<span class="dn">சிவப்பு ▼</span>')+' '+n(col.o)+' → '+n(col.c)+'</div>'+
     st.notes.map(x=>'<div class="fdh" style="color:#e2ecf7">'+e(x)+'</div>').join('')+'</div>'+fpSideBox(st.bp,col.c-col.o,done?'இந்த candle':'உருவாகிறது',false)+'</div><div style="margin-top:4px"><b>➜ '+e(st.say)+'</b></div></div>'; });
  return h+'<small>Candle அருகே: <span class="dn">சிவப்பு = அந்த விலையில் விற்றது</span>, <span class="up">பச்சை = வாங்கியது</span>, கட்டம் போட்டது = imbalance, மஞ்சள் கோடு = அதிக trade விலை (POC).<br>எளிய view: ஒவ்வொரு candle-லும் வாங்கியவர் (பச்சை) vs விற்றவர் (சிவப்பு). Delta = வாங்கியது − விற்றது. ESTIMATED footprint · paper only. Candle-ஐ தொட்டால் chart-ல் காட்டும்.</small>'; }
function fpHTML(fp){ const cols=fpCols(fp); if(!cols.length) return '<p class="fdh">'+e((fp&&fp.msg)||'Footprint இன்னும் இல்லை.')+'</p>';
  const vbar='<div class="chips" style="margin-bottom:8px"><button class="fd-fpv'+(ST.fpv!=='num'?' on':'')+'" data-v="simple">🙂 எளிய view</button><button class="fd-fpv'+(ST.fpv==='num'?' on':'')+'" data-v="num">🔢 எண்கள் view</button></div>';
  if(ST.fpv!=='num') return vbar+fpSimple(fp);
  const sec=tsec(), now=Date.now()/1000, end=ST.replay==null?cols.length:Math.min(cols.length,ST.replay+1), cnt=Math.round(8/ST.zoom), B=cols.slice(Math.max(0,end-cnt),end);
  const w=(fp&&fp.width)||0.05, lo=Math.min(...B.map(c=>c.l)), hi=Math.max(...B.map(c=>c.h));
  let k0=Math.floor(lo/w+1e-7), k1=Math.floor(hi/w+1e-7); if(k1-k0>160) k0=k1-160;
  const px=[]; for(let q=k1;q>=k0;q--) px.push(+(q*w).toFixed(2));
  const near=(p,list)=>list.some(x=>Math.abs(x-p)<w/2);
  const allc=B.flatMap(c=>c.fp?c.fp.cells:[]), maxc=Math.max(1,...allc.map(c=>Math.max(c[1],c[2]))), prof=new Map((fp.profile||[]).map(p=>[p[0],p[1]])), pmax=Math.max(1,...(fp.profile||[]).map(p=>p[1]));
  const vp=fp.vp||{}, ar=fp.arrows||[];
  const shade=(v,buy,imb)=>{const a=Math.min(.92,.12+.8*v/maxc); return 'background:'+(buy?'rgba(34,197,94,'+a+')':'rgba(239,68,68,'+a+')')+';color:'+(a>.5?'#04130b':'#e2ecf7')+(imb?';font-weight:900;box-shadow:inset 0 0 0 1px '+(buy?'#bbf7d0':'#fecaca'):'')};
  const sel=CH.sel;
  let h=vbar+'<div class="scroll" style="max-height:600px"><div class="fp" style="--w:'+Math.round(46*ST.zoom)+'px;--h:'+Math.round(18*Math.min(1.3,ST.zoom))+'px">';
  h+='<div class="ps"><div class="hd" style="height:86px;align-items:flex-end;padding-bottom:4px">PRICE</div>'+px.map(p=>'<div class="c"><div class="vb" style="width:'+Math.round(80*(prof.get(p)||0)/pmax)+'px"></div><b class="'+(near(p,[vp.poc])?'yl':near(p,[vp.vah,vp.val])?'bl':'')+'">'+n(p)+(near(p,[vp.poc])?' POC':near(p,[vp.vah])?' VAH':near(p,[vp.val])?' VAL':'')+'</b></div>').join('')+
    ['Angel volume','Footprint vol','Buy','Sell','Delta','Delta %','CVD','Max imb','POC'].map(x=>'<div class="ft" style="text-align:left">'+x+'</div>').join('')+'</div>';
  B.forEach(col=>{ const f=col.fp, m=new Map(((f&&f.cells)||[]).map(c=>[c[0],c])), a=ar.find(z=>z.t===col.t), up=col.c>=col.o;
    const done=now>=col.t+sec, left=Math.max(0,Math.round(col.t+sec-now)), cov=f&&col.v?Math.round(100*f.total/col.v):null;
    const bodyLo=Math.min(col.o,col.c), bodyHi=Math.max(col.o,col.c), cc=up?'#22c55e':'#ef4444';
    h+='<div class="col fd-fpc" data-t="'+col.t+'" style="cursor:pointer'+(sel===col.t?';background:#13294a':'')+'">'+
      '<div class="hd" style="height:86px;flex-direction:column;gap:0;font-size:10.5px;line-height:1.2;white-space:normal;text-align:center;max-width:calc(var(--w)*2 + 16px)">'+
        '<b style="font-size:12px">'+e(time(col.t).slice(0,5))+'<span class="fdh">–'+e(time(col.t+sec).slice(0,5))+'</span></b>'+
        '<span class="'+(done?'up':'yl')+'">'+(done?'✅ closed':'⏳ '+Math.floor(left/60)+':'+String(left%60).padStart(2,'0'))+'</span>'+
        '<span class="fdh">'+(col.src==='angel'?'Angel ':'')+'O '+n(col.o)+'</span><span>C <b class="'+(up?'up':'dn')+'">'+n(col.c)+'</b></span>'+
        (a?'<span class="arrow" style="background:'+(a.side==='CE'?'#14532d;color:#86efac':'#7f1d1d;color:#fecaca')+'">'+(a.side==='CE'?'▲BUY':'▼SELL')+'</span>':'')+'</div>'+
      px.map(p=>{ const c=m.get(p), inBody=p+w>bodyLo&&p<=bodyHi, inWick=p+w>col.l&&p<=col.h;
        const bar='<i style="display:inline-block;width:6px;align-self:stretch;margin-right:2px;border-radius:2px;background:'+(inBody?cc:inWick?'transparent':'transparent')+';'+(!inBody&&inWick?'border-left:2px solid '+cc+';width:4px':'')+'"></i>';
        if(!c) return '<div class="c">'+bar+'<span></span><span></span></div>';
        return '<div class="c'+(f&&p===f.poc?' poc':'')+'">'+bar+'<span style="'+shade(c[1],false,f.sell_imb.includes(p))+'">'+k(c[1])+'</span><span style="'+shade(c[2],true,f.buy_imb.includes(p))+'">'+k(c[2])+'</span></div>'}).join('')+
      '<div class="ft">'+(col.v!=null?k(col.v):'–')+'</div>'+
      (f?'<div class="ft">'+k(f.total)+(cov!=null?' <span class="'+(cov>=80?'up':'yl')+'">'+cov+'%</span>':'')+'</div><div class="ft up">'+k(f.buy)+'</div><div class="ft dn">'+k(f.sell)+'</div><div class="ft '+col_(f.delta)+'">'+(f.delta>0?'+':'')+k(f.delta)+'</div>'+
        '<div class="ft '+col_(f.delta_pct)+'">'+pct(f.delta_pct)+'</div><div class="ft">'+k(f.cvd)+'</div><div class="ft">'+(f.max_imb?n(f.max_imb)+':1':'–')+'</div><div class="ft yl">'+n(f.poc)+'</div>'
        :'<div class="ft fdh" style="white-space:normal;line-height:1.2;padding:4px 2px;max-width:calc(var(--w)*2 + 16px)">'+(done?'footprint இல்லை — FOOTDEX அப்போ tick வாங்கல':'tick வருகிறது…')+'</div><div class="ft"></div><div class="ft"></div><div class="ft"></div><div class="ft"></div><div class="ft"></div><div class="ft"></div><div class="ft"></div>')+'</div>'; });
  const total=cols.length;
  h+='</div></div><div class="row" style="margin-top:6px"><span><button id="fd-zm">−</button> <button id="fd-zp">+</button> zoom · '+B.length+' candles</span>'+
   '<span style="flex:1;min-width:160px"><input type="range" id="fd-rp" min="0" max="'+(total-1)+'" value="'+(ST.replay==null?total-1:ST.replay)+'" style="width:100%"></span><button id="fd-live">⏵ Live</button></div>'+
   '<small>ஒவ்வொரு column = Angel One chart-ல் அதே நேர candle (நேரம் · ✅ closed / ⏳ forming · Angel O/C · candle body/wick இடது கோட்டில்). '+
   'Footprint vol % = FOOTDEX tick volume ÷ Angel candle volume (coverage). Column-ஐ தொட்டால் chart-ல் அந்த candle; chart candle-ஐ தொட்டால் இங்கே வரும். '+
   'Bid (sell, red) × Ask (buy, green) · bold = imbalance ≥'+n(((ST.d||{}).pro||{}).rules?.imb_ratio||3)+':1 · yellow box = candle POC · '+e(fp.note||'')+'</small>';
  return h; }
const col_=x=>x>0?'up':x<0?'dn':'';
function syncChartTo(t){ CH.sel=t; if(!CH.chart||!CH.data||!CH.data.candles) return; const T=t+19800, i=CH.data.candles.findIndex(c=>c[0]===T); if(i<0) return;
  try{ const ts=CH.chart.timeScale(), r=ts.getVisibleLogicalRange(), wdt=r?Math.max(20,r.to-r.from):60; ts.setVisibleLogicalRange({from:i-wdt*.7,to:i+wdt*.3});
    if(CH.chart.setCrosshairPosition) CH.chart.setCrosshairPosition(CH.data.candles[i][4],T,CH.series); }catch(_){} }
/* ───────── 15 volume profile ───────── */
function vpHTML(d){ const L=(d.pro||{}).levels||{}, P=((d.insight||{}).detail||{}).profile||{}, px=(d.pro||{}).ltp;
  const row=(name,v,ta,c='')=>v==null?'':'<tr><td><b class="'+c+'">'+e(name)+'</b> <small>'+e(ta||'')+'</small></td><td>'+n(v)+'</td><td class="'+col(px-v)+'">'+(px?(px-v>0?'+':'')+n(px-v):'–')+'</td></tr>';
  const pv=L.prev;
  return tbl(['Level','Price','Distance'],[
    row('POC',L.poc,'அதிக Volume நடந்த விலை (60 min)','yl'),row('Developing POC',L.developing_poc,'இன்று இதுவரை','yl'),
    row('VAH',L.vah,'Value Area மேல்பகுதி','bl'),row('VAL',L.val,'Value Area கீழ்பகுதி','bl'),
    row('Session VWAP',L.vwap,'சராசரி volume விலை','pu'),row('AVWAP (from day high)',L.avwap_high,'உச்சத்திலிருந்து'),row('AVWAP (from day low)',L.avwap_low,'தாழ்விலிருந்து'),
    row('Opening range high',L.or_high,'முதல் 15 நிமிஷம்'),row('Opening range low',L.or_low,'முதல் 15 நிமிஷம்'),
    ...(pv?[row('Previous day POC',pv.poc,e(pv.day||'')+' · '+(pv.source||''),'yl'),row('Previous VAH',pv.vah,''),row('Previous VAL',pv.val,''),
            row('Previous day high',pv.high,''),row('Previous day low',pv.low,'')]:[]),
    ...(L.hvn||[]).map(v=>row('HVN',v,'அதிக வர்த்தகம் நடைபெற்ற பகுதி')),...(L.lvn||[]).map(v=>row('LVN',v,'குறைந்த வர்த்தகம் நடைபெற்ற பகுதி')),
    ...(L.liquidity||[]).map(z=>row('Liquidity',z.price,z.kind))],'w1')+
   (pv?'':'<small>Previous session: இன்னும் இல்லை — முதல் நாள் Angel 1-min candles-ல் இருந்து estimate ஆகும் (background).</small>')+
   (P.migration?'<div>Value migration: <b>'+e(P.migration[0])+'</b> — '+e(P.migration[1])+'</div>':'')+(P.acceptance?'<div>'+e(P.acceptance[1])+'</div>':'')+
   ((P.events||[]).map(x=>'<div><b>'+e(x.k)+'</b> — '+e(x.ta)+'</div>').join('')); }
/* ───────── 16 delta / CVD / imbalance stats ───────── */
function dstatHTML(d,fp){ const C=(fp&&fp.candles)||[], b=C.filter(x=>x.complete).slice(-1)[0], dev=C.slice(-1)[0], p=((d.insight||{}).detail||{}).press||{};
  if(!b&&!dev) return '<p class="fdh">Candle இன்னும் இல்லை.</p>';
  const z=b||dev; const B=C.slice(-24), m=Math.max(1,...B.map(x=>Math.abs(x.delta)));
  let s='<svg viewBox="0 0 600 90" style="width:100%">'+B.map((x,i)=>{const h=40*Math.abs(x.delta)/m;return '<rect x="'+(i*25+2)+'" y="'+(x.delta>=0?45-h:45)+'" width="20" height="'+Math.max(1,h)+'" fill="'+(x.delta>=0?'#22c55e':'#ef4444')+'" opacity="'+(x.complete?1:.5)+'"/>'}).join('')+'<line x1="0" x2="600" y1="45" y2="45" stroke="#334155"/></svg>';
  return '<div class="grid">'+kv('Volume',k(z.total))+kv('Delta',(z.delta>0?'+':'')+k(z.delta),col(z.delta))+kv('Delta %',pct(z.delta_pct),col(z.delta_pct))+kv('CVD',k(z.cvd),col(z.cvd))+
   kv('Buy stack',n(z.buy_imb.length)+' lvls','up')+kv('Sell stack',n(z.sell_imb.length)+' lvls','dn')+kv('Max imbalance',z.max_imb?n(z.max_imb)+':1':'–')+
   kv('Buyers / Sellers',p.buy_pct==null?'–':p.buy_pct+'% / '+p.sell_pct+'%')+'</div>'+s+'<small>'+tfl(ST.tf)+' candles · last completed '+time(z.t)+' · ESTIMATED</small>'; }
/* ───────── 17 strategies ───────── */
const STRATS=[['ALL','All'],['FOOTDEX Core (stack + profile)','Core'],['A · POC Bounce','POC Bounce'],['B · Value Area Reversal','Value Reversal'],['C · Breakout and Retest','Break & Retest']];
const RULES={'FOOTDEX Core (stack + profile)':'3+ stacked imbalance · delta ≥12% · value breakout / retest / POC cross / rejection · expanding volume · 15m aligned',
 'A · POC Bounce':'Previous session POC test → rejection candle with aligned delta + imbalance → a LATER completed candle breaks the rejection high (BUY) / low (SELL)',
 'B · Value Area Reversal':'Sweep above previous VAH, close back inside value with −delta + sell imbalance → SELL (PE). Sweep below VAL, recover inside with +delta + buy imbalance → BUY (CE)',
 'C · Breakout and Retest':'2 closes beyond previous VAH / VAL → retest within 1 bin → close holds with delta + imbalance + volume ≥ median → continuation'};
function stratHTML(d){ const P=d.pro||{}, ps=(P.paper_stats||{}).strategies||{}, pst=P.pro_state||{};
  return '<div class="chips">'+STRATS.map(([id,l])=>'<button class="fd-sb'+(ST.strat===id?' on':'')+'" data-k="'+e(id)+'">'+e(l)+'</button>').join('')+'</div>'+
   STRATS.slice(1).filter(([id])=>ST.strat==='ALL'||ST.strat===id).map(([id,l])=>{const m=ps[id]||{};
     return '<div class="box" style="margin-top:6px"><b>'+e(id)+'</b><div class="fdh">'+e(RULES[id])+'</div><small>Paper: '+(m.n?m.n+' trades · win '+pct(m.win_pct)+' · net '+money(m.net):'no trades yet')+'</small></div>'}).join('')+
   (pst.rej?'<div class="yl">A · rejection candle waiting for break: '+e(pst.rej.side)+' high '+n(pst.rej.h)+' low '+n(pst.rej.l)+'</div>':'')+
   (pst.brk?'<div class="yl">C · breakout waiting for retest: '+e(pst.brk.side)+' level '+n(pst.brk.level)+'</div>':'')+
   '<small>Original video rules: videos could not be opened here — these are the rules written in your spec. All thresholds are test settings, not proven.</small>'; }
/* ───────── 18 OI & gamma ───────── */
async function loadOI(force){ if(!OPEN.has('oi')) return; if(!force&&Date.now()-ST.oiT<20000) return; ST.oiT=Date.now();
  try{ const r=await fetch('/api/footdex/oi?symbol='+encodeURIComponent(ST.sym),{cache:'no-store'}); ST.oi=await r.json(); }catch(err){ ST.oi={ok:false,msg:'OI fetch failed'} } setH($('oi'),sec('oi','🧮 OI & Gamma analyzer',oiHTML(ST.oi))); }
function oiHTML(o){ if(!o) return '<p class="fdh">Loading…</p>'; if(!o.ok) return '<p class="fdh">'+e(o.msg||'OI data இல்லை')+'</p>';
  const S=[...new Set(o.chain.map(x=>x.strike))];
  const rows=S.map(s=>{const c=o.chain.find(x=>x.strike===s&&x.type==='CE')||{}, p=o.chain.find(x=>x.strike===s&&x.type==='PE')||{};
    return '<tr'+(s===o.atm?' style="background:#13294a"':'')+'><td class="'+(o.top_call.some(t=>t.strike===s)?'dn':'')+'">'+k(c.oi)+'</td><td class="'+col(c.oi_chg_day)+'">'+(c.oi_chg_day==null?'–':k(c.oi_chg_day))+'</td><td>'+n(c.ltp)+'</td><td>'+n(c.iv)+'</td><td>'+n(c.delta)+'</td><td>'+(c.gamma==null?'–':c.gamma.toFixed(4))+'</td>'+
     '<td style="text-align:center"><b>'+n(s)+'</b>'+(s===o.atm?' ATM':'')+'</td><td>'+n(p.ltp)+'</td><td>'+n(p.iv)+'</td><td>'+n(p.delta)+'</td><td class="'+col(p.oi_chg_day)+'">'+(p.oi_chg_day==null?'–':k(p.oi_chg_day))+'</td><td class="'+(o.top_put.some(t=>t.strike===s)?'up':'')+'">'+k(p.oi)+'</td></tr>'});
  return '<div class="grid">'+kv('Spot ('+e(o.spot_src)+')',n(o.spot))+kv('Expiry',e(o.expiry)+' · '+o.dte+'d')+kv('Call OI',k(o.call_oi),'dn')+kv('Put OI',k(o.put_oi),'up')+kv('PCR',n(o.pcr))+
   kv('OI bias',e(o.bias),o.bias==='BULLISH'?'up':o.bias==='BEARISH'?'dn':'yl')+kv('India VIX',o.vix?n(o.vix.ltp)+' <small>'+pct(o.vix.pct)+'</small>':'–')+'</div>'+
   '<div>Call OI concentration: <b class="dn">'+o.top_call.map(t=>n(t.strike)+' ('+k(t.oi)+')').join(' · ')+'</b></div><div>Put OI concentration: <b class="up">'+o.top_put.map(t=>n(t.strike)+' ('+k(t.oi)+')').join(' · ')+'</b></div>'+
   (o.signals.length?o.signals.map(s=>'<div class="'+(s.side==='CE'?'up':s.side==='PE'?'dn':'pu')+'">◆ '+e(s.k)+' <small>(possible)</small> — '+e(s.ta)+'</div>').join(''):'<div class="fdh">OI pattern இப்போது இல்லை.</div>')+
   '<div class="scroll" style="max-height:420px"><table><thead><tr><th>CE OI</th><th>ΔOI</th><th>LTP</th><th>IV</th><th>Δ</th><th>Γ</th><th>Strike</th><th>LTP</th><th>IV</th><th>Δ</th><th>ΔOI</th><th>PE OI</th></tr></thead><tbody>'+rows.join('')+'</tbody></table></div>'+
   '<small>'+e(o.note)+' Updated '+time(o.t)+'.</small>'; }
/* ───────── 19 detections ───────── */
function detHTML(d){ const D=(d.pro||{}).detections||[], T=((d.insight||{}).detail||{}).traps||[];
  return (T.length?T.map(t=>'<div class="warn" style="margin-bottom:4px">⚠ '+e(t.k)+' — '+e(t.ta)+' <small>(possible · ESTIMATED)</small></div>').join(''):'')+
   tbl(['#','Module','Now','Side','Rule'],D.map(x=>tr([x.n,e(x.k)+(x.inferred?' <small class="pu">INFERRED</small>':''),x.on?'<span class="pass">ON</span>':'<span class="fdh">–</span>',
     '<span class="'+(x.side==='CE'?'up':x.side==='PE'?'dn':'')+'">'+e(x.side)+'</span>','<span style="white-space:normal">'+e(x.rule)+(x.on&&x.ta?'<br><span class="yl">'+e(x.ta)+'</span>':'')+'</span>'])))+
   '<small>Every module runs on the last completed 5-min bar. Thresholds: env FOOTDEX_RULES. ESTIMATED order flow.</small>'; }
/* ───────── 20 risk ───────── */
function riskHTML(d){ const R=(d.insight||{}).risk||{}, r=d.live, L=d.limits||{};
  return '<div class="grid">'+kv('Capital',money(R.capital))+kv('Max daily loss',money(R.max_daily_loss))+kv('Max risk / trade',money(L.risk))+kv('Trades left',n(R.entries_left)+' / '+n(L.daily_entries))+
   kv('Remaining risk',money(R.remaining))+kv("Today's closed P&L",money(R.closed_pnl),col(R.closed_pnl))+kv('Wins / Losses',n(R.wins)+' / '+n(R.losses))+kv('Drawdown',money(R.drawdown))+'</div>'+
   (r?'<div class="box"><b>Active position · '+e(r.contract)+'</b><div class="grid">'+kv('Status',e(r.status))+kv('Entry',money(r.entry))+kv('Current',money(r.ltp))+kv('Running P&L',money(r.mark),col(r.mark))+
     kv('Stoploss',money(r.sl),'dn')+kv('Trailing SL',r.trail_n?'step '+r.trail_n+' · from '+money(r.sl0):'not yet (+1R → BE)')+kv('Targets',(r.targets||[]).map(money).join(' / '))+'</div></div>':'<small>Active paper trade இல்லை.</small>')+
   '<small>ஒரே நேரத்தில் 1 trade · SL கட்டாயம் · 1 lot risk அல்லது capital limit தாண்டினால் entry block · lots = risk ÷ (premium − SL) × lot size.</small>'; }
/* ───────── 21 backtest ───────── */
async function loadBT(){ try{ const r=await fetch('/api/footdex/bt?symbol='+encodeURIComponent(ST.sym),{cache:'no-store'}); ST.bt=await r.json(); }catch(_){ } setH($('bt'),sec('bt','📊 Backtest & real win rate',btHTML(ST.d||{}))); bindBT(); }
function mrow(name,m){ if(!m||!m.n) return tr([e(name),'<span class="yl">INSUFFICIENT DATA</span> (0)','','','','','','','','','']);
  return tr([e(name),n(m.n)+(m.status!=='OK'?' <span class="yl">INSUFF.</span>':''),pct(m.win_pct),pct(m.t1),pct(m.t2),pct(m.t3),pct(m.sl),m.x4!=null?pct(m.x2)+' / '+pct(m.x3)+' / '+pct(m.x4):'n/a',
    n(m.pf),m.max_dd_r!=null?n(m.max_dd_r)+'R':money(m.max_dd),m.ev_r!=null?n(m.ev_r)+'R':money(m.ev)]); }
function btHTML(d){ const P=d.pro||{}, ps=P.paper_stats||{}, b=ST.bt||P.backtest||{};
  const H=['Set','Trades','Win %','T1','T2','T3','SL','2×/3×/4× prem','PF','Max DD','EV/trade'];
  let h='<b>Live paper (real paper fills, after costs)</b>'+tbl(H,[mrow('All',ps.all),...Object.entries(ps.strategies||{}).map(([x,m])=>mrow(x,m)),...Object.entries(ps.instruments||{}).map(([x,m])=>mrow('· '+x,m))]);
  h+='<div class="row" style="margin-top:8px"><b>Historical test · '+e(ST.sym)+'</b><button id="fd-btgo">▶ Run 30-day backtest</button></div>';
  if(b.status==='RUNNING') h+='<p class="yl">Running… Angel candles download ஆகிறது.</p>';
  else if(b.status==='ERROR') h+='<p class="dn">'+e(b.msg)+'</p>';
  else if(b.status==='DONE'){ h+='<small>'+e(b.rule_set)+' · '+b.days+' days · '+n(b.candles)+' candles · split '+e(b.split_day)+' · costs '+e(JSON.stringify(b.costs))+'</small>'+
    tbl(H,[mrow('In-sample (70%)',b.in_sample),mrow('Out-of-sample (30%)',b.out_sample),mrow('All',b.all),...Object.entries(b.strategies||{}).map(([x,m])=>mrow(x,m))])+
    '<small>2×/3×/4× premium: '+e((b.premium_multiples||{}).status)+' — '+e((b.premium_multiples||{}).why||'')+'. 4R target ≠ 4× premium. R = futures risk units.</small>'; }
  else h+='<small>இன்னும் run ஆகவில்லை.</small>';
  return h+'<small>30 trade-க்கு கீழ் = INSUFFICIENT DATA. Fake result இல்லை.</small>'; }
function bindBT(){ const g=$('btgo'); if(g) g.onclick=async()=>{ g.disabled=true; await post('/api/footdex/backtest',{symbol:ST.sym}); ST.bt={status:'RUNNING'}; setH($('bt'),sec('bt','📊 Backtest & real win rate',btHTML(ST.d||{}))); const t=setInterval(async()=>{await loadBT(); if(!ST.bt||ST.bt.status!=='RUNNING') clearInterval(t)},4000); }; }
/* ───────── 22 history ───────── */
function histHTML(d){ const H=(d.history||[]).filter(v=>ST.strat==='ALL'||v.strategy===ST.strat);
  if(!H.length) return '<p class="fdh">இன்று signal இல்லை.</p>';
  const done=H.filter(v=>v.entered&&v.net!=null&&v.status!=='ACTIVE'), W=done.filter(v=>v.net>0).length, L=done.filter(v=>v.net<0).length, net=done.reduce((a,v)=>a+(v.net||0),0);
  const why=v=>{ const r=String(v.reason||v.status||''); return /^SL/.test(r)?'🛑 SL hit':/^T(\d)/.test(r)?'🎯 '+r+' target':/TRAIL/.test(r)?'🔒 trailing SL (profit lock)':/EXPIRED|expire/i.test(r)?'⌛ trigger தொடவில்லை — entry இல்லை':/gap|Restart|Feed/i.test(r)?'📡 data gap — கடைசி விலையில் மூடப்பட்டது':/MANUAL|manual/i.test(r)?'✋ நீங்களே exit':r; };
  const learn=v=>{ const r=String(v.reason||''), bs=String(v.break_state||''); if(v.net>0) return 'நல்லது — rules சரியா வேலை செய்தது.';
    if(/FAKE|INVALID/.test(bs)) return 'Break fake ஆனது — அடுத்த முறை break quality ✓✓✓ (close + delta + volume) மூன்றும் பார்.';
    if(/^SL/.test(r)&&/WAITING/.test(bs)) return 'Break உறுதி ஆகும் முன் entry — 5-min close confirm-க்கு காத்திரு.';
    if(/^SL/.test(r)) return 'SL சரியா வேலை செய்தது — நஷ்டம் கட்டுப்பாட்டில் (₹'+n(Math.abs(v.net||0))+').'; return ''; };
  const dur=v=>v.entered&&v.exited?Math.max(1,Math.round((v.exited-v.entered)/60))+' நிமி':'';
  const head='<div class="grid" style="margin-bottom:8px">'+kv('Trades',n(done.length))+kv('Wins / Losses','<span class="up">'+W+'</span> / <span class="dn">'+L+'</span>')+kv('Win rate (இன்று)',done.length?Math.round(100*W/done.length)+'%':'–')+kv('Net (இன்று)',money(net),col(net))+'</div>';
  return head+H.map(v=>{ const res=!v.entered?(v.status==='CONFIRMED'?'⏳':'⌛'):v.status==='ACTIVE'?'🔵':v.net>0?'✅':v.net<0?'❌':'⏹', up=v.side==='CE', R=v.risk?((v.net||0)/v.risk):null;
    return '<div style="border:1px solid #22384f;border-left:5px solid '+(v.net>0?'#22c55e':v.net<0?'#ef4444':'#64748b')+';border-radius:10px;padding:6px 8px;margin:5px 0;font-size:13px">'+
     '<div class="row"><b>'+res+' <span class="'+(up?'up':'dn')+'">'+(up?'▲ BUY CE':'▼ BUY PE')+(v.strong?' ★':'')+'</span> '+e(v.contract||v.symbol||'')+'</b>'+
     '<b class="'+col(v.net)+'" style="font-size:15px">'+(v.net!=null&&v.entered?money(v.net):e(v.status||''))+(R!=null&&v.entered?' <small>('+(R>=0?'+':'')+R.toFixed(1)+'R)</small>':'')+'</b></div>'+
     '<div class="fdh">'+time(v.created).slice(0,5)+(v.entered?' → entry '+time(v.entered).slice(0,5):'')+(v.exited?' → exit '+time(v.exited).slice(0,5)+' · '+dur(v):'')+' · '+e(v.strategy||v.setup||'')+(v.gate?' · gate '+e(v.gate):'')+'</div>'+
     '<div>Entry '+money(v.entry)+' → Exit '+money(v.exit)+(v.sl0?' · SL '+money(v.sl0):'')+(v.peak?' · peak '+money(v.peak):'')+(v.lots?' · '+v.lots+' lot':'')+' · <b>'+e(why(v))+'</b>'+(v.estimated_exit?' <small class="yl">(estimate)</small>':'')+'</div>'+
     (v.break_state?'<div class="fdh">Break: '+e(v.break_state)+(v.break_level!=null?' @ '+n(v.break_level):'')+'</div>':'')+
     (learn(v)?'<div class="fdh" style="color:#e2ecf7">💡 '+e(learn(v))+'</div>':'')+'</div>'; }).join('')+'<small>R = net ÷ planned risk · paper only · estimate = data gap-ல் கடைசி விலை.</small>'; }
/* ───────── alerts ───────── */
const SEEN=new Set(ls.get('seen_'+new Date().toISOString().slice(0,10),[])); let AC=null;
function beep(kind){ if(!ST.alerts.sound) return; try{ AC=AC||new (window.AudioContext||window.webkitAudioContext)();
  const f={pre:[660],strong:[880,1175],entry:[880,1320],target:[1046,1318,1568],sl:[330,247],exit:[520],trail:[740,880],warn:[300,300],level:[990]}[kind]||[700];
  f.forEach((hz,i)=>{const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=hz;o.connect(g);g.connect(AC.destination);const t=AC.currentTime+i*.18;g.gain.setValueAtTime(.18,t);g.gain.exponentialRampToValueAtTime(.001,t+.16);o.start(t);o.stop(t+.17)}); }catch(_){} }
function fire(key,kind,text,t){ if(SEEN.has(key)) return; SEEN.add(key); ls.set('seen_'+new Date().toISOString().slice(0,10),[...SEEN].slice(-400));
  if(ST.boot||(t&&Date.now()/1000-t>120)) return;
  beep(kind); if(ST.alerts.vib&&navigator.vibrate) try{navigator.vibrate(kind==='pre'?[80]:[200,80,200])}catch(_){}
  if(ST.alerts.notif&&window.Notification&&Notification.permission==='granted') try{new Notification('FOOTDEX · PAPER',{body:text,tag:key})}catch(_){}
  if(panel.hidden&&kind!=='pre'){const b=document.querySelector('#tabs [data-p="footdex"]'); if(b&&!b.querySelector('.fdx-badge')){const s=document.createElement('span');s.className='fdx-badge';s.textContent='NEW';b.append(s)}} }
let FLASH_T=0;
function flashPage(k){ if(!ST.alerts.flash||Date.now()-FLASH_T<60000) return; FLASH_T=Date.now(); panel.classList.add(k==='up'?'fd-flup':'fd-fldn'); setTimeout(()=>panel.classList.remove('fd-flup','fd-fldn'),4200); }
const KLN={PDH:'Previous day HIGH',PDL:'Previous day LOW',PWH:'Previous week HIGH',PWL:'Previous week LOW',PMH:'Previous month HIGH',PML:'Previous month LOW',OR5H:'First 5-min HIGH',OR5L:'First 5-min LOW'};
function alerts(d){ const I=d.insight||d, P=d.pro||{}, now=Date.now()/1000;
  (((CH.data||{}).kbreaks)||[]).forEach(x=>{ const t=x.t-19800; if(now-t>900) return; const up=x.dir==='UP';
    fire('kb|'+ST.sym+'|'+x.k+'|'+x.t,'entry',(up?'⬆ ':'⬇ ')+ST.sym+' '+(KLN[x.k]||x.k)+' '+n(x.price)+' '+(up?'மேலே உடைந்தது (5-min close '+n(x.close)+') → CE பக்கம் பார்':'கீழே உடைந்தது (5-min close '+n(x.close)+') → PE பக்கம் பார்'),t+300); });
  (((I.picks||{}).breakouts)||[]).forEach(x=>fire('bo|'+x.symbol+'|'+x.t,'entry',x.ta,x.t+300));
  (((I.picks||{}).ce)||[]).filter(r=>r.tier==='BEST').forEach(r=>{ fire('best|'+r.symbol+'|CE|'+Math.floor(now/900),'target','🎰 JACKPOT CE · '+r.symbol+(r.opt?' · '+r.opt.contract:'')+' · '+r.lit+'/'+(r.lights||[]).length+' lights',now); flashPage('up'); });
  (((I.picks||{}).pe)||[]).filter(r=>r.tier==='BEST').forEach(r=>{ fire('best|'+r.symbol+'|PE|'+Math.floor(now/900),'sl','🚨 CRASH PE · '+r.symbol+(r.opt?' · '+r.opt.contract:'')+' · '+r.lit+'/'+(r.lights||[]).length+' lights',now); flashPage('dn'); });
  (((I.picks||{}).advance)||[]).forEach(a=>fire('adv|'+a.symbol+'|'+a.side+'|'+Math.floor(a.t/900),'pre',a.ta,a.t+60));
  (I.prealerts||d.prealerts||[]).forEach(p=>fire('pre|'+p.key,'pre','Setup forming · '+p.symbol+' '+p.side+' · '+p.k,p.t));
  (I.events||d.events||[]).forEach(v=>{ const nm=v.symbol+' '+(v.contract||'');
    if(v.status) fire('cf|'+v.id,'entry',(v.side==='CE'?'CE':'PE')+' entry available · '+(v.strong?'STRONG ':'')+(v.label||'')+' · '+nm,v.t);
    if(v.entered) fire('en|'+v.id,'entry','Paper ENTRY · '+nm,v.t);
    for(let i=1;i<=v.hits;i++) fire('t'+i+'|'+v.id,'target','Target '+i+' reached · '+nm,v.t);
    if(v.trail_n) fire('tr'+v.trail_n+'|'+v.id,'trail','Trailing SL updated · '+nm,v.t);
    if(v.break_state&&v.break_state!=='WAITING FOR BREAK') fire('lv|'+v.break_state+'|'+v.id,v.break_state==='FAKE BREAKOUT'||/INVALID/.test(v.break_state)?'warn':'level',
      (v.break_state==='BREAK CONFIRMED'?(v.side==='CE'?'Breakout confirmed':'Breakdown confirmed'):v.break_state==='RETEST CONFIRMED'?'Retest completed':v.break_state)+' · '+nm,v.break_t||v.t);
    if(v.status==='CLOSED') fire('x|'+v.id,String(v.reason).endsWith('SL')?'sl':'exit',(String(v.reason).endsWith('SL')?'Stoploss reached · ':'Exit confirmation · ')+nm+' · '+money(v.net),v.t);
    if(v.status==='EXPIRED') fire('c|'+v.id,'warn','Setup cancelled · '+nm+' · '+(v.reason||''),v.t); });
  if(P.strong){ ['CE','PE'].forEach(s=>{ if(P.strong[s]&&P.strong[s].ok) fire('st|'+ST.sym+'|'+s+'|'+Math.floor(now/300),'strong',(s==='CE'?'Strong buying':'Strong selling')+' detected · '+ST.sym+' (5m, ESTIMATED)',now) }); }
  const E=P.edge||{}; [...(E.events||[]),...(E.others||[])].forEach(x=>fire('ed|'+x.symbol+'|'+x.kind+'|'+x.t+'|'+(x.line||''),x.kind==='WEAK BREAK'?'warn':x.kind.startsWith('BIG')?'strong':'level',
    (x.kind==='CONFIRMED BREAK'?'⚡ ':x.kind==='WEAK BREAK'?'⚠ ':'🐋 ')+x.symbol+' '+x.kind+(x.line?' · '+x.line+' '+x.price:'')+' — '+String(x.ta||'').slice(0,90),x.t+(x.kind.startsWith('BIG')?60:300)));
  const C=P.card||{}; if(C.status==='EXIT NOW') (C.exit_why||[]).forEach(w=>fire('ex|'+w+'|'+Math.floor(now/300),'warn',(/Opposite/.test(w)?'Opposite signal':'Momentum weakening')+' · '+ST.sym+' — '+w,now));
  if(P.ws&&P.ws!=='CONNECTED'&&P.ws!=='STARTING'&&P.session==='OPEN') fire('ws|'+Math.floor(now/600),'warn','Data feed disconnected · '+P.ws,now); }
/* ───────── render ───────── */
function render(d){ ST.d=d; const fp=ST.fp;
  setH($('picks'),picksHTML(d)); bindPicks();
  setH($('conn'),connHTML(d)); setH($('card'),cardHTML(d)); setH($('break'),breakHTML(d));
  setH($('edge'),edgeHTML(d)); $('edge').querySelectorAll('.fd-go').forEach(b=>b.onclick=()=>pick(b.dataset.s));
  drawChart(d);
  setH($('fp'),sec('fp','🦶 Numeric footprint · Bid × Ask · '+tfl(ST.tf)+' · Angel candles-உடன் sync',fpHTML(fp),true));
  setH($('vp'),sec('vp','📊 Volume profile & levels',vpHTML(d),true)); setH($('dstat'),sec('ds','Δ Delta · CVD · Imbalance',dstatHTML(d,fp),true));
  setH($('strat'),sec('st','🎯 Strategies',stratHTML(d),true));
  if(!$('oi')._h) setH($('oi'),sec('oi','🧮 OI & Gamma analyzer',oiHTML(ST.oi)));
  setH($('det'),sec('dt','🪤 Absorption · traps · 25 order-flow modules',detHTML(d)));
  setH($('risk'),sec('rk','🛡 Risk management · paper position',riskHTML(d),true));
  setH($('bt'),sec('bt','📊 Backtest & real win rate',btHTML(d))); bindBT();
  setH($('hist'),sec('hs','📜 Signal history',histHTML(d),true));
  $('foot').textContent='PAPER MODE · no real orders · '+money((d.limits||{}).capital)+' capital · '+money((d.limits||{}).daily_loss)+' daily loss · '+((d.limits||{}).daily_entries)+' trades/day · order flow ESTIMATED (Angel snap quote) · score = rule agreement, not win %.';
  stickRight(); bind(d); }
const FOLLOW={fp:true,cd:true};
function stickRight(){ [['fp','fp'],['candles','cd']].forEach(([id,k])=>{ const sc=$(id)&&$(id).querySelector('.scroll'); if(!sc) return;
  if(!sc._fdx){ sc._fdx=1; sc.addEventListener('scroll',()=>{FOLLOW[k]=sc.scrollLeft+sc.clientWidth>=sc.scrollWidth-8},{passive:true}); }
  if(FOLLOW[k]&&ST.replay==null) sc.scrollLeft=sc.scrollWidth; }); }
function bind(d){ const pt=$('pt'),px=$('px'),tg=$('tg');
  if(pt) pt.onclick=async()=>{pt.disabled=true; const r=await post('/api/footdex/paper',{action:'enter'}); alert0(r); refresh()};
  if(px) px.onclick=async()=>{px.disabled=true; const r=await post('/api/footdex/paper',{action:'exit'}); alert0(r); refresh()};
  if(tg) tg.onclick=()=>{ const r=d.live; if(!r) return; const t='FOOTDEX · PAPER · '+r.quality+'\n'+((d.pro||{}).card||{}).status+' · '+r.symbol+' '+r.strike+' '+r.side+' · '+r.expiry+'\nBuy range ₹'+r.trigger+' – ₹'+r.ceiling+'\nSL ₹'+r.sl+' · T1 ₹'+(r.targets||[])[0]+'\nRisk ₹'+r.risk+' · Score '+r.score+'/100 (rule agreement)\nPaper only — not advice.';
    try{navigator.clipboard.writeText(t).then(()=>{tg.textContent='✅ Copied'})}catch(_){} };
  panel.querySelectorAll('.fd-sb').forEach(b=>b.onclick=()=>{ST.strat=b.dataset.k;render(ST.d)});
  const zm=$('zm'),zp=$('zp'),rp=$('rp'),lv=$('live');
  if(zm) zm.onclick=()=>{ST.zoom=Math.max(.5,+(ST.zoom-.25).toFixed(2));ls.set('zoom',ST.zoom);render(ST.d)};
  if(zp) zp.onclick=()=>{ST.zoom=Math.min(2,+(ST.zoom+.25).toFixed(2));ls.set('zoom',ST.zoom);render(ST.d)};
  if(rp) rp.oninput=()=>{const C=fpCols(ST.fp); ST.replay=+rp.value>=C.length-1?null:+rp.value; CH.sel=C[+rp.value]&&C[+rp.value].t; render(ST.d)};
  if(lv) lv.onclick=()=>{ST.replay=null;CH.sel=null;FOLLOW.fp=FOLLOW.cd=true;render(ST.d)};
  panel.querySelectorAll('.fd-fpv').forEach(b=>b.onclick=()=>{ST.fpv=b.dataset.v;ls.set('fpv',ST.fpv);render(ST.d)});
  panel.querySelectorAll('.fd-fpc').forEach(c=>c.onclick=()=>{ const t=+c.dataset.t; syncChartTo(t); const cd=$('cdbox'); if(cd&&!cd.open) cd.open=true; render(ST.d); }); }
function alert0(r){ const m=document.createElement('div'); m.className=r&&r.ok?'warn':'delay'; m.textContent=(r&&r.msg)||'–'; $('card').prepend(m); setTimeout(()=>m.remove(),4000); }
let busy=false,again=false;
async function refresh(){ if(document.hidden) return; if(busy){again=true;return} busy=true;
  const mini=panel.hidden, ac=new AbortController(), tm=setTimeout(()=>ac.abort(),6000);
  try{ if(mini){ const d=await (await fetch('/api/footdex/live',{cache:'no-store',signal:ac.signal})).json(); topStrip(d.live); alerts(d); }
    else{ const q='symbol='+encodeURIComponent(ST.sym);
      const [a,b]=await Promise.all([fetch('/api/footdex?'+q,{cache:'no-store',signal:ac.signal}),fetch('/api/footdex/fp?'+q+'&tf='+ST.tf+'&n=40',{cache:'no-store',signal:ac.signal})]);
      const d=await a.json(); if(!a.ok) throw Error(d.error||'Feed unavailable'); ST.fp=await b.json();
      topStrip(d.live); alerts(d); render(d); loadOI(false); }
    ST.boot=false;
  }catch(err){ if(!mini) setH($('conn'),'<div class="delay">OFFLINE • '+e(err.message)+'</div>'); }
  finally{ busy=false; clearTimeout(tm); if(again){again=false;setTimeout(refresh,20)} } }
function topStrip(r){ strip.replaceChildren(); if(!r||r.stale) return; const b=document.createElement('button'); b.style.borderLeft='5px solid '+(r.side==='CE'?'#22c55e':'#ef4444');
  b.textContent='🦶 FOOTDEX · PAPER · '+(r.strong?'STRONG ':'')+(r.side==='CE'?'BUY CE':'SELL → PE')+' · '+r.contract+' · '+r.status+' · range ₹'+r.trigger+'–₹'+r.ceiling+' · SL ₹'+r.sl+' · T1 ₹'+(r.targets||[])[0];
  b.onclick=()=>{document.querySelector('#tabs [data-p="footdex"]').click();panel.scrollIntoView({block:'start'})}; strip.append(b); }
async function loadUni(){ try{ const r=await (await fetch('/api/footdex/symbols',{cache:'no-store'})).json(); ST.uni=r.symbols||[];
  $('ql').replaceChildren(...ST.uni.map(([s,g])=>{const o=document.createElement('option');o.value=s;o.label=g;return o})); renderQuick(); }catch(_){} }
$('q').addEventListener('change',()=>{pick($('q').value);$('q').value=''});
$('q').addEventListener('keydown',ev=>{if(ev.key==='Enter'){pick($('q').value);$('q').value=''}});
function alertBtns(){ ['sound','vib','notif','flash'].forEach(k=>{const b=$('a-'+k); b.className=ST.alerts[k]?'on':''; b.onclick=()=>{ ST.alerts[k]=!ST.alerts[k];
  if(k==='notif'&&ST.alerts.notif&&window.Notification&&Notification.permission!=='granted') try{Notification.requestPermission()}catch(_){}
  if(k==='sound'&&ST.alerts.sound) beep('pre'); ls.set('alerts',ST.alerts); alertBtns(); }}); }
const tabBtn=document.querySelector('#tabs [data-p="footdex"]');
if(tabBtn) tabBtn.addEventListener('click',()=>{const b=tabBtn.querySelector('.fdx-badge'); if(b) b.remove(); setTimeout(refresh,0); loadUni();});
document.addEventListener('visibilitychange',()=>{if(!document.hidden) refresh()});
alertBtns(); renderQuick(); loadUni(); setInterval(refresh,2000); refresh(); setInterval(loadUni,60000);
})();
