const paths = {
 overview:'<rect x="3" y="3" width="7" height="7" rx="1.7"/><rect x="14" y="3" width="7" height="7" rx="1.7"/><rect x="3" y="14" width="7" height="7" rx="1.7"/><rect x="14" y="14" width="7" height="7" rx="1.7"/>',
 studio:'<path d="m12 3 2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2zM20 2v4m-2-2h4"/>',
 customers:'<circle cx="9" cy="8" r="3.3"/><path d="M2.5 20v-2c0-3 2.8-5 6.5-5s6.5 2 6.5 5v2M16 5a3.5 3.5 0 0 1 0 6m2 3c2.5.7 3.5 2 3.5 5"/>',
 catalog:'<path d="m12 2 9 5v10l-9 5-9-5V7zm0 10v10M3 7l9 5 9-5M7.5 4.5l9 5v4"/>',
 benchmarks:'<path d="M3 3v17h18M7 16v-4m5 4V6m5 10V9"/>',
 reports:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
 system:'<rect x="2.5" y="4" width="19" height="16" rx="3"/><path d="m6 9 3 3-3 3m6 0h5"/>',
 search:'<circle cx="10.5" cy="10.5" r="6.6"/><path d="m16 16 5 5"/>',
 menu:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
 calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 11h18"/>',
 download:'<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
 upload:'<path d="M12 16V4m-5 5 5-5 5 5M4 17v3h16v-3"/>',
 refresh:'<path d="M20.4 10A8.5 8.5 0 0 0 5 7l-2 3m0-6v6h6m-5.4 4A8.5 8.5 0 0 0 19 17l2-3m0 6v-6h-6"/>',
 cpu:'<rect x="5" y="5" width="14" height="14" rx="3"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3"/>',
 bag:'<path d="M5 8h14l1 13H4zm3 1V7a4 4 0 0 1 8 0v2"/>',
 coins:'<path d="M6 19h13M8 19c4-5 1-7 1-11a4.6 4.6 0 0 1 9-1m-12 6h9"/>',
 globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
 pulse:'<path d="M2 13h5l3-8 4 15 3-9 2 2h3"/>',
 trend:'<path d="m3 17 6-6 4 4 8-10m-6 0h6v6"/>',
 layers:'<path d="m12 3 9 5-9 5-9-5zm-9 10 9 5 9-5m-18 5 9 5 9-5"/>',
 down:'<path d="m6 9 6 6 6-6"/>', right:'<path d="m9 6 6 6-6 6"/>', arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
 x:'<path d="m6 6 12 12M6 18 18 6"/>', shield:'<path d="m12 2 8 4v6c0 5-4 8-8 10-4-2-8-5-8-10V6zM8 12l3 3 5-6"/>',
 copy:'<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M15 8V3H3v13h5"/>', external:'<path d="M14 3h7v7m0-7L10 14M9 5H4v15h15v-5"/>',
 return:'<path d="M9 4 4 9l5 5M4 9h10a6 6 0 0 1 0 12"/>', db:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
 chart:'<path d="M3 3v17h18M6 15l4-6 4 3 6-7"/>', check:'<path d="m4 12 5 5L20 6"/>'
};
export const icon = (name, size=18) => '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">'+(paths[name]||'')+'</svg>';
export const esc = value => String(value ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const num = (v, digits=0) => Number(v).toLocaleString('en-GB',{minimumFractionDigits:digits, maximumFractionDigits:digits});
export const gbp = (v,digits=2) => '£'+num(v,digits);
export const compact = v => new Intl.NumberFormat('en-GB',{notation:'compact',maximumFractionDigits:2}).format(v);
export const month = (v,long=false) => new Date(v+'-01T12:00:00').toLocaleDateString('en-GB',{month:long?'long':'short',year:long?'numeric':'2-digit'});
export const modelNames={decision_tree:'Decision Tree',logistic_regression:'Logistic Regression',popularity:'Popularity Baseline'};
export const segments=['VIP Champion','Loyal Customer','Regular Shopper','At-Risk / Lapsed','New in evaluation'];
export const colors=['#e2e2e2','#b5b5b5','#898989','#626262','#414141'];
export function option(values,selected){return values.map(item=>{const [value,label]=Array.isArray(item)?item:[item,item];return '<option value="'+esc(value)+'" '+(value===selected?'selected':'')+'>'+esc(label)+'</option>'}).join('')}
export function button(text,action,symbol,primary=false){return '<button class="btn '+(primary?'primary':'')+'" data-action="'+action+'">'+(symbol?icon(symbol,15):'')+esc(text)+'</button>'}
export function select(id,label,opts,selected,symbol=''){return '<label class="select-wrap">'+(symbol?icon(symbol,15):'')+'<select id="'+id+'" aria-label="'+esc(label)+'">'+option(opts,selected)+'</select>'+icon('down',13)+'</label>'}
export function heading(title,description,actions=''){
  return '<header class="page-heading"><div><h1>'+esc(title)+'</h1><p>'+esc(description)+'</p></div><div class="actions">'+actions+'</div></header>';
}
export function panelHead(title,sub,control=''){return '<div class="panel-head"><div><h2>'+esc(title)+'</h2><p>'+esc(sub)+'</p></div>'+control+'</div>'}
export function stats(items){return '<dl class="stats">'+items.map(([key,value])=>'<div><dt>'+esc(key)+'</dt><dd>'+esc(value)+'</dd></div>').join('')+'</dl>'}
export function toast(message){const el=document.querySelector('#toast');el.textContent=message;el.classList.add('show');clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.classList.remove('show'),2800)}
export async function copy(value){try{await navigator.clipboard.writeText(value);toast('Copied to clipboard')}catch{toast('Clipboard unavailable in this browser')}}
export function csv(name,rows){if(!rows.length)return toast('No rows to export');const quote=v=>{let s=String(v??'');if(typeof v==='string'&&/^[=+@\-\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};const keys=Object.keys(rows[0]);const body=[keys,...rows.map(row=>keys.map(k=>row[k]))].map(row=>row.map(quote).join(',')).join('\r\n');const url=URL.createObjectURL(new Blob(['\ufeff',body],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=name+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);toast('CSV report downloaded')}
export function modal(title,content){document.querySelector('#modal').innerHTML='<div class="modal-head"><h2>'+esc(title)+'</h2><button class="icon" aria-label="Close dialog" data-action="close">'+icon('x')+'</button></div>'+content;const el=document.querySelector('#dialog');if(!el.open)el.showModal()}
export function keyline(items){return '<div class="keyline">'+items.map(([label,value])=>'<span>'+esc(label)+' <strong>'+esc(value)+'</strong></span>').join('')+'</div>'}
