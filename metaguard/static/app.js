'use strict';
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let current = null, busy = false, polling = false;
const pct = n => `${(n*100).toFixed(0)}%`;
const clock = s => new Date(s).toLocaleTimeString();
function render(s){
 current=s;
 $('connection').textContent='● Live sandbox';
 const apps=s.services.filter(x=>['feed','chat','social'].includes(x.service));
 const active=s.incidents.filter(x=>x.status!=='resolved');
 const last=s.incidents.find(x=>x.status==='resolved');
 const cards=[['Healthy components',`${s.services.filter(x=>!x.anomaly).length}/${s.services.length}`],['App error rate',pct(apps.reduce((a,x)=>a+x.error_rate,0)/apps.length)],['Active incidents',active.length],['Last recovery',last?`${last.recovery_seconds.toFixed(1)}s`:'—']];
 $('kpis').innerHTML=cards.map(([k,v])=>`<div class="kpi"><small>${esc(k)}</small><strong>${esc(v)}</strong></div>`).join('');
 $('services').innerHTML=`<table><thead><tr><th>Component</th><th>Status</th><th>Error</th><th>p95</th><th>Load</th></tr></thead><tbody>${s.services.map(x=>`<tr><td>${esc(x.service)}</td><td><span class="pill ${x.anomaly?'bad':'good'}">${x.anomaly?'Degraded':'Healthy'}</span></td><td>${pct(x.error_rate)}</td><td>${x.p95_ms.toFixed(0)} ms</td><td>${pct(x.saturation)}</td></tr>`).join('')}</tbody></table>`;
 const r=s.diagnosis.recommendation;
 $('diagnosis').innerHTML=r?`<p class="warn"><b>${esc(r.target)} · ${esc(r.hypothesis.replaceAll('_',' '))}</b></p><p>Proposed action: <b>${esc(r.action)}</b></p><p class="muted">${r.evidence.map(esc).join(' · ')}</p><p class="muted">Ranked hypothesis; approval required.</p>`:'<p class="muted">No anomalous components. Monitoring continues.</p>';
 $('recover').disabled=busy||!r; $('inject').disabled=busy;
 $('incidents').innerHTML=s.incidents.slice(0,5).map(i=>`<div class="incident"><strong>${esc(i.severity)} · ${esc(i.id)} <span class="${i.status==='resolved'?'good':'warn'}">${esc(i.status)}</span></strong><div class="muted">${esc(i.affected.join(', '))} · ${esc(clock(i.detected_at))}</div><div>${i.status==='resolved'?`Verified in ${i.recovery_seconds.toFixed(1)}s`:i.status==='verifying'?`Healthy checks: ${i.healthy_checks}/3`:'Awaiting recovery'}</div></div>`).join('')||'<p class="muted">No incidents yet. Inject a fault to begin.</p>';
 $('events').innerHTML=s.events.slice(0,12).map(e=>`<div class="event"><time>${esc(clock(e.at))}</time> <span class="${e.level==='critical'?'bad':e.level==='warning'?'warn':'good'}">${esc(e.level.toUpperCase())}</span> · ${esc(e.message)} ${e.target?`· ${esc(e.target)}`:''} ${e.action?`· ${esc(e.action)}`:''}</div>`).join('')||'<p class="muted">Waiting for events.</p>';
 const h=s.history, w=580, left=38, right=567, top=12, bottom=150;
 const points=h.map((p,i)=>`${left+(right-left)*i/Math.max(1,h.length-1)},${bottom-(bottom-top)*p.error_rate}`).join(' ');
 $('chart').innerHTML=`<svg viewBox="0 0 ${w} 174" role="img" aria-label="Synthetic application error rate history">${[0,.25,.5,.75,1].map(n=>{const y=bottom-(bottom-top)*n;return `<line x1="${left}" y1="${y}" x2="${right}" y2="${y}" stroke="#26354a"/><text x="0" y="${y+4}" fill="#9caec5" font-size="10">${pct(n)}</text>`}).join('')}<polyline points="${points}" fill="none" stroke="#61dfcb" stroke-width="2.5" stroke-linejoin="round"/><text x="${left}" y="169" fill="#9caec5" font-size="10">${h.length?esc(clock(h[0].at)):''}</text><text x="${right}" y="169" text-anchor="end" fill="#9caec5" font-size="10">Now</text></svg>`;
}
async function api(url, body){ const res=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'});const data=await res.json();if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'Request failed');return data; }
async function poll(){if(busy||polling)return;polling=true;try{const state=await api('/api/state');if(!busy)render(state)}catch(e){$('connection').textContent='Disconnected';$('recover').disabled=true;}finally{polling=false}}
async function action(path, body){if(busy)return;busy=true;$('inject').disabled=true;$('recover').disabled=true;$('feedback').textContent='Submitting…';try{render(await api(path,body));$('feedback').textContent='Action accepted.'}catch(e){$('feedback').textContent=e.message}finally{busy=false;if(current)render(current);poll()}}
$('fault-form').addEventListener('submit',e=>{e.preventDefault();action('/api/faults',{target:$('target').value,fault:$('fault').value})});
$('recover').addEventListener('click',()=>{const r=current?.diagnosis.recommendation;if(r&&window.confirm(`Approve ${r.action} for ${r.target} in the sandbox?`))action('/api/recovery',{target:r.target,action:r.action,confirmed:true})});
poll();setInterval(poll,1800);
