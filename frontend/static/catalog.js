import {snapshot,popular,search,productDetail} from './data.js';
import {icon,esc,gbp,num,heading,panelHead,select,modal,stats,month} from './ui.js';
import {pager} from './customers.js';
export const catalog={query:'',tab:'all',sort:'total_orders',direction:-1,page:0,size:10};
export async function catalogView(){
 const s=catalog,q=s.query;
 const [all,leaders,results]=await Promise.all([snapshot('products'),popular(),search(q,50)]);
 const live=new Map(results.map(p=>[p.stock_code,p]));
 const pool=new Map(all.filter(p=>(p.stock_code+' '+p.description).toLowerCase().includes(q.toLowerCase())).map(p=>[p.stock_code,{...p,...live.get(p.stock_code)}]));
 for(const p of results)if(!pool.has(p.stock_code))pool.set(p.stock_code,p);
 let rows=[...pool.values()];
 if(s.tab==='popular')rows=rows.filter(p=>leaders.some(l=>l.stock_code===p.stock_code));
 rows.sort((a,b)=>(Number(a[s.sort])-Number(b[s.sort]))*s.direction);
 s.page=Math.max(0,Math.min(s.page,Math.ceil(rows.length/s.size)-1));
 const columns=[['total_orders','Orders'],['total_quantity_sold','Units'],['total_revenue_gbp','Revenue'],['avg_unit_price_gbp','Unit price'],['popularity_score','Popularity']];
 return heading('Product catalog','Sales, pricing, and buyers by stock code.')+
 `<div class="section-title"><h2>Historical bestsellers</h2></div><div class="leaders">${leaders.map(p=>`<button data-sku="${esc(p.stock_code)}"><span class="rank">#${p.rank}</span><small>${esc(p.stock_code)}</small><h3>${esc(p.description)}</h3><span>${num(p.historical_orders)} orders</span></button>`).join('')}</div>
 <section class="panel">${panelHead('SKU directory',num(rows.length)+' matching products',`<div class="segmented"><button data-tab="all" aria-pressed="${s.tab==='all'}">All SKUs</button><button data-tab="popular" aria-pressed="${s.tab==='popular'}">Popular</button></div>`)}
 <div class="toolbar"><label class="search-field">${icon('search',16)}<input id="catalog-query" value="${esc(q)}" placeholder="Search SKU or product name" aria-label="Search SKU or product name"></label>${select('catalog-size','Items per page',['10','25','50'].map(n=>[n,n+' per page']),String(s.size))}</div>
 <div class="scroll-table"><table><thead><tr><th>Stock code</th><th>Description</th>${columns.map(([k,label])=>`<th><button data-sort="${k}">${label} ${s.sort===k?(s.direction<0?'↓':'↑'):'↕'}</button></th>`).join('')}<th>Buyers</th></tr></thead>
 <tbody>${rows.slice(s.page*s.size,(s.page+1)*s.size).map(p=>`<tr><td><button class="code" data-sku="${esc(p.stock_code)}">${esc(p.stock_code)}</button></td><td>${esc(p.description)}</td><td>${num(p.total_orders)}</td><td>${p.total_quantity_sold==null?'—':num(p.total_quantity_sold)}</td><td>${gbp(p.total_revenue_gbp,0)}</td><td>${gbp(p.avg_unit_price_gbp)}</td><td>${num(p.popularity_score,1)}<div class="meter"><i style="width:${p.popularity_score}%"></i></div></td><td><button class="icon" aria-label="Find buyers of ${esc(p.stock_code)}" data-buyers="${esc(p.stock_code)}">${icon('customers',16)}</button></td></tr>`).join('')}</tbody></table></div>
 ${!rows.length?'<p class="empty">No matching products. Try another name or stock code.</p>':''}${pager('catalog',s.page,rows.length,s.size)}</section>`;
}
export async function inspect(sku){
 const [products,d,items]=await Promise.all([snapshot('products'),productDetail(sku),search(sku,15)]);
 const p={...products.find(p=>p.stock_code===sku),...items.find(p=>p.stock_code===sku)};
 if(!p.description){modal('SKU '+sku,'<p>No product details available.</p>');return}
 const series=Object.entries(d?.monthly||{}),peak=Math.max(...series.map(([,v])=>v),1);
 modal('SKU '+sku,`<p class="modal-lead">${esc(p.description)}</p>${stats([['Revenue',gbp(p.total_revenue_gbp)],['Orders',num(p.total_orders)],['Unit price',gbp(p.avg_unit_price_gbp)],['Average basket with item',d?gbp(d.basket):'Unavailable']])}
 <h3>Monthly item revenue</h3><div class="mini-bars">${series.map(([m,v])=>`<div tabindex="0" title="${month(m)} · ${gbp(v)}" aria-label="${month(m)} · ${gbp(v)}" style="height:${Math.max(2,100*v/peak)}%"></div>`).join('')}</div><small>${series.length?month(series[0][0])+' – '+month(series.at(-1)[0]):'No historical sales'}</small>
 <h3>Frequently bought together</h3>${d?.related.map(([code,n])=>`<div class="related"><button class="text-btn" data-sku="${esc(code)}">${esc(products.find(p=>p.stock_code===code)?.description||code)}</button><small>${num(n)} baskets</small></div>`).join('')||'<p>No shared baskets recorded.</p>'}
 <button class="btn primary" data-buyers="${esc(sku)}">${icon('customers',16)}View ${num(d?.buyers.length||0)} buyers</button>`);
}
