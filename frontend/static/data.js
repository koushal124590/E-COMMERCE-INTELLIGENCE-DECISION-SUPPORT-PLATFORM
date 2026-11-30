import {modelNames} from './ui.js';
const files = new Map();
export function clearSnapshots(){ files.clear(); }
export function snapshot(name,{baseline=false}={}){
  const isCustomLive = !baseline && connection.online && connection.datasetMode==='custom' && !['decision_tree','logistic_regression','popularity'].includes(name);
  const cacheKey = isCustomLive ? 'live:'+name : name;
  const url = isCustomLive ? apiOrigin+'/api/live/snapshot/'+encodeURIComponent(name) : 'data/'+name+'.json';
  if(!files.has(cacheKey)) files.set(cacheKey,fetch(url,{cache:'no-cache'}).then(response=>{
    if(!response.ok) throw Error('Could not load the saved '+name+' data.');
    return response.json();
  }).catch(error=>{files.delete(cacheKey);throw error}));
  return files.get(cacheKey);
}
export const apiOrigin = location.port==='8000' || location.pathname.startsWith('/dashboard/') ? location.origin : 'http://localhost:8000';
export const connection={online:false,latency:null,version:'',source:'Project snapshot',checked:null,workspaceId:'default',datasetMode:'default',datasetName:'UCI Online Retail II (Default)',mlActivated:true,activeEngine:'decision_tree',uploadedAt:null};
async function request(path){
  const response=await fetch(apiOrigin+'/api/'+path,{signal:AbortSignal.timeout(6500),cache:'no-store'});
  if(!response.ok){const e=Error(response.status===404?'Customer not found.':'API request failed ('+response.status+').');e.status=response.status;throw e}
  return response.json();
}
export async function health(){
  const start=performance.now();
  if(location.protocol==='https:'&&!['localhost','127.0.0.1'].includes(location.hostname)&&apiOrigin.startsWith('http://localhost')){
    connection.online=false;connection.latency=null;connection.checked=new Date();connection.source='Project snapshot';return;
  }
  try{
    const h=await request('health');
    connection.online=h.status==='healthy';
    connection.version=h.version;
    connection.workspaceId=h.workspace_id||'default';
    connection.datasetMode=h.dataset_mode||'default';
    connection.datasetName=h.dataset_name||'UCI Online Retail II (Default)';
    connection.mlActivated=h.ml_activated!==false;
    connection.activeEngine=h.active_engine||'decision_tree';
    connection.uploadedAt=h.uploaded_at||null;
    connection.latency=Math.round(performance.now()-start);
  }
  catch{connection.online=false;connection.latency=null}
  connection.checked=new Date();if(!connection.online)connection.source='Project snapshot';
}
export async function api(path,fallback){
  if(connection.online){
    try{return await request(path)}
    catch(e){
      if(e.status===404)return null;
      if(document.body.dataset.edition==='workspace'&&connection.datasetMode==='default'&&(!e.status||e.status>=500)){
        connection.source='Project snapshot';
        return fallback();
      }
      throw Error(e.message+' Refresh the connection to retry.');
    }
  }
  return fallback();
}
export async function kpis(){
  const k=await api('kpis',()=>null);
  if(k)connection.source=k.data_source;
  return k;
}
export async function profile(id){return api('customers/'+encodeURIComponent(id),async()=>(await snapshot('customers')).find(c=>c.customer_id===Number(id))||null)}
export async function search(q,limit){
  const literal=q.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const result=await api('products/search?query='+encodeURIComponent(literal)+'&limit='+limit,async()=>{
    const term=q.toLowerCase();let products=await snapshot('products');
    products=term?products.filter(p=>p.description.toLowerCase().includes(term)||p.stock_code.toLowerCase().includes(term)):[...products].sort((a,b)=>b.total_orders-a.total_orders);
    return {results:products.slice(0,limit)};
  });
  return result.results;
}
export async function popular(){return (await api('products/popular',async()=>({products:(await snapshot('reference')).popular}))).products}
export async function benchmarks(){return (await api('models/benchmarks',async()=>({models:(await snapshot('reference')).models}))).models}
export async function benchmarkReport(){
  return api('models/benchmarks',async()=>({
    dataset_name:'UCI Online Retail II',
    evaluation_cohort:'781 Test Customers (Jun-Dec 2011)',
    ml_activated:true,
    active_engine:'decision_tree',
    activation_reason:'Precomputed benchmark metrics from saved snapshot.',
    models:(await snapshot('reference')).models,
    statistical_tests:[]
  }));
}
export async function productDetail(sku){
  if(connection.online && connection.datasetMode==='custom'){
    return request('live/sku/'+encodeURIComponent(sku));
  }
  const key=new TextEncoder().encode(sku).reduce((a,b)=>a+b,0)%32;
  return (await snapshot('sku-'+key))[sku];
}
async function savedRecs(id,model){
  const [models,reference,products,customers]=await Promise.all([snapshot(model),snapshot('reference'),snapshot('products'),snapshot('customers')]);
  const saved=models[id], customer=customers.find(c=>c.customer_id===Number(id));
  return {customer_id:id,model_requested:model,model_used:saved?modelNames[model]:'Popularity Baseline (Cold-start Fallback)',is_cold_start_fallback:!saved,
    country:customer?.country, data_source:'Project snapshot',recommendations:(saved||reference.popular).map(r=>{
      const p=products.find(p=>p.stock_code===r.stock_code);
      return {...r,description:p?.description||r.description,avg_unit_price:p?.avg_unit_price_gbp,popularity_score:p?.popularity_score};
    })};
}
export async function recs(id,model){
  const result=await api('recommendations/'+encodeURIComponent(id)+'?model='+model,()=>savedRecs(id,model));
  return model==='popularity'&&!/popular/i.test(result.model_used)?savedRecs(id,model):result;
}
async function postJson(path,options,fallbackError){
  let response;
  try{
    response=await fetch(apiOrigin+'/api/'+path,{method:'POST',...options});
  }catch{
    throw Error('Cannot reach the EcomIQ FastAPI backend at '+apiOrigin+'. Make sure the Python server is running.');
  }
  const raw=await response.text();
  let payload={};
  if(raw){
    if(/<(!doctype|html)/i.test(raw)){
      payload={detail:'Server error (HTTP '+response.status+'): the backend restarted or exceeded memory/time while processing this file.'};
    }else{
      try{payload=JSON.parse(raw)}catch{payload={detail:raw.slice(0,220)}}
    }
  }
  if(!response.ok) throw Error(payload.detail||fallbackError+' ('+response.status+').');
  clearSnapshots();
  await health();
  return payload;
}
export async function uploadDataset(file,businessName=''){
  const form=new FormData();
  form.append('file',file);
  if(businessName.trim()) form.append('business_name',businessName.trim());
  return postJson('dataset/upload',{body:form},'Dataset upload failed');
}
export async function listWorkspaces(){
  const res = await api('workspaces',async()=>({active_workspace:'default',workspaces:[]}));
  return res || {active_workspace:'default',workspaces:[]};
}
export async function selectWorkspace(workspaceId){
  return postJson('workspaces/select/'+encodeURIComponent(workspaceId),{},'Failed to switch workspace');
}
export async function resetDataset(){
  return postJson('dataset/reset',{},'Failed to reset dataset');
}
