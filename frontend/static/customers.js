import {snapshot,profile} from './data.js';
import {button,esc,num,gbp,panelHead,heading,select,stats,icon,copy,modal,segments} from './ui.js';
export const people={query:'',country:'All countries',segment:'All segments',sort:'spend',page:0,id:'',sku:'',buyers:null};
let selected;
function ring(name,value,pct){
 return `<div class="rfm"><div class="rfm-ring" style="--p:${Math.min(100,Math.max(1,pct))}%"><b>${esc(value)}</b></div><small>${name}</small></div>`;
}
function profileCard(c,local){
 const strategy=c.recency_days>180?'Offer a reactivation incentive based on past purchases.':c.total_spending_gbp>=2000?'Prioritize early access to releases and replenish frequent purchases.':'Recommend complementary products from previous baskets.';
 const r=c.recency_days,f=c.total_orders;
 return `<section class="panel profile-card"><div class="row space"><div class="row"><span class="profile-icon">${icon('customers',25)}</span><div><h2>Customer ${esc(c.customer_id)}</h2><small>${esc(c.country)} · Historical profile</small></div></div><span class="badge violet">${esc(c.segment.split(' (')[0])}</span></div>
 <div class="rfms">${ring('Recency',r+'d',100*Math.exp(-r/180))}${ring('Frequency',num(f),f/12*100)}${ring('Spend percentile',local?local.percentile+'%':'—',local?.percentile??0)}</div>
 ${stats([['Lifetime spend',gbp(c.total_spending_gbp)],['Average basket',gbp(c.avg_order_value_gbp)],['Units purchased',num(c.total_quantity_items)],['Unique products',num(c.unique_products_bought)],['Tenure',num(c.tenure_days)+' days'],['First purchase',c.first_purchase_date.slice(0,10)],['Last purchase',c.last_purchase_date.slice(0,10)]])}
 <div class="actions"><button class="btn primary" data-pick="${c.customer_id}">${icon('studio',15)}View AI recommendations</button>${button('Copy summary','copy-profile','copy')}</div><details><summary>Churn risk strategy</summary><p>${strategy}</p></details></section>`;
}
export async function customerView(){
 const all=await snapshot('customers'),s=people;
 const id=s.id,customer=id?await profile(id):null;
 if(id!==s.id)return '';
 selected=customer;
 const order={spend:(a,b)=>b.total_spending_gbp-a.total_spending_gbp,orders:(a,b)=>b.total_orders-a.total_orders,recent:(a,b)=>a.recency_days-b.recency_days};
 const filtered=all.filter(c=>String(c.customer_id).includes(s.query)&&(s.country==='All countries'||s.country===c.country)&&(s.segment==='All segments'||s.segment===c.segment)&&(!s.buyers||s.buyers.has(c.customer_id))).sort(order[s.sort]);
 s.page=Math.max(0,Math.min(s.page,Math.ceil(filtered.length/15)-1));
 return heading('Customers','Purchase history and loyalty by account.')+
 (id?(customer?profileCard(customer,all.find(c=>c.customer_id===+id)):'<div class="panel empty">Customer '+esc(id)+' was not found in historical records.</div>'):'')+
 `<section class="panel">${panelHead('Customer directory',num(filtered.length)+' matching accounts · Historical snapshot',s.sku?button('Clear SKU '+s.sku,'clear-buyers','x'):'')}
 <div class="toolbar"><label class="search-field">${icon('search',16)}<input id="people-query" placeholder="Search customer ID" aria-label="Search customer ID" value="${esc(s.query)}" inputmode="numeric"></label>
 ${select('people-country','Country',['All countries',...new Set(all.map(c=>c.country).sort())],s.country)}
 ${select('people-segment','RFM segment',['All segments',...segments.slice(0,4)],s.segment)}
 ${select('people-sort','Sort customers',[['spend','Highest spend'],['orders','Most orders'],['recent','Most recent']],s.sort)}</div>
 <div class="scroll-table"><table><thead><tr><th>Customer ID</th><th>Country</th><th>Segment</th><th>Total spend</th><th>Orders</th><th>Recency</th></tr></thead><tbody>${filtered.slice(s.page*15,s.page*15+15).map(c=>`<tr><td><button class="code" data-customer="${c.customer_id}">#${c.customer_id}</button></td><td>${esc(c.country)}</td><td>${esc(c.segment)}</td><td>${gbp(c.total_spending_gbp)}</td><td>${num(c.total_orders)}</td><td>${c.recency_days} days</td></tr>`).join('')}</tbody></table></div>
 ${!filtered.length?'<p class="empty">No matching accounts.</p>':''}${pager('people',s.page,filtered.length,15)}</section>`;
}
export function pager(name,page,count,size){return `<div class="pager"><small>${count?num(page*size+1)+'–'+num(Math.min((page+1)*size,count))+' of '+num(count):'0 results'}</small><div><button data-page="${name}" data-step="-1" ${page===0?'disabled':''}>Previous</button><button data-page="${name}" data-step="1" ${(page+1)*size>=count?'disabled':''}>Next</button></div></div>`}
export function copyProfile(){if(selected)copy(Object.entries(selected).map(([k,v])=>k.replaceAll('_',' ')+': '+v).join('\n'))}
