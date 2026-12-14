
const $=s=>document.querySelector(s);
const $$=s=>[...document.querySelectorAll(s)];
const node=(tag,cls,value)=>{let x=document.createElement(tag);x.className=cls||'';if(value!==undefined)x.textContent=String(value);return x};
function nav(page){$$('.page').forEach(x=>x.classList.toggle('visible',x.id===page));$$('.nav').forEach(x=>x.classList.toggle('active',x.dataset.page===page));$('#crumb').textContent=({overview:'Overview',analyze:'Contract Analyzer',compare:'Compare Drafts',guide:'How it Works'})[page];window.scrollTo(0,0)}
$$('.nav').forEach(x=>x.onclick=()=>nav(x.dataset.page));
[['#overviewUpload','analyze'],['#tileAnalyze','analyze'],['#tileCompare','compare']].forEach(([s,id])=>$(s).onclick=()=>nav(id));
['#overviewSample','#tileSample'].forEach(id=>$(id).onclick=()=>{nav('analyze');demo()});
const file=$('#file');file.onchange=()=>$('#fileName').textContent=file.files[0]?.name||'';
const drop=$('#drop');
['dragenter','dragover'].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.add('drag')}));
['dragleave','drop'].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.remove('drag')}));
drop.addEventListener('drop',e=>{if(e.dataTransfer.files.length){const transfer=new DataTransfer();transfer.items.add(e.dataTransfer.files[0]);file.files=transfer.files;$('#fileName').textContent=file.files[0].name}});
function busy(v){$('#runSample').disabled=v;$('#runAnalyze').disabled=v;$('#loading').hidden=!v;if(v)$('#error').hidden=true}
async function unpack(response){let result=await response.json();if(!response.ok)throw Error(typeof result.detail==='string'?result.detail:'Request failed');return result}
function error(e,id='#error'){const x=$(id);x.textContent=e.message||String(e);x.hidden=false}
async function demo(){busy(true);try{const data=await unpack(await fetch('/api/sample'));file.value='';$('#fileName').textContent='';render(data)}catch(e){error(e)}finally{busy(false)}}
async function analyze(){if(!file.files.length){error(new Error('Select a contract or try the sample demo.'));return}busy(true);try{let b=new FormData();b.append('file',file.files[0]);render(await unpack(await fetch('/api/analyze',{method:'POST',body:b})))}catch(e){error(e)}finally{busy(false)}}
$('#runSample').onclick=demo;$('#runAnalyze').onclick=analyze;
function render(data){$('#results').hidden=false;$('#resultTitle').textContent='Analysis • '+data.filename;$('#score').textContent=data.score+'/100';$('#high').textContent=data.counts.High;$('#medium').textContent=data.counts.Medium;$('#segments').textContent=data.segments;$('#countTag').textContent=data.findings.length+' findings';$('#download').disabled=!file.files.length;let root=$('#findings');root.replaceChildren();if(!data.findings.length)root.append(node('p','subtitle','No configured risk patterns matched. This does not mean the agreement is safe.'));
for(const f of data.findings){let card=node('article','finding'),heading=node('div','findingtop');heading.append(node('h4','',f.title),node('span','severity '+f.severity,f.severity));card.append(heading,node('p','',f.meaning));for(const evidence of f.evidence)card.append(node('div','evidence','Text segment '+evidence.segment+' — '+evidence.quote));card.append(node('p','recommendation','Suggested review point: '+f.action));root.append(card)}
const panel=$('#financial');panel.replaceChildren();for(const [label,key] of [['Amounts','amounts'],['Percentages','percentages'],['Time periods','periods']]){let term=node('div','term');term.append(node('span','',label),node('strong','',(data.financials[key]||[]).join(', ')||'Not detected'));panel.append(term)}updateAnalytics(data);$('#results').scrollIntoView({behavior:'smooth',block:'start'})}
$('#download').onclick=async()=>{if(!file.files.length)return;$('#download').disabled=true;try{let b=new FormData();b.append('file',file.files[0]);const r=await fetch('/api/report',{method:'POST',body:b});if(!r.ok)throw Error('Report generation failed');let url=URL.createObjectURL(await r.blob()),a=node('a');a.href=url;a.download='contractiq-report.pdf';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){error(e)}finally{$('#download').disabled=false}};
[['#original','#origName'],['#revised','#revName']].forEach(([i,l])=>$(i).onchange=()=>$(l).textContent=$(i).files[0]?.name||'No file selected');
$('#runCompare').onclick=async()=>{const err=$('#compareError');err.hidden=true;if(!$('#original').files.length||!$('#revised').files.length){error(new Error('Select both files.'),'#compareError');return}const b=new FormData();b.append('original',$('#original').files[0]);b.append('revised',$('#revised').files[0]);$('#runCompare').disabled=true;try{const result=await unpack(await fetch('/api/compare',{method:'POST',body:b})),root=$('#compareResult');root.replaceChildren(node('h2','',result.total_changes+' text change groups'));if(!result.changes.length)root.append(node('p','','No text differences detected.'));for(const item of result.changes){let card=node('div','change');card.append(node('b','',item.type));if(item.before)card.append(node('pre','old','Before: '+item.before));if(item.after)card.append(node('pre','new','After: '+item.after));root.append(card)}}catch(e){error(e,'#compareError')}finally{$('#runCompare').disabled=false}};

