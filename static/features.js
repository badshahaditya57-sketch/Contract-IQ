/* ContractIQ advanced review tools. All data remains in the current browser session. */
(()=>{
const el=id=>document.getElementById(id);
const make=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=String(text);return x};
let review=null,checks=[],custom=[];
const save=(name,content,type)=>{const url=URL.createObjectURL(new Blob([content],{type}));const a=make('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
const riskIndex=()=>{const map=new Map();for(const f of review.findings)for(const e of f.evidence)if(!map.has(e.segment)||f.severity==='High')map.set(e.segment,f.severity);return map};
function viewer(){
 const root=el('documentViewer');root.replaceChildren();if(!review)return;
 const search=el('clauseSearch').value.toLowerCase(),priority=el('clausePriority').value,risks=riskIndex();
 const rows=(review.document_segments||[]).filter(s=>s.text.toLowerCase().includes(search)&&(priority==='All'||risks.get(s.segment)===priority));
 const summary=make('p','subtitle',rows.length+' matching segments · '+(review.segments_truncated?'First 200 segments shown':'All segments shown'));root.append(summary);
 for(const s of rows){const row=make('div','document-segment '+(risks.get(s.segment)||''));row.append(make('small','',(s.page?'p.'+s.page+' · ':'')+String(s.segment).padStart(3,'0')),make('span','',s.text));row.id='ci-segment-'+s.segment;root.append(row)}
 if(!rows.length)root.append(make('p','subtitle','No matching text segments.'));
}
function checklist(){
 const root=el('reviewChecklist');root.replaceChildren();
 checks.forEach((c,i)=>{const label=make('label','check-row'),input=make('input');input.type='checkbox';input.checked=c.checked;input.onchange=()=>c.checked=input.checked;label.append(input,make('span','',c.title+' — '+c.question));root.append(label)});
}
function obligations(){
 const root=el('obligationList');root.replaceChildren();
 for(const o of review.obligations||[]){const d=make('details','obligation-item');d.append(make('summary','', 'Text segment '+o.segment),make('p','',o.text),make('small','',o.status));root.append(d)}
 if(!root.children.length)root.append(make('p','subtitle','No deadline-related text patterns detected. Manual review is still necessary.'));
}
function show(data){review=data;custom=[];checks=(data.checklist||[]).map(c=>({...c}));el('featureSuite').hidden=false;el('contractType').textContent='Likely contract type: '+data.contract_type+' · Classification is heuristic';el('clauseSearch').value='';el('clausePriority').value='All';el('customRuleResults').replaceChildren();viewer();checklist();obligations()}
window.addEventListener('contractiq:analysis',e=>show(e.detail));
window.addEventListener('contractiq:comparison',e=>{const x=e.detail.risk_changes,root=el('compareRiskDelta');if(!x)return;root.hidden=false;root.replaceChildren(make('h3','','Detected pattern changes (not legal materiality)'),make('p','', 'Added: '+(x.added.join(', ')||'None')),make('p','', 'Removed: '+(x.removed.join(', ')||'None')),make('p','subtitle','Unvalidated indicators: '+x.original_indicator+'/100 → '+x.revised_indicator+'/100'))});
el('clauseSearch').addEventListener('input',viewer);el('clausePriority').addEventListener('change',viewer);
el('addCustomRule').onclick=()=>{if(!review)return;const keyword=el('customKeyword').value.trim().slice(0,80);if(!keyword)return;const hits=(review.document_segments||[]).filter(x=>x.text.toLowerCase().includes(keyword.toLowerCase()));const p=make('p','', '“'+keyword+'” — '+hits.length+' matching displayed segments'+(review.segments_truncated?' (first 200 only)':''));el('customRuleResults').append(p);custom.push({keyword,segments:hits.map(x=>x.segment)});el('customKeyword').value=''};
el('calculateScenario').onclick=()=>{const b=Number(el('scenarioBase').value),r=Number(el('scenarioRate').value),n=Number(el('scenarioPeriods').value);const valid=[b,r,n].every(Number.isFinite)&&b>=0&&r>=0&&Number.isInteger(n)&&n>=0&&[el('scenarioBase'),el('scenarioRate'),el('scenarioPeriods')].every(x=>x.value!=='');el('scenarioResult').textContent=valid?'Illustrative charge: ₹'+(b*r*n/100).toLocaleString('en-IN',{maximumFractionDigits:2})+' (simple calculation; not a contractual determination)':'Enter a nonnegative base, rate and whole number of periods.'};
el('downloadChecklist').onclick=()=>{if(!review)return;save('contractiq-checklist.txt',review.filename+'\n'+checks.map(x=>(x.checked?'[x] ':'[ ] ')+x.title+': '+x.question).join('\n')+'\nNot legal advice.','text/plain')};
el('downloadReview').onclick=()=>{if(!review)return;save('contractiq-review.json',JSON.stringify({analysis:review,checklist:checks,custom_keyword_alerts:custom,disclaimer:'Rule-based preliminary screening; not legal advice.'},null,2),'application/json')};
})();