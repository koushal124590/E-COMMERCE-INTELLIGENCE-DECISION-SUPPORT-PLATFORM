import {snapshot,connection,benchmarks,apiOrigin} from './data.js';
import {icon,heading,panelHead,select,esc,num,gbp,month,modal,csv,button} from './ui.js';
import {monthExplorer} from './month-explorer.js';

const filters={period:'historical',segment:'All segments',series:'revenue'};

const navItems = [
  ['overview','Overview'], ['reports','Reports'], ['customers','Customers'], ['catalog','Product catalog'],
  ['studio','Recommendations'], ['benchmarks','Model benchmarks'], ['system','System & data']
];
const periodNames={all:'All time',historical:'Historical period',evaluation:'Evaluation period'};
const palette=['#3f69a1','#d58a47','#8074a8','#589795','#929aaa'];
const segmentOrder=['VIP Champion','Loyal Customer','Regular Shopper','At-Risk / Lapsed','New in evaluation'];
let selectedOverview=null, reportRows=[];
function navigation(active){
  const links=navItems.map(([key,label])=>`<a href="#${key}" data-nav="${key}" ${active===key?'aria-current="page"':''}>${icon(key,17)}<span>${esc(label)}</span></a>`);
  return `${links.slice(0,2).join('')}<button class="nav-more" data-action="workspace-menu" aria-expanded="false" aria-controls="other-views">${icon('menu',16)} Sections</button><div id="other-views">${links.slice(2).join('')}</div>`;
}
function topbar(active) {
  const label=navItems.find(([key])=>key===active)?.[1];
  const theme=document.documentElement.dataset.theme;
  return `<span class="current-view">${esc(label)}</span>
    <div class="global-wrap"><label class="global-search">${icon('search',16)}<input id="global" role="combobox" aria-controls="suggestions" aria-expanded="false" aria-autocomplete="list" placeholder="Find a customer or product" autocomplete="off" aria-label="Search customers and products"><kbd>/</kbd></label><div class="suggestions" role="listbox" id="suggestions" hidden></div></div>
    <div class="theme-control segmented" role="group" aria-label="Colour theme">${['light','dark'].map(t=>`<button data-theme-choice="${t}" aria-pressed="${t===theme}">${t==='light'?'Light':'Dark'}</button>`).join('')}</div>`;
}
function setTheme(name){
  document.documentElement.dataset.theme=name;
  document.querySelectorAll('[data-theme-choice]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.themeChoice===name)));
  try{localStorage.setItem('ecomiq-simple-theme',name)}catch{}
}
function openMenu(open){
  document.body.classList.toggle('mobile-open',open);
  document.querySelector('.nav-more')?.setAttribute('aria-expanded',String(open));
}
function table(headers,body,css=''){
  return `<div class="scroll-table"><table class="${css}"><thead><tr>${headers.map(h=>`<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
}
function share(value,total){
  const pct=total?100*value/total:0;
  return pct>0&&pct<0.1?'&lt;0.1%':num(pct,1)+'%';
}
function pie(items,label,measure,format){
  const total=items.reduce((s,item)=>s+item.value,0);
  if(!total)return '<p class="empty">No sales in this selection.</p>';
  let angle=-Math.PI/2;
  const point=(a,r)=>[80+r*Math.cos(a),80+r*Math.sin(a)].join(',');
  const wedges=items.map(({name,value,color})=>{
    const arc=value/total,end=angle+arc*2*Math.PI,fill=palette[color];
    const shape=items.length===1?`<circle cx="80" cy="80" r="76" fill="${fill}"/>`:
      `<path d="M80,80 L${point(angle,76)} A76,76 0 ${arc>.5?1:0} 1 ${point(end,76)}Z" fill="${fill}" stroke="var(--surface)" stroke-width="1.8"><title>${esc(name)} · ${share(value,total)}</title></path>`;
    const mid=(angle+end)/2, r=items.length===1?0:48;
    angle=end;
    return shape+(arc>=.15?`<text x="${80+r*Math.cos(mid)}" y="${80+r*Math.sin(mid)}" text-anchor="middle" dominant-baseline="central">${num(100*arc,0)}%</text>`:'');
  }).join('');
  const rows=items.map(({name,value,color})=>`<tr><th scope="row"><span class="swatch" style="background:${palette[color]}"></span>${esc(name)}</th><td>${format(value)}</td><td>${share(value,total)}</td></tr>`).join('');
  return `<div class="pie-content"><svg viewBox="0 0 160 160" role="img" aria-label="${esc(measure)} by ${esc(label.toLowerCase())}. Values are listed in the table.">${wedges}</svg>${table([label,measure,'Share'],rows,'pie-legend')}</div>`;
}
function metrics(items){
  return `<dl class="work-metrics">${items.map(([label,value])=>`<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`;
}
function range(data){
  const months=data.monthly;
  return months.length?month(months[0].month,true)+' – '+month(months.at(-1).month,true):'No transactions in this selection';
}
function nameOfDataset(){
  return connection.online?connection.datasetName.replace(/\s*\(Default\)$/i,''):'Online Retail II · saved data';
}
function marketName(country){return country==='EIRE'?'Ireland':country}
async function overview(){
  const data=await snapshot('overview');
  const custom=connection.datasetMode==='custom';
  const periods=custom?[['all','Uploaded period']]:Object.keys(periodNames).filter(key=>data[key]).map(key=>[key,periodNames[key]]);
  if(!periods.some(([key])=>key===filters.period)) filters.period=periods[0][0];
  const groups=Object.keys(data[filters.period]);
  if(!groups.includes(filters.segment)) filters.segment='All segments';
  const d=data[filters.period][filters.segment], series=filters.series;
  selectedOverview=d;
  const countries=d.countries.filter(c=>c.revenue>0).slice().sort((a,b)=>b.revenue-a.revenue);
  const markets=countries.slice(0,countries.length>4?3:4).map((c,i)=>({name:marketName(c.Country),value:c.revenue,color:i}));
  if(countries.length>4)markets.push({name:'Other markets',value:countries.slice(3).reduce((s,c)=>s+c.revenue,0),color:4});
  const segments=Object.entries(d.segments).filter(([,v])=>v>0).sort((a,b)=>b[1]-a[1]).map(([name,value],i)=>({name,value,color:segmentOrder.includes(name)?segmentOrder.indexOf(name):i%palette.length}));
  const periodControl=select('period','Reporting period',periods,filters.period,'calendar');
  const segmentControl=select('segment','Customer segment',groups,filters.segment);
  const trendControls=`<div class="segmented" role="group" aria-label="Monthly chart measure">${['revenue','orders'].map(key=>`<button data-series="${key}" aria-pressed="${series===key}">${key==='revenue'?'Revenue':'Orders'}</button>`).join('')}</div>`;
  const monthlyRows=d.monthly.map(m=>`<tr><td>${month(m.month,true)}</td><td>${gbp(m.revenue)}</td><td>${num(m.orders)}</td><td>${num(m.buyers)}</td></tr>`).join('');
  return heading('Sales overview',range(d),`<a class="btn" href="#reports">${icon('reports',15)}View reports</a>`)+
    `<div class="filter-strip"><div class="filter-control"><span>Period</span>${periodControl}</div><div class="filter-control"><span>Customer segment</span>${segmentControl}</div><small class="dataset-note">${esc(nameOfDataset())}</small></div>`+
    metrics([['Total revenue',gbp(d.revenue,0)],['Orders',num(d.orders)],['Active customers',num(d.customers)],['Revenue per order',d.orders?gbp(d.revenue/d.orders):'—']])+
    `<div class="overview-grid"><section class="panel trend-panel">${panelHead('Sales over time',series==='revenue'?'Monthly revenue in GBP':'Monthly order count',trendControls)}${monthExplorer(d.monthly,series)}
      ${d.monthly.length?`<details class="detail-table"><summary>Monthly figures</summary>${table(['Month','Revenue','Orders','Customers'],monthlyRows,'financial')}</details>`:''}</section>
    <section class="panel market-panel">${panelHead('Revenue by market','Share of revenue')}${pie(markets,'Market','Revenue',v=>gbp(v,0))}
    ${countries.length?`<div class="panel-foot"><button class="report-link" data-action="markets">View all ${num(countries.length)} markets ${icon('right',13)}</button></div>`:''}</section>
    <section class="panel">${panelHead('Customer segments','Customers who placed an order')}${pie(segments,'Segment','Customers',v=>num(v))}<div class="panel-foot"><a class="report-link" href="#customers">Open customer directory ${icon('right',13)}</a></div></section>
    <section class="panel">${panelHead('Returns & cancellations','Transactions in the selected period')}<dl class="reading-list">${[['Cancelled invoices',num(d.cancel_orders)],['Cancelled line items',num(d.cancel_lines)],['Share of cancelled line items',num(d.return_rate,2)+'%']].map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl><div class="panel-foot">${button('Export overview CSV','export-overview','download')}</div></section></div>`;
}
function overviewAction(action){
  const d=selectedOverview;
  if(!d)return;
  if(action==='markets')modal('Revenue by market',table(['Market','Revenue','Share','Revenue per order'],d.countries.map(c=>`<tr><td>${esc(marketName(c.Country))}</td><td>${gbp(c.revenue)}</td><td>${share(c.revenue,d.revenue)}</td><td>${c.orders?gbp(c.revenue/c.orders):'—'}</td></tr>`).join(''),'financial'));
  if(action==='export-overview')csv('ecomiq-sales-overview',[{period:filters.period,segment:filters.segment,revenue_gbp:d.revenue,orders:d.orders,customers:d.customers,revenue_per_order_gbp:d.orders?+(d.revenue/d.orders).toFixed(2):'',cancelled_invoices:d.cancel_orders,cancelled_lines:d.cancel_lines,cancelled_line_pct:d.return_rate}]);
}
const reportFiles={pdf:'EcomIQ_Executive_Report.pdf',html:'EcomIQ_Management_Report.html'};
const reportUrls=new Map();
async function reportUrl(type){
  if(location.protocol!=='file:')return (connection.online?apiOrigin+'/reports/':'reports/')+reportFiles[type]+(connection.uploadedAt?'?v='+encodeURIComponent(connection.uploadedAt):'');
  if(!reportUrls.has(type)){
    const data=document.getElementById('report-'+type);
    if(!data)return 'http://127.0.0.1:8000/reports/'+reportFiles[type];
    const bytes=Uint8Array.from(atob(data.textContent),c=>c.charCodeAt(0));
    const buffer=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    reportUrls.set(type,URL.createObjectURL(new Blob([buffer],{type:type==='pdf'?'application/pdf':'text/html;charset=utf-8'})));
  }
  return reportUrls.get(type);
}
async function reports(){
  const [data,products,models,pdf,html]=await Promise.all([snapshot('overview'),snapshot('products'),benchmarks(),reportUrl('pdf'),reportUrl('html')]);
  const period=connection.datasetMode==='custom'?data.all:data.historical;
  const total=period['All segments'],scope=range(total);
  reportRows=Object.entries(period).filter(([k,v])=>k!=='All segments'&&v.customers>0).map(([segment,v])=>({segment,customers:v.customers,share_pct:total.customers?+(v.customers*100/total.customers).toFixed(2):0,revenue_gbp:v.revenue,orders:v.orders,revenue_per_order_gbp:v.orders?+(v.revenue/v.orders).toFixed(2):0})).sort((a,b)=>b.revenue_gbp-a.revenue_gbp);
  const summary=reportRows.map(r=>`<tr><td>${esc(r.segment)}</td><td>${num(r.customers)}</td><td>${num(r.share_pct,1)}%</td><td>${num(r.orders)}</td><td>${gbp(r.revenue_gbp,0)}</td><td>${gbp(r.revenue_per_order_gbp)}</td></tr>`).join('');
  const productRows=[...products].sort((a,b)=>b.total_revenue_gbp-a.total_revenue_gbp).slice(0,8).map(p=>`<tr><td><button class="code" data-sku="${esc(p.stock_code)}">${esc(p.stock_code)}</button></td><td>${esc(p.description)}</td><td>${num(p.total_orders)}</td><td>${gbp(p.total_revenue_gbp,0)}</td></tr>`).join('');
  const modelRows=models.map(m=>`<tr><td>${esc(m.model)}</td><td>${num(m.hits)} / ${num(m.total_customers)}</td><td>${num(m.hit_rate_at_5_pct,2)}%</td><td>${num(m.improvement_vs_level1_pct,2)}%</td></tr>`).join('');
  const downloads=[
    ['Executive report','Printable management summary','PDF',`<a class="btn" download="${reportFiles.pdf}" href="${esc(pdf)}">${icon('download',14)}Download PDF</a>`],
    ['Interactive BI report','Six charts covering sales, customers, products and models','HTML',`<a class="btn" href="${esc(html)}" target="_blank" rel="noopener">Open report ${icon('external',13)}</a>`],
    ['Customer segment summary',scope,'CSV',button('Export CSV','export-report','download')]
  ];
  return heading('Reports',nameOfDataset())+
    `<section class="panel report-library">${panelHead('Report library','')}<div class="download-list">${downloads.map(([title,detail,format,action])=>`<div class="download-row"><span class="file-icon">${icon('reports',21)}</span><div><h3>${title}</h3><p>${esc(detail)}</p></div><span class="file-type">${format}</span>${action}</div>`).join('')}</div>
    <details class="report-preview"><summary>Preview interactive report</summary><div data-report-preview="${esc(html)}"></div></details></section>
    <div class="summary-title"><h2>Executive summary</h2><p>${esc(scope)} · ${num(products.length)} products</p></div>`+
    metrics([['Revenue',gbp(total.revenue,0)],['Orders',num(total.orders)],['Customers',num(total.customers)],['Revenue per order',total.orders?gbp(total.revenue/total.orders):'—']])+
    `<section class="panel report-section">${panelHead('Customer segment performance','')}${table(['Segment','Customers','Share','Orders','Revenue','Revenue / order'],summary,'financial')}</section>
    <section class="panel report-section">${panelHead('Top products by revenue',scope)}${table(['Stock code','Product','Orders','Revenue'],productRows,'products-report')}</section>
    <section class="panel report-section">${panelHead('Model evaluation','Online Retail II evaluation cohort',`<a class="report-link" href="#benchmarks">Benchmarks ${icon('right',13)}</a>`)}${modelRows?table(['Model','Hits / customers','Hit rate at 5','Lift vs. popularity'],modelRows,'financial'):'<p class="inner">No evaluation results available.</p>'}</section>`;
}
function exportReport(){csv('ecomiq-customer-segment-summary',reportRows)}
function init(){
  document.addEventListener('click',e=>{
    if(e.target.closest('.skip')){
      e.preventDefault();
      document.getElementById('main').focus();
    }
    const theme=e.target.closest('[data-theme-choice]');
    if(theme)setTheme(theme.dataset.themeChoice);
    if(e.target.closest('[data-action="workspace-menu"]'))openMenu(!document.body.classList.contains('mobile-open'));
  });
  document.addEventListener('keydown',e=>{if(e.key==='Escape')openMenu(false)});
  document.addEventListener('toggle',e=>{
    if(!e.target.matches('details.report-preview[open]'))return;
    const host=e.target.querySelector('[data-report-preview]');
    if(!host.firstChild){
      const frame=document.createElement('iframe');
      frame.title='Interactive management report';
      frame.className='report-frame';frame.src=host.dataset.reportPreview;host.append(frame);
    }
  },true);
}

export {filters,navigation,topbar,overview,overviewAction,reports,exportReport,init};