const originalRender=render;
render=function(data){
 originalRender(data);
 let dash=document.getElementById('riskDashboard');
 if(!dash){dash=node('section','panel');dash.id='riskDashboard';document.querySelector('.analysisgrid').before(dash)}
 dash.replaceChildren(node('h3','','Risk intelligence'));
 const total=data.findings.length;
 for(const level of ['High','Medium','Low']){
 const count=data.findings.filter(f=>f.severity===level).length;
 const row=node('div','term');const label=node('span','',level+' priority');const bar=node('progress','');bar.max=Math.max(total,1);bar.value=count;bar.setAttribute('aria-label',level+' priority findings');row.append(label,bar,node('strong','',count));dash.append(row)}
 const filters=node('div','actions');
 for(const level of ['All','High','Medium','Low']){const b=node('button','outline',level);b.type='button';b.onclick=()=>{document.querySelectorAll('#findings .finding').forEach(c=>{c.hidden=level!=='All'&&!c.querySelector('.severity').classList.contains(level)});filters.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)))};b.setAttribute('aria-pressed',String(level==='All'));filters.append(b)}dash.append(filters);
};

function updateAnalytics(data){
 let root=document.getElementById('analytics');if(!root)return;
 root.replaceChildren(node('h3','','Risk intelligence · latest analysis'));
 let total=data.findings.length;
 let bars=node('div','riskbars');
 for(const level of ['High','Medium','Low']){
 let count=data.findings.filter(f=>f.severity===level).length;
 let row=node('div','riskrow'),track=node('div','risktrack'),fill=node('div','riskfill '+level);
 fill.style.width=(total?100*count/total:0)+'%';track.append(fill);
 row.append(node('span','',level),track,node('strong','',count));bars.append(row)}
 root.append(node('p','subtitle',data.filename+' · '+total+' matched patterns'),bars);
 let filter=node('select','riskfilter');filter.setAttribute('aria-label','Filter findings by priority');
 for(const level of ['All','High','Medium','Low']){let o=node('option','',level);o.value=level;filter.append(o)}
 filter.onchange=()=>{$$('#findings .finding').forEach(card=>{card.hidden=filter.value!=='All'&&!card.querySelector('.severity').classList.contains(filter.value)})};
 root.append(filter);
 let overview=document.getElementById('overviewAnalytics');overview.replaceChildren(node('h2','','Latest contract review'),node('p','subtitle',data.filename));
 let stats=node('div','stats');for(const [label,value] of [['Exposure indicator',data.score+'/100'],['Matched patterns',total],['High priority',data.counts.High],['Text segments',data.segments]]){let card=node('div','stat');card.append(node('span','',label),node('strong','',value));stats.append(card)}overview.append(stats);
}
