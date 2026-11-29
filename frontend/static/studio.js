import {recs,profile,snapshot,productDetail,connection} from './data.js';
import {heading,panelHead,icon,esc,num,gbp,button,modelNames,keyline,stats,modal,csv} from './ui.js';
export const studioState={id:'16128',model:'decision_tree',compare:false,generated:false};
let results=[];
const defaultChips=['16128','12808','12924','12347','99999'];
function list(result,other){
  const baseline=/popular/i.test(result.model_used),cold=result.is_cold_start_fallback;
  return `<section class="panel rec-list">${panelHead(result.model_used,'Customer '+result.customer_id+' · '+result.data_source)}
    ${result.recommendations.map(r=>`<article class="rec"><div class="rank">${String(r.rank).padStart(2,'0')}</div><div class="rec-body">
    <div class="row space"><button class="code" data-copy="${esc(r.stock_code)}" title="Copy stock code">${esc(r.stock_code)} ${icon('copy',12)}</button><b>${gbp(r.avg_unit_price)}</b></div>
    <h3>${esc(r.description)}</h3><div class="rec-badges"><span class="badge ${cold?'amber':r.bought_in_evaluation?'green':'blue'}">${cold?'Cold-start fallback':r.bought_in_evaluation?'Verified purchase':'Discovery item'}</span>
    ${other&&!other.recommendations.some(p=>p.stock_code===r.stock_code)?'<span class="badge violet">Unique to model</span>':''}</div>
    <div class="row space"><small>${baseline?'Catalog popularity':'Purchase probability'}</small><b>${baseline?num(r.popularity_score,1)+' / 100':num(r.purchase_probability*100,1)+'%'}</b></div>
    <div class="meter"><i style="width:${Math.max(0,Math.min(100,baseline?r.popularity_score:r.purchase_probability*100))}%"></i></div>
    <div class="row space"><button class="text-btn" data-explain="${esc(result.model_requested)}" data-item="${esc(r.stock_code)}">Why this item?</button><button class="text-btn" data-sku="${esc(r.stock_code)}">Inspect SKU ${icon('right',12)}</button></div></div></article>`).join('')||'<p class="empty">No recommendations returned.</p>'}</section>`;
}
export async function studio(){
  const customers=await snapshot('customers');
  const chips=connection.datasetMode==='custom'?[...customers.slice(0,4).map(c=>String(c.customer_id)),'99999']:defaultChips;
  if(connection.datasetMode==='custom'&&!customers.some(c=>String(c.customer_id)===studioState.id)&&customers.length){
    studioState.id=String(customers[0].customer_id);
  }
  const {id,model,compare,generated}=studioState;
  const models=compare?['decision_tree','popularity']:[model];
  let batch=[],person=null;
  if(generated){
    [batch,person]=await Promise.all([Promise.all(models.map(m=>recs(id,m))),profile(id)]);
  }
  // Ignore a completed request after a different customer or model was selected.
  if(id!==studioState.id||model!==studioState.model||compare!==studioState.compare)return '';
  results=batch;
  return heading('Recommendations','Choose a customer to see their top five products.',generated?button('Export CSV','export-recs','download'):'')+
  `<section class="panel form-panel"><form id="rec-form"><div class="input-line"><label>Customer ID<input id="rec-id" type="text" inputmode="numeric" pattern="[0-9]+" required autocomplete="off" list="customer-suggestions" value="${esc(id)}"></label>
  <datalist id="customer-suggestions">${customers.map(c=>'<option value="'+c.customer_id+'">').join('')}</datalist>
  <label>Recommendation model<select id="studio-model" ${compare?'disabled':''}>${Object.entries(modelNames).map(([v,n])=>`<option value="${v}" ${v===(compare?'decision_tree':model)?'selected':''}>${n}</option>`).join('')}</select></label>
  <button class="btn primary" type="submit">${icon('studio',16)}Generate recommendations</button></div></form>
  <div class="quick"><small>Quick pick</small>${chips.map(c=>`<button title="${esc(customers.find(x=>x.customer_id===+c)?.segment||'New customer')}" data-pick="${c}" class="chip ${c===id?'chosen':''}">${c}${c==='99999'?' · New':''}</button>`).join('')}</div></section>
  <div class="row space section-title"><h2>Recommendations</h2><label class="switch"><input type="checkbox" id="compare" ${compare?'checked':''}>Compare tree and baseline</label></div>
  ${generated?`<div class="panel summary"><span class="tile-icon">${icon('customers')}</span><div><h3>Customer ${esc(id)}</h3><small>${esc(person?.country||'No historical profile')} · ${esc(person?.segment||'New customer')}</small></div>${person?keyline([['Spend',gbp(person.total_spending_gbp)],['Orders',num(person.total_orders)],['Recency',person.recency_days+' days']]):''}</div>
  <div class="${compare?'two-col':'one-col'}">${batch.map((r,i)=>list(r,compare?batch[1-i]:null)).join('')}</div>`:'<div class="panel empty">'+icon('studio',32)+'<h3>Choose a customer to start</h3><p>Generate a ranked list or select a quick pick above.</p></div>'}`;
}
export async function explain(model,sku){
  const result=results.find(r=>r.model_requested===model),item=result?.recommendations.find(r=>r.stock_code===sku);
  if(!item)return;
  const [products,detail]=await Promise.all([snapshot('products'),productDetail(sku)]);
  let features=null;
  if(connection.datasetMode!=='custom'){
    const records=await snapshot(model).catch(()=>({}));
    features=records[result.customer_id]?.find(r=>r.stock_code===sku);
  }
  const prevOrders=item.previous_orders??features?.previous_orders??(detail?.buyers?.includes(+result.customer_id)?'Recorded':0);
  const daysSince=item.days_since??features?.days_since;
  const product=products.find(p=>p.stock_code===sku),baseline=/popular/i.test(result.model_used);
  modal('Why this product?',`<p class="modal-lead">${esc(item.description)}</p><p>${baseline?'The popularity baseline ranks products by historical order frequency.':'The ML model scores customer RFM, product popularity, and customer-product history live.'}</p>${stats([['Model',result.model_used],['Prior orders',prevOrders],['Last item purchase',daysSince!=null?daysSince+' days before cutoff':'No prior repeat'],['Catalog orders',num(product?.total_orders||0)],['Popularity score',num(item.popularity_score,1)+' / 100']])}`);
}
export function exportRecs(){csv('ecomiq-recommendations',results.flatMap(r=>r.recommendations.map(p=>({customer:r.customer_id,model:r.model_used,source:r.data_source,rank:p.rank,sku:p.stock_code,product:p.description,price_gbp:p.avg_unit_price,probability:/popular/i.test(r.model_used)?'':p.purchase_probability,popularity:p.popularity_score,verified:p.bought_in_evaluation??false,cold_start:r.is_cold_start_fallback}))))}
