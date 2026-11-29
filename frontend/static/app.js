import {wireMonthExplorer} from './month-explorer.js';
import {icon,esc,option,modelNames,modal,toast,copy,stats,csv} from './ui.js';
import {health,connection,search,snapshot,productDetail,kpis,clearSnapshots,uploadDataset,resetDataset,selectWorkspace} from './data.js';
import {studio,studioState,explain,exportRecs} from './studio.js';
import {customerView,people,copyProfile} from './customers.js';
import {catalogView,catalog,inspect} from './catalog.js';
import {benchView,bench,exportBench,systemView} from './benchmarks.js';
import * as workspace from './workspace.js';

const isWorkspace=true;
const views={overview:workspace.overview,studio,customers:customerView,catalog:catalogView,benchmarks:benchView,reports:workspace.reports,system:systemView};
const labels={overview:'Overview',studio:'Recommendations',customers:'Customers',catalog:'Catalog',benchmarks:'Benchmarks',reports:'Reports',system:'System'};
const main=document.querySelector('main'),dialog=document.querySelector('dialog');
let active='overview',renderTicket=0,searchTicket=0,searchTimer,inputTimer;
let hits=[],highlight=0;
function navLink(key) {
  const current=active===key?'aria-current="page"':'';
  const short={overview:'Overview',studio:'Picks',customers:'Customers',catalog:'Catalog',benchmarks:'Models',reports:'Reports',system:'System'};
  return `<a href="#${key}" data-nav="${key}" ${current} title="${labels[key]}" aria-label="${labels[key]}">${icon(key,20)}<span>${short[key]}</span></a>`;
}
function shell() {
  if(isWorkspace){
    document.querySelector('#sidebar').innerHTML=workspace.navigation(active);
    document.querySelector('#topbar').innerHTML=workspace.topbar(active);
    return;
  }
  document.querySelector('#sidebar').innerHTML=Object.keys(views).map(navLink).join('');
  document.querySelector('#topbar').innerHTML=`
    <div class="global-wrap"><label class="global-search">${icon('search',15)}<input id="global" role="combobox" aria-controls="suggestions" aria-expanded="false" aria-autocomplete="list" placeholder="Search workspace" autocomplete="off" aria-label="Search customers and products"><kbd>/</kbd></label><div class="suggestions" role="listbox" id="suggestions" hidden></div></div>
    <button class="status ${connection.online?'online':'offline'}" data-action="status" title="Connection details"><i></i>${connection.online?'API connected':'Saved data'}</button>
    <button class="icon refresh" data-action="refresh" aria-label="Refresh data">${icon('refresh',15)}</button>
    <a class="simple-edition-link" style="font-size:12px;color:var(--secondary)" href="simple.html">Simple</a>
    <a class="classic-link" href="classic.html${esc(location.hash)}" title="Open Classic design">${icon('layers',14)}<span>Classic</span></a>`;
}
function route(){
 const [view,param]=location.hash.slice(1).split('/');
 active=Object.hasOwn(views,view)?view:'overview';
 if(active==='customers')people.id=param&&/^\d+$/.test(param)?param:'';
 if(active==='studio'&&param&&/^\d+$/.test(param)){studioState.id=param;studioState.generated=true}
 document.title=labels[active]+' · EcomIQ';
 document.body.classList.remove('mobile-open');shell();render();window.scrollTo(0,0);
}
function go(view,param=''){
 if(dialog.open)dialog.close();
 const hash='#'+view+(param?'/'+encodeURIComponent(param):'');
 if(location.hash===hash){route()}else location.hash=hash;
}
async function render(preserve=false){
 const ticket=++renderTicket,focus=document.activeElement,id=focus?.id,pos=focus?.selectionStart;
 main.setAttribute('aria-busy','true');
 if(!preserve)main.innerHTML='<div class="loading" role="status"><i></i>'+ (active==='studio'&&studioState.generated?'Scoring catalog…':'Loading '+labels[active]+'…')+'</div>';
 try{
   const html=await views[active]();
   if(ticket!==renderTicket)return;
   main.innerHTML=html;
   if(preserve&&id){const input=document.getElementById(id);if(input){input.focus({preventScroll:true});if(pos!=null&&input.setSelectionRange)input.setSelectionRange(pos,pos)}}
 }catch(error){if(ticket===renderTicket)main.innerHTML=`<section class="panel empty"><h2>Unable to load this view</h2><p>${esc(error.message)}</p><button class="btn" data-action="refresh">Retry connection</button></section>`}
 finally{if(ticket===renderTicket)main.removeAttribute('aria-busy')}
}
async function refresh(){++renderTicket;main.innerHTML='<div class="loading" role="status"><i></i>Refreshing data…</div>';clearSnapshots();await health();shell();await render();if(!main.querySelector('[data-action=refresh]'))toast('Workspace refreshed')}
function hideSearch(){++searchTicket;clearTimeout(searchTimer);hits=[];const box=document.querySelector('#suggestions');if(box)box.hidden=true;document.querySelector('#global')?.setAttribute('aria-expanded','false')}
async function suggestions(q,ticket){
 const [products,customers]=await Promise.all([search(q,5),snapshot('customers')]);
 if(ticket!==searchTicket)return;
 const ids=/^\d+$/.test(q)?customers.filter(c=>String(c.customer_id).startsWith(q)).slice(0,4):[];
 hits=[...ids.map(c=>({id:c.customer_id,title:'Customer '+c.customer_id,meta:c.country,type:'customers'})),...products.map(p=>({id:p.stock_code,title:p.description,meta:p.stock_code,type:'catalog'}))];
 hits.sort((a,b)=>Number(String(b.id).toLowerCase()===q.toLowerCase())-Number(String(a.id).toLowerCase()===q.toLowerCase()));
 const box=document.querySelector('#suggestions');highlight=0;
 box.innerHTML=hits.map((h,i)=>`<button role="option" id="result-${i}" aria-selected="${i===0}" data-hit="${i}">${icon(h.type,16)}<span>${esc(h.title)}<small>${esc(h.meta)}</small></span></button>`).join('')||'<small class="no-hits">No matching customers or products</small>';
 box.hidden=false;const input=document.querySelector('#global');input.setAttribute('aria-expanded','true');if(hits.length)input.setAttribute('aria-activedescendant','result-0');
}
async function openHit(hit){if(!hit)return;hideSearch();if(hit.type==='customers')go('customers',hit.id);else{catalog.query=hit.id;catalog.page=0;catalog.tab='all';go('catalog');await inspect(hit.id)}}
window.addEventListener('hashchange',()=>{hideSearch();route()});
function applyModel(value){studioState.model=value;studioState.compare=false}
document.addEventListener('submit',async e=>{
 if(e.target.id==='rec-form'){
  e.preventDefault();studioState.id=document.querySelector('#rec-id').value.trim();studioState.generated=true;go('studio',studioState.id);return;
 }
 if(e.target.id==='upload-form'){
  e.preventDefault();
  const input=document.querySelector('#dataset-file');
  const bizName=document.querySelector('#business-name')?.value||'';
  const file=input?.files?.[0];
  if(!file)return toast('Please select a .csv or .xlsx file first');
  const btn=e.target.querySelector('button[type="submit"]');
  if(btn){btn.disabled=true;btn.textContent='Cleaning, training & evaluating...'}
  try{
   const res=await uploadDataset(file,bizName);
   if(res.sample_customer_ids?.length){studioState.id=String(res.sample_customer_ids[0]);studioState.generated=true}
   dialog.close();
   shell();
   await render();
   toast(`Workspace "${res.dataset_name}" ready (${res.ml_activated?'ML activated':'Popularity fallback'})`);
  }catch(err){
   toast(err.message);
   if(btn){btn.disabled=false;btn.textContent='Upload & analyze'}
  }
 }
});
document.addEventListener('change',e=>{
 const {id,value,checked}=e.target;
 switch(id){
 case 'period':workspace.filters.period=value;break;
 case 'segment':workspace.filters.segment=value;break;
 case 'studio-model':applyModel(value);if(active!=='studio')return;break;
 case 'compare':studioState.compare=checked;break;
 case 'people-country':people.country=value;people.page=0;break;
 case 'people-segment':people.segment=value;people.page=0;break;
 case 'people-sort':people.sort=value;people.page=0;break;
 case 'catalog-size':catalog.size=+value;catalog.page=0;break;
 case 'intervals':bench.intervals=checked;break;
 default:return;
 }
 render();
});
document.addEventListener('input',e=>{
 const {id,value}=e.target;
 if(id==='global'){
  hideSearch();const q=value.trim(),ticket=searchTicket;if(q)searchTimer=setTimeout(()=>suggestions(q,ticket).catch(err=>{if(ticket===searchTicket)toast(err.message)}),200);return;
 }
 if(id==='catalog-query'||id==='people-query'){
  const s=id==='catalog-query'?catalog:people;s.query=value;s.page=0;
  clearTimeout(inputTimer);++renderTicket;inputTimer=setTimeout(()=>render(true),300);
 }
});
document.addEventListener('keydown',async e=>{
 if(e.key==='/'&&!['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)&&!dialog.open){e.preventDefault();document.querySelector('#global').focus()}
 if(e.key==='Escape'){hideSearch();document.body.classList.remove('mobile-open')}
 if(e.target.id!=='global')return;
 if(e.key==='Enter'){
  e.preventDefault();const q=e.target.value.trim();
  if(q&&!hits.length){clearTimeout(searchTimer);try{await suggestions(q,++searchTicket)}catch(err){toast(err.message);return}}
  if(hits.length)await openHit(hits[highlight]);else if(/^\d+$/.test(q)){hideSearch();go('customers',q)}
 }
 if(hits.length&&['ArrowDown','ArrowUp'].includes(e.key)){
  e.preventDefault();highlight=(highlight+(e.key==='ArrowDown'?1:-1)+hits.length)%hits.length;
  document.querySelectorAll('[data-hit]').forEach((el,i)=>el.setAttribute('aria-selected',String(i===highlight)));e.target.setAttribute('aria-activedescendant','result-'+highlight);
 }
});
document.addEventListener('click',async e=>{
 try{
 const el=e.target.closest('button,a');if(!e.target.closest('.global-wrap'))hideSearch();
 if(e.target===dialog){const b=dialog.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)dialog.close()}
 if(!el)return;
 const d=el.dataset;
 if(d.nav){document.body.classList.remove('mobile-open');return}
 if(d.hit!==undefined)return await openHit(hits[+d.hit]);
 if(d.copy)return await copy(d.copy);
 if(d.sku)return await inspect(d.sku);
 if(d.explain)return await explain(d.explain,d.item);
 if(d.customer)return go('customers',d.customer);
 if(d.pick){studioState.generated=true;studioState.id=d.pick;return go('studio',d.pick)}
 if(d.buyers){const detail=await productDetail(d.buyers);Object.assign(people,{buyers:new Set(detail?.buyers||[]),sku:d.buyers,query:'',country:'All countries',segment:'All segments',page:0});return go('customers')}
 if(d.series){workspace.filters.series=d.series;return render()}
 if(d.tab){catalog.tab=d.tab;catalog.page=0;return render()}
 if(d.sort){catalog.direction=catalog.sort===d.sort?-catalog.direction:-1;catalog.sort=d.sort;catalog.page=0;return render()}
 if(d.page){(d.page==='people'?people:catalog).page+=+d.step;return render()}
 if(d.arch){bench.architecture=d.arch;return render()}
 if(d.workspace){await selectWorkspace(d.workspace);studioState.generated=false;shell();await render();return toast('Switched workspace')}
 switch(d.action){
 case 'close':return dialog.close();
 case 'refresh':return await refresh();
 case 'sidebar':el.setAttribute('aria-expanded',String(document.body.classList.toggle('mobile-open')));return;
 case 'export-bench':return exportBench();
 case 'export-recs':return exportRecs();
 case 'export-report':return workspace.exportReport();
 case 'open-upload':return modal('Upload retail dataset',`
   <p class="modal-lead">Upload any business's <code>.csv</code> or <code>.xlsx</code> transactions to clean data, build features, retrain &amp; evaluate custom ML models in an isolated workspace.</p>
   <p><small>Required columns: <code>InvoiceNo</code>, <code>StockCode</code>, <code>Description</code>, <code>Quantity</code>, <code>InvoiceDate</code>, <code>UnitPrice</code>, <code>CustomerID</code>, <code>Country</code></small></p>
   <form id="upload-form" style="margin-top:14px;display:grid;gap:12px">
     <label style="display:grid;gap:4px"><small>Business / Workspace Name (optional)</small><input id="business-name" type="text" placeholder="e.g. Store A Retail"></label>
     <input id="dataset-file" type="file" accept=".csv,.xlsx,.xls" required>
     <div class="actions">
       <button class="btn primary" type="submit">${icon('upload',15)}Upload &amp; train</button>
       <button class="btn" type="button" data-action="sample-csv">${icon('download',15)}Sample CSV</button>
       ${connection.datasetMode==='custom'?`<button class="btn" type="button" data-action="reset-dataset">${icon('refresh',15)}Reset default</button>`:''}
     </div>
   </form>`);
 case 'sample-csv':return csv('sample-retail-dataset',[
   {InvoiceNo:'INV1001',StockCode:'SKU101',Description:'WIRELESS MOUSE',Quantity:2,InvoiceDate:'2026-01-05 10:15:00',UnitPrice:25.00,CustomerID:50001,Country:'United Kingdom'},
   {InvoiceNo:'INV1001',StockCode:'SKU102',Description:'MECHANICAL KEYBOARD',Quantity:1,InvoiceDate:'2026-01-05 10:15:00',UnitPrice:75.00,CustomerID:50001,Country:'United Kingdom'},
   {InvoiceNo:'INV1002',StockCode:'SKU103',Description:'USB-C HUB ADAPTER',Quantity:3,InvoiceDate:'2026-01-12 14:30:00',UnitPrice:30.00,CustomerID:50002,Country:'Germany'},
   {InvoiceNo:'INV1003',StockCode:'SKU101',Description:'WIRELESS MOUSE',Quantity:1,InvoiceDate:'2026-02-01 09:45:00',UnitPrice:25.00,CustomerID:50002,Country:'Germany'},
   {InvoiceNo:'INV1004',StockCode:'SKU104',Description:'LAPTOP STAND ALUMINUM',Quantity:2,InvoiceDate:'2026-02-14 16:20:00',UnitPrice:45.00,CustomerID:50003,Country:'France'},
   {InvoiceNo:'INV1005',StockCode:'SKU105',Description:'DESK MAT LEATHER',Quantity:4,InvoiceDate:'2026-02-18 11:05:00',UnitPrice:18.00,CustomerID:50001,Country:'United Kingdom'}
 ]);
 case 'reset-dataset':
   await resetDataset();
   studioState.id='16128';studioState.generated=false;
   if(dialog.open)dialog.close();
   shell();await render();
   return toast('Restored default UCI dataset');
 case 'copy-profile':return copyProfile();
 case 'clear-buyers':Object.assign(people,{sku:'',buyers:null,page:0});return render();
 case 'status':return modal('Connection status',stats([['Backend',connection.online?'FastAPI '+connection.version:'Offline'],['Data source',connection.source],['Last ping',connection.latency==null?'Unavailable':connection.latency+' ms']])+'<a class="btn" href="#system" data-action="close">API &amp; system</a>');
 default:workspace.overviewAction(d.action);
 }
 }catch(error){toast(error.message)}
});
for(const event of ['pointerover','focusin','pointerout','focusout'])main.addEventListener(event,e=>{
 const point=e.target.closest('[data-tip]');if(point){const out=main.querySelector('.chart-tip');out.textContent=event==='pointerout'||event==='focusout'?'':point.dataset.tip}
});
workspace.init();
wireMonthExplorer();await health();route();
