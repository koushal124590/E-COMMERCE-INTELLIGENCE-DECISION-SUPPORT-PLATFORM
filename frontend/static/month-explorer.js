import {esc,num,gbp,compact,month,icon} from './ui.js';
let rows=[],metric='revenue',selectedMonth='';
function formatted(value) { return metric==='revenue'?gbp(value,0):num(value); }
function selectMonth(i,focus=false) {
  const root=document.querySelector('.month-explorer');
  if (!root || !rows[i]) return;
  const row=rows[i];selectedMonth=row.month;
  const buttons=[...root.querySelectorAll('[data-month]')];
  buttons.forEach((button,n)=>{
    button.setAttribute('aria-pressed',String(n===i));button.tabIndex=n===i?0:-1;
  });
  root.querySelector('.month-detail').textContent=month(row.month,true);
  root.querySelector('.month-value').textContent=formatted(row[metric]);
  root.querySelector('.month-buyers').textContent=num(row.buyers)+' buyers';
  root.querySelector('[data-month-step="-1"]').disabled=i===0;
  root.querySelector('[data-month-step="1"]').disabled=i===rows.length-1;
  if(focus)buttons[i].focus({preventScroll:true});
}
export function wireMonthExplorer(){
  document.addEventListener('click',event=>{
    const bar=event.target.closest('[data-month]'),step=event.target.closest('[data-month-step]');
    if(bar)selectMonth(+bar.dataset.month);
    if(step)selectMonth(rows.findIndex(row=>row.month===selectedMonth)+Number(step.dataset.monthStep));
  });
  document.addEventListener('keydown',event=>{
    const bar=event.target.closest('[data-month]');
    if(!bar)return;
    const current=+bar.dataset.month;
    const next={ArrowLeft:current-1,ArrowRight:current+1,Home:0,End:rows.length-1}[event.key];
    if(next!==undefined){event.preventDefault();selectMonth(Math.max(0,Math.min(rows.length-1,next)),true)}
  });
}
export function monthExplorer(data,series) {
  rows=data;metric=series;
  if(!rows.length)return '<p class="empty">No transactions in this period.</p>';
  let index=rows.findIndex(row=>row.month===selectedMonth);
  if(index<0)index=rows.reduce((best,row,n)=>row[metric]>rows[best][metric]?n:best,0);
  const current=rows[index];selectedMonth=current.month;
  const highest=Math.max(...rows.map(row=>row[metric]),1);
  const unit=10**Math.floor(Math.log10(highest/4));
  const step=Math.ceil(highest/4/unit)*unit;
  const formatTick=v=>(series==='revenue'?'£':'')+compact(v);
  const bars=rows.map((row,i)=>{
    const name=month(row.month,true)+' · '+formatted(row[metric]);
    return `<button data-month="${i}" title="${esc(name)}" aria-label="${esc(name)}" aria-pressed="${i===index}" tabindex="${i===index?0:-1}" style="--height:${row[metric]/(step*4)*100}%"><i></i></button>`;
  }).join('');
  const dates=rows.filter((r,i)=>i===0||i===Math.floor((rows.length-1)/2)||i===rows.length-1);
  return `<div class="month-explorer"><div class="plot-row"><div class="y-labels">${[4,3,2,1,0].map(t=>'<span>'+formatTick(t*step)+'</span>').join('')}</div>
    <div class="columns" role="group" aria-label="Monthly ${series}. Select a bar or use the arrow keys.">${bars}</div></div>
    <div class="x-labels">${dates.map(d=>'<span>'+month(d.month)+'</span>').join('')}</div>
    <div class="month-control"><div class="arrows"><button data-month-step="-1" aria-label="Previous month" ${index===0?'disabled':''}>${icon('right',14)}</button><button data-month-step="1" aria-label="Next month" ${index===rows.length-1?'disabled':''}>${icon('right',14)}</button></div>
    <output aria-live="polite"><span class="month-detail">${month(current.month,true)}</span><b class="month-value">${formatted(current[metric])}</b><small class="month-buyers">${num(current.buyers)} buyers</small></output></div></div>`;
}
