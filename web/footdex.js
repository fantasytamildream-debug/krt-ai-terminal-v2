/* FOOTDEX v245 UI — Simple (default) / Advanced. Paper only. Order flow = ESTIMATED from Angel snap quotes.
   Scores = rule agreement, never win %. Telegram: copy text only (no auto send). */
(()=>{
'use strict';
const panel=document.getElementById('p-footdex'), strip=document.getElementById('fd-rising');
if(!panel||!strip)return;
const $=id=>document.getElementById('fd-'+id);
const e=v=>String(v??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]));
const n=x=>x==null||x===''||!isFinite(x)?'–':Number(x).toLocaleString('en-IN',{maximumFractionDigits:2});
const money=x=>x==null?'–':(x<0?'−₹':'₹')+n(Math.abs(x));
const time=t=>t?new Date(t*1000).toLocaleTimeString('en-GB',{hour12:false,timeZone:'Asia/Kolkata'}):'–';
const dur=s=>s==null?'–':s<60?Math.round(s)+' s':s<3600?Math.floor(s/60)+' நிமி '+Math.round(s%60)+' s':Math.floor(s/3600)+' மணி '+Math.floor(s%3600/60)+' நிமி';
const col=x=>x>0?'up':x<0?'dn':'';
const wrap=s=>'<div class="scroll">'+s+'</div>';
const table=(h,rows)=>wrap('<table><thead><tr>'+h.map(x=>'<th>'+e(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table>');
const tr=xs=>'<tr>'+xs.map(x=>'<td>'+e(x)+'</td>').join('')+'</tr>';
const ls={get(k,d){try{const v=localStorage.getItem('fdx_'+k);return v==null?d:JSON.parse(v)}catch(_){return d}},set(k,v){try{localStorage.setItem('fdx_'+k,JSON.stringify(v))}catch(_){}}};
const ST={mode:ls.get('mode','simple'),sym:'',span:'60',perf:'today',alerts:ls.get('alerts',{sound:true,vib:true,notif:false,flash:true}),last:null,boot:true};
const SC={'NO TRADE':'grey','WATCHING':'yellow','CE SETUP':'green','PE SETUP':'red','CONFIRMED':'purple','ACTIVE':'green','MISSED':'grey',
  'TARGET HIT':'green','SL HIT':'red','EXIT':'grey','STALE DATA':'grey','CLOSED':'grey'};
const DC={'Strong Bullish':'green','Bullish':'green','Sideways':'yellow','Bearish':'red','Strong Bearish':'red','Possible Reversal':'purple','Possible Fake Breakout':'purple'};
panel.innerHTML='<style>'+
'#p-footdex{color:#e2ecf7;background:#081222;border-radius:16px;padding:14px;font:15px/1.55 system-ui,"Noto Sans Tamil",sans-serif;max-width:100%;box-sizing:border-box}'+
'#p-footdex *{box-sizing:border-box}#p-footdex h2{font-size:22px;margin:0}#p-footdex h3{font-size:17px;margin:0 0 6px;color:#f4f8fd}'+
'#p-footdex small,#p-footdex .hint{color:#93a9c0;font-size:12.5px}#p-footdex .up{color:#4ade80}#p-footdex .dn{color:#f87171}'+
'#p-footdex .box{background:#0e1c30;border:1px solid #233a55;border-radius:14px;margin-top:10px;padding:12px;overflow:hidden}'+
'#p-footdex .row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between}'+
'#p-footdex .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}'+
'#p-footdex .kv small{display:block}#p-footdex .kv b{font-size:17px;font-variant-numeric:tabular-nums}'+
'#p-footdex button,#p-footdex select,#p-footdex input,#p-footdex a.btn{background:#13294a;color:#e2f0fc;border:1px solid #33557a;border-radius:9px;padding:7px 10px;font-size:13.5px;cursor:pointer;text-decoration:none}'+
'#p-footdex button.on{background:#2563eb;border-color:#60a5fa}'+
'#p-footdex .dec{border-radius:16px;padding:16px;margin-top:10px;border:3px solid}'+
'#p-footdex .dec .st{font-size:30px;font-weight:800;letter-spacing:.5px}#p-footdex .dec .ta{font-size:18px;margin-top:4px}'+
'#p-footdex .c-grey{border-color:#475569;background:#111c2c}#p-footdex .c-yellow{border-color:#eab308;background:#2a2308}'+
'#p-footdex .c-green{border-color:#22c55e;background:#0b2a17}#p-footdex .c-red{border-color:#ef4444;background:#2d0e12}'+
'#p-footdex .c-purple{border-color:#a855f7;background:#24113a}#p-footdex .c-blue{border-color:#3b82f6;background:#0d1d3a}'+
'#p-footdex .t-green{color:#4ade80}#p-footdex .t-red{color:#f87171}#p-footdex .t-yellow{color:#facc15}#p-footdex .t-purple{color:#c084fc}#p-footdex .t-grey{color:#94a3b8}#p-footdex .t-blue{color:#60a5fa}'+
'#p-footdex .flash{animation:fdxf 1s ease-in-out infinite}@keyframes fdxf{50%{box-shadow:0 0 0 6px rgba(168,85,247,.55)}}'+
'#p-footdex .meter{display:flex;height:30px;border-radius:9px;overflow:hidden;border:1px solid #334155;margin:6px 0}'+
'#p-footdex .meter div{display:flex;align-items:center;justify-content:center;font-weight:800;color:#04120a;font-size:14px;min-width:0}'+
'#p-footdex .pass{color:#4ade80;font-weight:700}#p-footdex .fail{color:#f87171;font-weight:700}'+
'#p-footdex .pill{display:inline-block;border-radius:999px;padding:2px 9px;font-size:12px;font-weight:700;border:1px solid}'+
'#p-footdex .call{border:3px solid;border-radius:16px;padding:14px;margin-top:10px}#p-footdex .call .big{font-size:24px;font-weight:800}'+
'#p-footdex details.box>summary{cursor:pointer;font-weight:700;font-size:16px}'+
'#p-footdex .scroll{overflow:auto;max-height:420px}#p-footdex table{border-collapse:collapse;width:100%;font:12.5px/1.45 ui-monospace,monospace}'+
'#p-footdex td,#p-footdex th{padding:6px 8px;text-align:right;white-space:nowrap;border-bottom:1px solid #22384f}#p-footdex th{position:sticky;top:0;background:#12263c;color:#9db4ca}'+
'#p-footdex td:first-child,#p-footdex th:first-child{text-align:left}'+
'#p-footdex svg{display:block;width:100%;min-width:640px;height:auto}#p-footdex .buy{background:#14432f}#p-footdex .sell{background:#4d1f2b}'+
'#p-footdex .li{padding:6px 0;border-bottom:1px dashed #22384f}#p-footdex .li:last-child{border:0}'+
'#fd-rising button{width:100%;text-align:left;margin:6px 0;line-height:1.6;background:#13294a;color:#e2f0fc;border:1px solid #33557a;border-radius:9px;padding:8px;font-size:13px;cursor:pointer}'+
'.fdx-badge{background:#a855f7;color:#fff;border-radius:999px;padding:0 7px;margin-left:6px;font-size:11px;font-weight:800}'+
'@media (max-width:600px){#p-footdex .dec .st{font-size:24px}#p-footdex .call .big{font-size:20px}}'+
'</style>'+
'<div class="row"><h2>🦶 FOOTDEX <span style="color:#5eead4">Order Flow</span></h2><small>PAPER ONLY · ESTIMATED order flow (Angel snap quote) · score = rule agreement, win % இல்லை</small></div>'+
'<div class="row" style="margin-top:8px"><span><button id="fd-m-simple">Simple</button> <button id="fd-m-adv">Advanced</button></span>'+
'<span><label class="hint">Focus <select id="fd-sym"><option value="">Auto</option></select></label> <button id="fd-refresh">↻</button></span></div>'+
'<div class="row" style="margin-top:6px"><span class="hint">Alerts: <button id="fd-a-sound">🔊 Sound</button> <button id="fd-a-vib">📳 Vibrate</button> <button id="fd-a-notif">🔔 Browser</button> <button id="fd-a-flash">✨ Flash</button></span></div>'+
'<div id="fd-scan" class="box"></div><div id="fd-dec"></div><div id="fd-call"></div><div id="fd-top"></div>'+
'<div id="fd-simple"></div><div id="fd-adv" hidden></div><p class="hint" id="fd-config"></p>';
function chart(series,lines,bins,option){
  if(!series.length)return '<p>Waiting for '+(option?'premium quotes':'a complete 5-minute candle')+'.</p>';
  const W=930,R=option?775:615,H=225,X=60,Y=18;
  const values=series.flatMap(a=>[a.h,a.l]).concat(lines.map(a=>a[1])).filter(x=>x>0);
  let lo=Math.min(...values),hi=Math.max(...values),pad=Math.max((hi-lo)*.1,.05);
  lo-=pad;hi+=pad;
  const y=v=>Y+H*(hi-v)/(hi-lo),t0=series[0].t,t1=series.at(-1).t;
  const x=t=>X+10+(R-X-20)*(t-t0)/Math.max(1,t1-t0);
  const txt=(a,b,s,c='#9fb6cb',anchor='start')=>'<text x="'+a+'" y="'+b+'" font-family="monospace" font-size="11" text-anchor="'+anchor+'" fill="'+c+'">'+e(s)+'</text>';
  const line=(a,b,u,v,c,dash='')=>'<line x1="'+a+'" x2="'+u+'" y1="'+b+'" y2="'+v+'" stroke="'+c+'" stroke-dasharray="'+dash+'"/>';
  let svg='<svg role="img" aria-label="'+(option?'Option quotes and paper levels':'Futures, profile and CVD')+'" viewBox="0 0 '+W+' '+(option?280:365)+'">';
  for(let i=0;i<=4;i++){const p=lo+(hi-lo)*i/4;svg+=line(X,y(p),R,y(p),'#253a50')+txt(X-5,y(p)+4,n(p),'#9fb6cb','end')}
  if(!option){
    const max=Math.max(1,...bins.map(r=>r[1]));
    bins.forEach(([p,v],i)=>{if(p>=lo&&p<=hi){const width=(bins[i+1]?.[0]??(p+.05))-p;
      const h=Math.max(1,Math.min(12,y(p)-y(p+width)));
      svg+='<rect x="630" y="'+(y(p)-h)+'" height="'+h+'" width="'+(155*v/max)+'" fill="#357997"><title>'+e(n(p)+' · '+n(v))+'</title></rect>'}});
    const cv=series.map(b=>b.cvd),mn=Math.min(...cv),mx=Math.max(...cv);
    const cy=p=>340-44*(p-mn)/Math.max(1,mx-mn);
    svg+=txt(10,309,'CVD')+'<polyline fill="none" stroke="#ad97ff" stroke-width="1.8" points="'+series.map(b=>x(b.t)+','+cy(b.cvd)).join(' ')+'"/>'+txt(630,311,n(cv.at(-1)),'#ad97ff');
    series.forEach(b=>{const c=b.gap?'#8593a2':b.c>=b.o?'#50d5a8':'#fb7c84',a=x(b.t);
      svg+=line(a,y(b.h),a,y(b.l),c)+'<rect x="'+(a-4)+'" y="'+y(Math.max(b.o,b.c))+'" width="8" height="'+Math.max(1,Math.abs(y(b.c)-y(b.o)))+'" fill="'+c+'"><title>'+e(time(b.t)+' • Δ '+n(b.delta))+'</title></rect>'});
  }else{
    ['bid','ask','c'].forEach((k,i)=>{svg+='<polyline fill="none" stroke="'+['#54d9bb','#f9b469','#a6bbd4'][i]+'" stroke-width="1.5" points="'+series.map(b=>x(b.t)+','+y(b[k])).join(' ')+'"/>'});
  }
  let last=-10;
  lines.filter(r=>r[1]>0).sort((a,b)=>b[1]-a[1]).forEach(([l,p,c])=>{
    const z=y(p),label=Math.max(last+14,z+3);last=label;
    svg+=line(X,z,789,z,c,'4 3')+line(789,z,798,label-4,c)+txt(801,label,l+' '+n(p),c);
  });
  series.forEach((b,i)=>{if(!(i%Math.ceil(series.length/5)))svg+=txt(x(b.t),264,time(b.t).slice(0,option?8:5),'#a8bed2','middle')});
  return wrap(svg+'</svg>');
}
/* ───────── simple-mode blocks ───────── */
function scanHTML(I){ const s=I.scanner||{};
  return '<div class="row"><b>📡 Live Scanner</b><small>'+e(s.feed||'')+'</small></div>'+
  '<div class="grid" style="margin-top:6px">'+
  kv('Monitored',n(s.monitored))+kv('Active scanning',n(s.scanning)+' / '+n(s.tapes))+kv('Last update',time(s.last))+
  kv('Next 5-min candle','<span id="fd-cd" data-t="'+(Date.now()/1000+(s.next_candle||0))+'">'+n(s.next_candle)+' s</span>')+
  kv('Data latency',s.latency==null?'–':n(s.latency_avg)+' s (max '+n(s.latency)+')')+kv('Data quality',e(s.quality||'–'))+'</div>'+
  (s.missing&&s.missing.length?'<small>Missing: '+e(s.missing.join(', '))+'</small>':''); }
function kv(k,v,c=''){ return '<div class="kv"><small>'+e(k)+'</small><b class="'+c+'">'+v+'</b></div>'; }
function decHTML(I){ const d=I.decision||{status:'NO TRADE',ta:''}; let c=SC[d.status]||'grey';
  if(d.status==='ACTIVE'&&d.side==='PE') c='red';
  const fl=ST.alerts.flash&&(d.status==='CONFIRMED'||d.status==='ACTIVE')?' flash':'';
  return '<div class="dec c-'+c+fl+'"><div class="st t-'+c+'">'+e(d.status)+(d.symbol?' · '+e(d.symbol)+(d.side?' '+e(d.side):''):'')+'</div>'+
    '<div class="ta">'+e(d.ta||'')+'</div>'+(d.status==='CE SETUP'||d.status==='PE SETUP'||d.status==='WATCHING'?'<small>இது entry இல்லை — CONFIRMED வரும் வரை காத்திருக்கவும்.</small>':'')+'</div>'; }
function dirHTML(D){ if(!D||!D.direction) return ''; const x=D.direction, c=DC[x.label]||'blue';
  return '<div class="box c-'+c+'"><div class="row"><h3>🧭 Market Direction · '+e(D.symbol)+'</h3><small>₹'+n(D.ltp)+(D.fresh?'':' · STALE')+'</small></div>'+
    '<div class="t-'+c+'" style="font-size:24px;font-weight:800">'+e(x.label)+'</div><div>'+e(x.ta)+'</div>'+
    '<small>Score '+(x.score>0?'+':'')+n(x.score)+' (5/15/30 min · CVD · POC · pressure)</small></div>'; }
function meterHTML(D){ const p=D&&D.press; if(!p) return '';
  if(p.buy_pct==null) return '<div class="box"><h3>⚖️ Buyers vs Sellers</h3><p>Classified volume இன்னும் இல்லை.</p></div>';
  const ctl={BUYERS:'t-green',SELLERS:'t-red',BALANCED:'t-yellow'}[p.control]||'';
  return '<div class="box"><h3>⚖️ Buyers vs Sellers (கடைசி 5 நிமிஷம்)</h3>'+
  '<div class="meter"><div style="width:'+p.buy_pct+'%;background:#22c55e">'+(p.buy_pct>=12?p.buy_pct+'%':'')+'</div><div style="width:'+p.sell_pct+'%;background:#ef4444">'+(p.sell_pct>=12?p.sell_pct+'%':'')+'</div></div>'+
  '<div class="grid">'+kv('Estimated Buying Pressure',p.buy_pct+'%','up')+kv('Estimated Selling Pressure',p.sell_pct+'%','dn')+
  kv('Market Control','<span class="'+ctl+'">'+e(p.control)+'</span>')+kv('Pressure',e(p.strength))+kv('Momentum',e(p.momentum))+'</div>'+
  '<small>Classified '+n(p.classified)+' · Unclassified '+n(p.unclassified)+' · Coverage '+n(p.coverage)+'% — ESTIMATED volume share. இது வாங்குபவர் எண்ணிக்கை அல்ல, win % அல்ல.</small></div>'; }
function callHTML(d){ const r=d.live; if(!r) return '';
  const up=r.side==='CE', c=up?'green':'red', W=(d.insight||{}).call||{}, why=W.why||{rows:[]};
  const left=r.until?Math.max(0,Math.round(r.until-Date.now()/1000)):null;
  const tg=(r.targets||[]).map((x,i)=>kv('Target '+(i+1)+(r.target_no===i+1?' · EXIT':i+1>r.target_no?' (projection)':''),money(x),'up')).join('');
  return '<div class="call c-'+c+(ST.alerts.flash?' flash':'')+'"><div class="row"><span class="pill t-'+c+'" style="border-color:currentColor">'+e(r.status)+' · '+e(r.quality)+'</span><small>Signal '+time(r.created)+(r.status==='CONFIRMED'&&left!=null?' · expires in '+left+' s':'')+'</small></div>'+
  '<div class="big t-'+c+'">'+e(r.symbol)+' '+n(r.strike)+' '+e(r.side)+'</div><div>'+e(r.contract)+' · Expiry '+e(r.expiry)+' · '+e(r.label)+'</div>'+
  '<div class="grid" style="margin-top:8px">'+kv('Current Premium',money(r.ltp))+kv('Entry Above (ask)',money(r.trigger))+kv('Maximum Entry Price',money(r.ceiling))+
   (r.entry?kv('Paper Entry',money(r.entry)):'')+tg+kv('Stoploss (bid)',money(r.sl),'dn')+kv('Risk Reward (T1)',n(r.rr))+
   kv('Est. Capital Required',money((r.ceiling||0)*(r.lot||0)+(r.fees||0)))+kv('Estimated Risk',money(r.risk))+kv('Setup Score',n(r.score)+'/100')+
   kv('Paper Trade Status',e(r.status==='ACTIVE'?'Entry Triggered':'Waiting for Entry'))+(r.mark!=null?kv('Running P&L',money(r.mark),col(r.mark)):'')+'</div>'+
  '<small>Futures '+e(r.future)+' — invalidation '+n(r.invalidation)+' · 1 lot × '+n(r.lot)+' · option levels = premium, futures levels தனி.</small>'+
  '<div class="box" style="margin-top:8px"><h3>✅ Why this call?</h3>'+why.rows.map(x=>'<div class="row li"><span>'+e(x.k)+'</span><span class="'+(x.ok?'pass">PASS':'fail">FAIL')+'</span></div>').join('')+
  '<p>'+e(why.ta||'')+'</p></div>'+
  '<button id="fd-tg">📋 Copy Telegram text</button> <small>Telegram auto-send இல்லை — copy பண்ணி நீங்களே அனுப்பவும்.</small></div>'; }
function topHTML(I){ const T=I.top3||[], P=I.prealerts||[];
  let h='<div class="box"><h3>🔭 Top '+(T.length||'')+' Upcoming Setups</h3>'+(T.length?T.map(x=>{const c=x.side==='CE'?'t-green':'t-red';
    return '<div class="li"><div class="row"><b class="'+c+'">'+e(x.symbol)+' · '+e(x.side)+'</b><span class="pill t-purple" style="border-color:currentColor">'+n(x.score)+'/100</span></div>'+
    '<small>₹'+n(x.ltp)+' · '+e(x.tf)+' · data '+n(x.age)+' s old'+(x.option?' · '+e(x.option):'')+'</small><div class="hint">Pending: '+e((x.pending||[]).join(', ')||'final 5-min close')+'</div></div>'}).join(''):
    '<p class="hint">தரமான setup இப்போது உருவாகவில்லை (readiness 50/100-க்கு மேல் இல்லை).</p>')+'<small>Readiness = 10 rules × 10 points. இது call அல்ல.</small></div>';
  h+='<div class="box c-yellow"><h3 class="t-yellow">⏳ PRE-ALERT · setup developing · waiting for confirmation</h3>'+(P.length?P.slice(0,6).map(p=>
    '<div class="li"><b class="'+(p.side==='CE'?'up':p.side==='PE'?'dn':'')+'">'+e(p.symbol)+' '+e(p.side)+' · '+e(p.k)+'</b><div>'+e(p.ta)+'</div></div>').join(''):'<p class="hint">Pre-alert இல்லை.</p>')+
    '<small>Pre-alert = entry அல்ல.</small></div>';
  return h; }
function whyNoHTML(D,d){ if(d.live) return ''; const W=(D&&D.why_no)||{reasons:[],need:[]};
  return '<div class="box"><h3>❓ Why no call?'+(D&&D.symbol?' · '+e(D.symbol):'')+'</h3>'+W.reasons.map(x=>'<div class="li">• '+e(x)+'</div>').join('')+
    (W.need&&W.need.length?'<small>இன்னும் தேவை: '+e(W.need.join(' · '))+'</small>':'')+'</div>'; }
function trackHTML(I){ const t=I.tracking; if(!t) return '';
  return '<div class="box"><h3>📝 Paper Trade Tracking</h3><div class="grid">'+kv('Stage',e(t.stage))+kv('Entry',money(t.entry))+kv('Current Premium',money(t.ltp))+
   kv(t.status==='ACTIVE'?'Running P&L':'Net P&L',money(t.mark),col(t.mark))+kv('Elapsed',dur(t.elapsed))+(t.exit?kv('Exit',money(t.exit)):'')+'</div>'+
   '<div class="hint">'+t.targets.map(x=>'T'+x.n+' '+money(x.price)+(x.hit?' ✅':'')+(x.tracked?'':' (track இல்லை — exit T'+t.target_no+')')).join(' · ')+'</div>'+
   '<small>Reason: '+e(t.reason||'–')+'</small></div>'; }
function riskHTML(I){ const r=I.risk; if(!r) return '';
  return '<div class="box"><h3>💼 Today · Profit & Risk</h3><div class="grid">'+kv('Available Capital',money(r.capital))+kv('Capital Required',money(r.capital_required))+
   kv('Planned Risk',money(r.planned_risk))+kv('Max Daily Loss',money(r.max_daily_loss))+kv('Remaining Risk Limit',money(r.remaining))+
   kv('Active Paper Trade',r.active?'YES':'NO')+kv('Running P&L',money(r.running),col(r.running))+kv("Today's Closed P&L",money(r.closed_pnl),col(r.closed_pnl))+
   kv('Total Trades',n(r.trades))+kv('Wins / Losses',n(r.wins)+' / '+n(r.losses))+kv('Win Rate',r.win_rate==null?'–':n(r.win_rate)+'%')+kv('Drawdown',money(r.drawdown))+'</div>'+
   '<small>Entries left today '+n(r.entries_left)+(r.paused?' · '+e(r.paused):'')+' · ஒரே நேரத்தில் 1 paper setup மட்டும்.</small></div>'; }
/* ───────── advanced ───────── */
function deltaSVG(B){ if(!B||!B.length) return '<p class="hint">5-min bars இன்னும் இல்லை.</p>';
  const W=930,H=150,m=Math.max(1,...B.map(b=>Math.abs(b.delta))), bw=(W-80)/B.length; let cv=0;
  let s='<svg viewBox="0 0 '+W+' '+(H+40)+'"><line x1="60" x2="'+W+'" y1="'+(H/2)+'" y2="'+(H/2)+'" stroke="#334155"/>';
  const pts=[]; B.forEach((b,i)=>{const h=(H/2-6)*Math.abs(b.delta)/m, x=60+i*bw; cv+=b.delta;
    s+='<rect x="'+(x+2)+'" y="'+(b.delta>=0?H/2-h:H/2)+'" width="'+Math.max(2,bw-4)+'" height="'+Math.max(1,h)+'" fill="'+(b.delta>=0?'#22c55e':'#ef4444')+'"><title>'+e(time(b.t)+' Δ '+n(b.delta))+'</title></rect>';
    pts.push([x+bw/2,cv]); if(!(i%Math.ceil(B.length/6))) s+='<text x="'+(x+bw/2)+'" y="'+(H+16)+'" fill="#93a9c0" font-size="11" text-anchor="middle" font-family="monospace">'+e(time(b.t).slice(0,5))+'</text>'; });
  const mn=Math.min(...pts.map(p=>p[1])),mx=Math.max(...pts.map(p=>p[1]));
  s+='<polyline fill="none" stroke="#c084fc" stroke-width="2" points="'+pts.map(p=>p[0]+','+(H-8-(H-16)*(p[1]-mn)/Math.max(1,mx-mn))).join(' ')+'"/>';
  return wrap(s+'<text x="6" y="14" fill="#c084fc" font-size="11" font-family="monospace">CVD</text><text x="6" y="'+(H/2+4)+'" fill="#93a9c0" font-size="11" font-family="monospace">Δ 5m</text></svg>'); }
function advHTML(d){ const I=d.insight||{}, D=I.detail||{}, P=D.profile||{}, vp=P.vp||{}, s=d.symbols.find(a=>a.symbol===d.selected);
  const sec=(t,b,open)=>'<details class="box" data-k="'+e(t)+'"'+(OPEN.has(t)||(open&&!SHUT.has(t))?' open':'')+'><summary>'+t+'</summary><div style="margin-top:8px">'+b+'</div></details>';
  const lv=(P.levels||[]).map(x=>'<div class="row li"><span><b>'+e(x.name)+'</b> '+n(x.price)+' <small>'+e(x.ta)+'</small></span><span class="'+col(x.dist)+'">'+(x.dist>0?'+':'')+n(x.dist)+' ('+(x.dist_pct>0?'+':'')+n(x.dist_pct)+'%)</span></div>').join('');
  const ev=(P.events||[]).map(x=>'<div class="li"><b>'+e(x.k)+'</b> — '+e(x.ta)+'</div>').join('');
  const prof='<div>விலை: <b>'+e(P.location||'–')+'</b></div>'+lv+
    '<div class="li">HVN '+e((P.hvn||[]).map(n).join(' / ')||'–')+' <small>'+e('அதிக வர்த்தகம் நடைபெற்ற பகுதி.')+'</small></div>'+
    '<div class="li">LVN '+e((P.lvn||[]).map(n).join(' / ')||'–')+' <small>'+e('குறைந்த வர்த்தகம் நடைபெற்ற பகுதி.')+'</small></div>'+
    (P.migration?'<div class="li"><b>Value Area Migration · '+e(P.migration[0])+'</b> — '+e(P.migration[1])+'</div>':'')+
    (P.acceptance?'<div class="li"><b>Volume Acceptance · '+e(P.acceptance[0])+'</b> — '+e(P.acceptance[1])+'</div>':'')+ev+
    (P.prev_poc?'<div class="li"><b>Previous session POC</b> '+n(P.prev_poc)+' ('+e(P.prev_day)+')'+(P.naked_poc?' · <span class="t-purple">Naked POC — இன்னும் தொடவில்லை</span>':'')+'</div>':'<small>Previous session levels: நம்பகமான முந்தைய session data இல்லை.</small>');
  const pats=(D.patterns||[]).map(p=>'<div class="li"><b class="'+(p.side==='CE'?'up':p.side==='PE'?'dn':'')+'">'+e(p.k)+'</b> <span class="pill t-grey" style="border-color:currentColor">ESTIMATED</span><div>'+e(p.ta)+'</div></div>').join('')||'<p class="hint">கடைசி 5-min bar-ல் pattern இல்லை.</p>';
  const traps=(D.traps||[]).map(p=>'<div class="li c-purple" style="padding:6px;border-radius:8px"><b class="t-purple">⚠ '+e(p.k)+'</b> <small>(possible · ESTIMATED)</small><div>'+e(p.ta)+'</div></div>').join('')||'<p class="hint">Trap அறிகுறி இல்லை.</p>';
  const mt=(D.mtf||[]).map(m=>'<tr><td>'+e(m.tf)+'</td><td>'+e(m.role)+'</td><td class="'+(m.dir==='Bullish'?'up':m.dir==='Bearish'?'dn':'')+'">'+e(m.dir)+(m.complete?'':' (incomplete)')+'</td><td>'+e(m.developing)+' (developing)</td></tr>').join('');
  const rd=D.readiness||{rows:[]};
  const score='<p>Readiness <b>'+n(rd.score)+'/100</b> · side '+e(rd.side||'–')+' <small>(rule agreement — win % இல்லை)</small></p>'+rd.rows.map(r=>'<div class="row li"><span>'+e(r.name)+' <small>'+e(r.ta)+'</small></span><b class="'+(r.ok?'pass':r.pts?'t-yellow':'fail')+'">'+r.pts+'/'+r.max+'</b></div>').join('');
  const zones='<div class="li">HVN (support/resistance): '+e((P.hvn||[]).map(n).join(' / ')||'–')+'</div><div class="li">LVN (வேகமாக கடக்கும் பகுதி): '+e((P.lvn||[]).map(n).join(' / ')||'–')+'</div>'+
    '<div class="li">VAH '+n(vp.vah)+' · POC '+n(vp.poc)+' · VAL '+n(vp.val)+'</div>'+((D.patterns||[]).filter(p=>p.k==='Possible Liquidity Sweep').map(p=>'<div class="li">'+e(p.ta)+'</div>').join(''));
  const S=I.strategies||[];
  const stats='<div>'+['today','7','30','all'].map(k=>'<button class="fd-per'+(ST.perf===k?' on':'')+'" data-k="'+k+'">'+({today:'Today','7':'7 Days','30':'30 Days',all:'All Time'})[k]+'</button>').join(' ')+'</div>'+
    (S.length?table(['Setup','Signals','Entries','W','L','Win %','Avg R:R','Net','PF','Max DD','Loss streak','Best','Best hour','Flag'],S.map(x=>tr([x.setup,x.signals,x.entries,x.wins,x.losses,x.win_rate==null?'–':x.win_rate+'%',n(x.avg_rr),money(x.net),n(x.pf),money(x.max_dd),x.max_consec_losses,(x.best_instruments||[]).join(' ')||'–',x.best_hour||'–',x.flag]))):'<p class="hint">இந்த காலத்தில் signal இல்லை.</p>');
  const hist=(d.history.length?table(['Date','Signal','Contract','Signal LTP','Entry time','Entry','LTP','Exit time','Exit','Reason','Net','Result'],d.history.map(v=>tr([v.day,time(v.created),v.contract,money(v.signal_ltp),time(v.entered),money(v.entry),money(v.ltp),time(v.exited),money(v.exit),v.reason,money(v.net),v.result||v.status]))):'<p class="hint">No signals.</p>')+
    '<div class="row" style="margin-top:6px"><input type="date" id="fd-date"><button id="fd-all">All dates</button><a class="btn" id="fd-csv" download="footdex.csv">CSV</a></div>';
  const scan=table(['Future','Time','LTP','State','Side','Readiness','Direction','Checks'],d.symbols.map(v=>{const x=((I.scanner||{}).list||[]).find(z=>z.symbol===v.symbol)||{};return tr([v.symbol,time(v.t),n(v.ltp),v.stale?'STALE':v.decision.status,x.side||v.decision.side||'',x.score==null?'–':x.score,x.dir||'–',v.decision.reason])}));
  return '<div id="fd-chart"></div>'+sec('📊 Volume Profile (Tamil)',prof,true)+sec('📉 Delta & CVD',deltaSVG(D.delta_bars))+sec('🧱 Imbalance · Absorption · Footprint patterns',pats)+
    sec('🪤 Trap detection',traps)+sec('💧 Liquidity zones',zones)+sec('⏱ Multi-timeframe',wrap('<table><thead><tr><th>TF</th><th>Use</th><th>Completed</th><th>Developing</th></tr></thead><tbody>'+mt+'</tbody></table>'))+
    sec('🧮 Setup score calculation',score)+sec('📈 Strategy statistics',stats)+sec('📜 Full signal history',hist)+sec('📡 All instruments',scan)+'<div id="fd-orders"></div>'; }
function renderChart(d){ const a=d.chart||{},b=a.bars||[],vp=a.vp||{},s=d.symbols.find(x=>x.symbol===d.selected),f=s?.decision||{},r=d.recent;
  const lines=[['POC',vp.poc,'#ffce6b'],['VAH',vp.vah,'#62afff'],['VAL',vp.val,'#62afff'],['Last',s?.ltp,'#eaf1fa']];
  if(r&&r.future===s?.contract)lines.push(['Ref',r.level,'#c6a4ff'],['Invalid',r.invalidation,'#ff8f98']);
  let h='<details class="box" data-k="chart"'+(OPEN.has('chart')?' open':'')+'><summary>🕯 '+e(s?.contract||'Futures')+' · 5 min footprint & profile</summary>'+chart(b,lines,a.levels||[],false)+
   '<small>'+e(f.status||'')+' · '+e(f.reason||'')+' · Coverage 5m '+(b.length?n(b.at(-1).coverage)+'%':'–')+' · Gaps '+n(a.gaps)+'</small>';
  if(b.length){ const last=b.slice(-5),px=[...new Set(last.flatMap(v=>v.cells.map(z=>z[0])))].sort((x,y)=>y-x), maps=last.map(v=>new Map(v.cells.map(z=>[z[0],z])));
    const rows=px.map(p=>'<tr><td>'+n(p)+'</td>'+last.map((v,i)=>{const z=maps[i].get(p);return z?'<td class="'+(v.buy.includes(p)?'buy':v.sell.includes(p)?'sell':'')+'"><span class="dn">'+n(z[1])+'</span> × <span class="up">'+n(z[2])+'</span>'+(z[3]?' · ?'+n(z[3]):'')+'</td>':'<td>–</td>'}).join('')+'</tr>');
    rows.push(tr(['Delta',...last.map(v=>n(v.delta))]));
    h+='<h3 style="margin-top:10px">Footprint · Sell × Buy</h3><small>width '+n(a.width)+' · green/red = stacked imbalance run</small>'+table(['Price',...last.map(v=>time(v.t).slice(0,5))],rows); }
  $('chart').innerHTML=h+'</details>';
  $('orders').innerHTML=r?'<details class="box" data-k="orders"'+(OPEN.has('orders')?' open':'')+'><summary>💹 '+e(r.contract)+' · option premium</summary>'+chart((r.option_path||[]).map(([t,bid,ask,c])=>({t,h:Math.max(ask,c),l:Math.min(bid,c),bid,ask,c})),
    [['Trigger',r.trigger,'#8abafa'],['Entry',r.entry,'#c7a7ff'],['SL',r.sl,'#ff8f98'],...(r.targets||[]).map((v,i)=>['T'+(i+1),v,'#53d4b0'])],[],true)+'</details>':''; }
/* ───────── alerts (deduped, no delayed alerts) ───────── */
const SEEN=new Set(ls.get('seen_'+new Date().toISOString().slice(0,10),[]));
let AC=null;
function beep(kind){ if(!ST.alerts.sound) return; try{ AC=AC||new (window.AudioContext||window.webkitAudioContext)();
  const f={pre:[660],confirmed:[880,1100],entry:[880,1320],target:[1046,1318,1568],sl:[330,247],exit:[520],cancel:[400]}[kind]||[700];
  f.forEach((hz,i)=>{const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=hz;o.connect(g);g.connect(AC.destination);const t=AC.currentTime+i*.18;g.gain.setValueAtTime(.18,t);g.gain.exponentialRampToValueAtTime(.001,t+.16);o.start(t);o.stop(t+.17);}); }catch(_){} }
function fire(key,kind,text,t){ if(SEEN.has(key)) return; SEEN.add(key); ls.set('seen_'+new Date().toISOString().slice(0,10),[...SEEN].slice(-300));
  if(ST.boot) return;                                    // first load: mark only, never flood old events
  if(t&&Date.now()/1000-t>120) return;                   // delayed → no alert
  beep(kind); if(ST.alerts.vib&&navigator.vibrate) try{navigator.vibrate(kind==='pre'?[80]:[200,80,200])}catch(_){}
  if(ST.alerts.notif&&window.Notification&&Notification.permission==='granted') try{new Notification('FOOTDEX · PAPER',{body:text,tag:key})}catch(_){}
  if(panel.hidden&&kind!=='pre'){ const b=document.querySelector('#tabs [data-p="footdex"]'); if(b&&!b.querySelector('.fdx-badge')){const s=document.createElement('span');s.className='fdx-badge';s.textContent='NEW';b.append(s);} } }
function alerts(d){ (d.prealerts||[]).forEach(p=>fire('pre|'+p.key,'pre','PRE-ALERT '+p.symbol+' '+p.side+' · '+p.k+' — entry இல்லை',p.t));
  (d.events||[]).forEach(v=>{ const nm=v.symbol+' '+(v.contract||'');
    if(v.status==='CONFIRMED'||v.entered||v.status==='ACTIVE'||v.status==='CLOSED') fire('cf|'+v.id,'confirmed','CONFIRMED '+(v.label||'')+' · '+nm,v.t);
    if(v.entered) fire('en|'+v.id,'entry','Paper ENTRY · '+nm,v.t);
    for(let i=1;i<=v.hits;i++) fire('t'+i+'|'+v.id,'target','TARGET '+i+' HIT · '+nm,v.t);
    if(v.status==='CLOSED') fire('x|'+v.id,v.reason==='SL'?'sl':'exit',(v.reason==='SL'?'STOPLOSS HIT · ':'EXIT · ')+nm+' · '+money(v.net),v.t);
    if(v.status==='EXPIRED') fire('c|'+v.id,'cancel','Setup CANCELLED · '+nm+' · '+(v.reason||''),v.t); }); }
/* ───────── render ───────── */
const OPEN=new Set(), SHUT=new Set();     /* sections the user opened / closed — kept across 3-second refreshes */
panel.addEventListener('toggle',ev=>{ const k=ev.target&&ev.target.dataset&&ev.target.dataset.k; if(!k) return;
  if(ev.target.open){OPEN.add(k);SHUT.delete(k)} else {OPEN.delete(k);SHUT.add(k)} },true);
function setH(el,h){ if(el&&el._h!==h){ el._h=h; el.innerHTML=h; } }
function render(d){ const I=d.insight||{}, D=I.detail;
  const sel=$('sym'), syms=d.symbols.map(s=>s.symbol);
  if(syms.join()!==[...sel.options].slice(1).map(o=>o.value).join()){ sel.replaceChildren(new Option('Auto',''),...syms.map(x=>new Option(x,x))); sel.value=ST.sym; }
  if(I.error){ setH($('scan'),'<p class="dn">'+e(I.error)+'</p>'); return; }
  setH($('scan'),scanHTML(I)); setH($('dec'),decHTML(I)); setH($('call'),callHTML(d));
  const simple=dirHTML(D)+meterHTML(D)+whyNoHTML(D,d)+topHTML(I)+trackHTML(I)+riskHTML(I);
  setH($('top'),''); setH($('simple'),simple);
  $('simple').hidden=false; $('adv').hidden=ST.mode!=='adv';
  if(ST.mode==='adv'){ const box=$('adv');
    const h=advHTML(d); if(box._h!==h){ box._h=h; box.innerHTML=h; renderChart(d); bindAdv(); } }
  const tg=$('tg'); if(tg) tg.onclick=()=>copyTG(d.live);
  $('config').textContent='Paper only • '+money(d.limits.capital)+' capital • '+money(d.limits.risk)+' planned risk • '+money(d.limits.daily_loss)+' daily loss • '+d.limits.daily_entries+' entries/day • '+money(d.limits.costs)+' costs • flow '+d.limits.flow+'. A score measures agreement between rules.'; }
function copyTG(r){ if(!r) return; const t='FOOTDEX · PAPER · '+r.quality+'\n'+r.label+'\n'+r.symbol+' '+r.strike+' '+r.side+' · '+r.expiry+'\nEntry above ₹'+r.trigger+' · max ₹'+r.ceiling+'\nSL ₹'+r.sl+' · T1 ₹'+(r.targets||[])[0]+'\nRisk ₹'+r.risk+' · Score '+r.score+'/100 (rule agreement)\nPaper only — not advice.';
  try{ navigator.clipboard.writeText(t).then(()=>{const b=$('tg'); if(b) b.textContent='✅ Copied'}); }catch(_){} }
function bindAdv(){ panel.querySelectorAll('.fd-per').forEach(b=>b.onclick=()=>{ST.perf=b.dataset.k;refresh()});
  const dt=$('date'), al=$('all'); if(dt){ dt.value=ST.day||''; dt.onchange=()=>{ST.all=false;ST.day=dt.value;refresh()}; }
  if(al) al.onclick=()=>{ST.all=true;ST.day='';refresh()}; }
function qp(){ const q=new URLSearchParams({span:ST.span,symbol:ST.sym,perf:ST.perf}); if(ST.all) q.set('day','all'); else if(ST.day) q.set('day',ST.day); return q; }
let busy=false, again=false;
async function refresh(){
  if(document.hidden) return; if(busy){again=true;return} busy=true;
  const mini=panel.hidden, ac=new AbortController(), timer=setTimeout(()=>ac.abort(),6000);
  try{ const resp=await fetch('/api/footdex'+(mini?'/live':'?'+qp()),{cache:'no-store',signal:ac.signal});
    const d=await resp.json(); if(!resp.ok) throw Error(d.error||'Feed unavailable');
    const r=d.live; strip.replaceChildren();
    if(r&&!r.stale){ const b=document.createElement('button'); b.style.borderLeft='5px solid '+(r.side==='CE'?'#22c55e':'#ef4444');
      b.textContent='🦶 FOOTDEX · PAPER · '+r.quality+' · '+r.label+' · '+r.contract+' · '+r.status+' · Entry above '+money(r.trigger)+' · LTP '+money(r.ltp)+' · SL '+money(r.sl)+' · T1 '+money((r.targets||[])[0]);
      b.onclick=()=>{document.querySelector('#tabs [data-p="footdex"]').click();panel.scrollIntoView({block:'start'})}; strip.append(b); }
    alerts(mini?d:(d.insight||{})); ST.boot=false;
    if(!mini){ render(d); const c=$('csv'); if(c) c.href='/api/footdex.csv?'+qp(); }
  }catch(err){ strip.replaceChildren(); if(!mini) setH($('scan'),'<p class="dn">OFFLINE • '+e(err.message)+'</p>'); }
  finally{ busy=false; clearTimeout(timer); if(again){again=false;setTimeout(refresh,20)} } }
function modeBtns(){ $('m-simple').className=ST.mode==='simple'?'on':''; $('m-adv').className=ST.mode==='adv'?'on':'';
  ['sound','vib','notif','flash'].forEach(k=>{$('a-'+k).className=ST.alerts[k]?'on':''}); }
$('m-simple').onclick=()=>{ST.mode='simple';ls.set('mode','simple');modeBtns();refresh()};
$('m-adv').onclick=()=>{ST.mode='adv';ls.set('mode','adv');modeBtns();refresh()};
['sound','vib','notif','flash'].forEach(k=>$('a-'+k).onclick=()=>{ ST.alerts[k]=!ST.alerts[k];
  if(k==='notif'&&ST.alerts.notif&&window.Notification&&Notification.permission!=='granted') try{Notification.requestPermission()}catch(_){}
  if(k==='sound'&&ST.alerts.sound) beep('pre'); ls.set('alerts',ST.alerts); modeBtns(); });
$('sym').onchange=()=>{ST.sym=$('sym').value;refresh()}; $('refresh').onclick=refresh;
const tabBtn=document.querySelector('#tabs [data-p="footdex"]');
if(tabBtn) tabBtn.addEventListener('click',()=>{ const b=tabBtn.querySelector('.fdx-badge'); if(b) b.remove(); setTimeout(refresh,0); });
document.addEventListener('visibilitychange',()=>{if(document.hidden)strip.replaceChildren();else refresh()});
setInterval(()=>{ const c=$('cd'); if(c){ const s=Math.max(0,Math.round(+c.dataset.t-Date.now()/1000)); c.textContent=s+' s'; } },1000);
modeBtns(); setInterval(refresh,3000); refresh();
})();
