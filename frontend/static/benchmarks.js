import {benchmarkReport,snapshot,connection,apiOrigin,listWorkspaces,kpis} from './data.js';
import {heading,panelHead,esc,num,stats,button,icon,csv} from './ui.js';
export const bench={intervals:true,architecture:'Decision Tree'};
let report=[];

export async function benchView(){
 const [evalData,audit]=await Promise.all([benchmarkReport(),snapshot('audit')]);
 const models=evalData.models||[];
 report=models;
 const isCustom=connection.datasetMode==='custom';
 const baseline=models.find(m=>m.model.includes('Popularity')),tree=bench.architecture==='Decision Tree';
 const integrity=audit.latest_feature<'2011-06-01'&&audit.first_evaluation>='2011-06-01';
 const statTests=evalData.statistical_tests||[];

 if(isCustom){
   return heading('Model benchmarks',`Custom evaluation for ${evalData.dataset_name||connection.datasetName}`,button('Reload','refresh','refresh')+button('Download report','export-bench','download',true))+
     `<section class="panel">${panelHead('Business model activation',evalData.evaluation_cohort||'Temporal evaluation',`<span class="badge ${evalData.ml_activated?'green':'amber'}">${evalData.ml_activated?'Custom ML Activated ('+esc(evalData.active_engine)+')':'Popularity Fallback Active'}</span>`)}
       <div class="inner"><p>${esc(evalData.activation_reason||'No evaluation summary available.')}</p></div>
     </section>`+
     (models.length
       ? `<section class="panel">${panelHead('Custom dataset evaluation','Temporal holdout metrics trained strictly on this uploaded business')}
            <div class="scroll-table"><table><thead><tr><th>Model</th><th>Hits / Test</th><th>Hit-Rate@5</th><th>Precision@5</th><th>Recall</th><th>ROC-AUC</th><th>Lift vs Popularity</th></tr></thead><tbody>
            ${models.map(m=>`<tr><td>${esc(m.model)}</td><td>${m.hits} / ${m.total_customers}</td><td>${num(m.hit_rate_at_5_pct,2)}%</td><td>${m.precision_at_5_pct!=null?num(m.precision_at_5_pct,2)+'%':'—'}</td><td>${m.recall_pct!=null?num(m.recall_pct,2)+'%':'—'}</td><td>${m.roc_auc_pct!=null?num(m.roc_auc_pct,2)+'%':'—'}</td><td>${m.improvement_vs_level1_pct>0?'+':''}${num(m.improvement_vs_level1_pct,2)}%</td></tr>`).join('')}
            </tbody></table></div></section>`
       : `<section class="panel empty"><h2>Popularity Baseline Active</h2><p>${esc(evalData.activation_reason)}</p></section>`);
 }

 return heading('Model benchmarks','Four models evaluated on the Online Retail II test cohort.',button('Reload','refresh','refresh')+button('Download report','export-bench','download',true))+
 `<section class="panel">${panelHead('Hit-rate at five',num(audit.test_customers)+' test customers · June–December 2011','<label class="switch"><input type="checkbox" id="intervals" '+(bench.intervals?'checked':'')+'>95% intervals</label>')}
 <div class="bench-chart">${models.map(m=>`<div class="bench-line"><b>${esc(m.model)}</b><div class="bench-track" title="95% Wilson interval ${num(m.ci_95_lower_pct,2)}–${num(m.ci_95_upper_pct,2)}%"><i style="width:${m.hit_rate_at_5_pct}%"></i>${baseline?'<span class="baseline-mark" style="left:'+baseline.hit_rate_at_5_pct+'%"></span>':''}${bench.intervals?`<span class="whisker" style="left:${m.ci_95_lower_pct}%;width:${m.ci_95_upper_pct-m.ci_95_lower_pct}%"></span>`:''}</div><strong>${num(m.hit_rate_at_5_pct,2)}%</strong></div>`).join('')}</div>
 <div class="panel-note">Dashed line marks the popularity baseline. Intervals show uncertainty in each model’s hit-rate.</div></section>
 <section class="panel">${panelHead('Benchmark comparison','A hit means at least one of the five recommendations was purchased.')}<div class="scroll-table"><table><thead><tr><th>Model</th><th>Architecture</th><th>Hits / total</th><th>Hit-rate</th><th>95% Wilson CI</th><th>Relative lift</th><th>Outcome</th></tr></thead><tbody>
 ${models.map((m,i)=>`<tr><td>${esc(m.model)}</td><td>${['Random selection','Historical bestseller','Linear classifier','Classification tree'][i]||'—'}</td><td>${m.hits} / ${m.total_customers}</td><td>${num(m.hit_rate_at_5_pct,2)}%</td><td>${num(m.ci_95_lower_pct,2)}–${num(m.ci_95_upper_pct,2)}%</td><td>${m.improvement_vs_level1_pct>0?'+':''}${num(m.improvement_vs_level1_pct,2)}%</td><td>${esc(m.status)}</td></tr>`).join('')}</tbody></table></div></section>`+
 (statTests.length?`<section class="panel">${panelHead('Paired statistical tests','McNemar exact test & 2,000-sample paired bootstrap CI (N = 781)')}<div class="scroll-table"><table><thead><tr><th>Comparison</th><th>Diff (pp)</th><th>Paired Bootstrap 95% CI</th><th>McNemar p-value</th><th>Significant (p &lt; 0.05)</th></tr></thead><tbody>${statTests.map(s=>`<tr><td>${esc(s.comparison)}</td><td>${s.diff_hit_rate_pp>0?'+':''}${num(s.diff_hit_rate_pp,2)} pp</td><td>[${num(s.paired_bootstrap_95_ci_low_pp,2)}, ${num(s.paired_bootstrap_95_ci_high_pp,2)}] pp</td><td>${s.mcnemar_exact_p_value<0.001?s.mcnemar_exact_p_value.toExponential(2):num(s.mcnemar_exact_p_value,4)}</td><td>${s.significant_at_0_05?'Yes':'No'}</td></tr>`).join('')}</tbody></table></div></section>`:'')+
 `<div class="two-col"><section class="panel">${panelHead('Data integrity','Historical features and evaluation purchases',icon('shield'))}<div class="inner"><span class="badge green">${integrity?'Temporal cutoff verified':'Review timestamps'}</span><details><summary>Audit trail</summary>${stats([['Training cutoff','31 May 2011 · 23:59:59'],['Latest historical transaction',audit.latest_feature],['First evaluation transaction',audit.first_evaluation],['Evaluation ends','9 Dec 2011'],['Split by customer ID','70% train / 30% test']])}</details></div></section>
 <section class="panel">${panelHead('Model architecture','Training configuration and held-out performance')}<div class="inner"><div class="segmented">${['Decision Tree','Logistic Regression'].map(a=>`<button data-arch="${a}" aria-pressed="${bench.architecture===a}">${a}</button>`).join('')}</div>${stats(tree?[['Max depth','10'],['Leaves','701'],['Recall','64.93%'],['ROC-AUC','0.8091 (Best Hit@5)']]:[['Penalty','L2'],['Weights','Balanced'],['Recall','62.88%'],['ROC-AUC','0.8199 (Highest AUC)']])}</div></section></div>`;
}

export function exportBench(){csv('ecomiq-model-benchmarks',report)}

export async function systemView(){
 const isCustom=connection.datasetMode==='custom';
 if(connection.online) await kpis().catch(()=>null);
 const wsData=(connection.online?await listWorkspaces().catch(()=>null):null)||{workspaces:[]};
 const wsList=wsData.workspaces||[];
 return heading('API & system','Upload retail datasets per business workspace or inspect backend status.',button('Check connection','refresh','refresh'))+
 `<section class="panel">${panelHead('Upload live retail dataset','Validates, cleans, retrains & evaluates custom models for each uploaded business',`<span class="badge ${isCustom?'blue':'green'}">${isCustom?'Business Workspace: '+esc(connection.datasetName):'Default UCI Dataset'}</span>`)}
   <div class="inner">
     ${stats([['Active workspace',connection.workspaceId||'default'],['Active dataset',connection.datasetName||'UCI Online Retail II (Default)'],['Recommendation engine',connection.mlActivated?(connection.activeEngine||'decision_tree'):'popularity (fallback)'],['Uploaded at',connection.uploadedAt||'Built-in dataset']])}
     ${!connection.online?'<p class="panel-note" style="margin-top:12px"><strong>Backend offline (snapshot mode):</strong> Live dataset upload and ML retraining require the Python FastAPI backend server running.</p>':''}
     <div class="actions" style="margin-top:14px">
       <button class="btn primary" data-action="open-upload">${icon('upload',15)}Upload CSV / Excel</button>
       <button class="btn" data-action="sample-csv">${icon('download',15)}Download sample CSV</button>
       ${isCustom?`<button class="btn" data-action="reset-dataset">${icon('refresh',15)}Reset to default UCI</button>`:''}
     </div>
   </div>
 </section>`+
 (wsList.length?`<section class="panel">${panelHead('Business workspaces','Isolated datasets, custom ML models, and metrics per business')}<div class="scroll-table"><table><thead><tr><th>Workspace</th><th>Business / Dataset</th><th>Customers</th><th>Products</th><th>Active Engine</th><th>Action</th></tr></thead><tbody>${wsList.map(w=>`<tr><td><code>${esc(w.workspace_id)}</code></td><td>${esc(w.dataset_name)}</td><td>${num(w.total_customers)}</td><td>${num(w.total_products)}</td><td>${esc(w.ml_activated?w.active_engine:'popularity fallback')}</td><td>${w.active?'<span class="badge green">Active</span>':`<button class="btn" data-workspace="${esc(w.workspace_id)}">Switch</button>`}</td></tr>`).join('')}</tbody></table></div></section>`:'')+
 `<section class="panel">${panelHead('Backend connection','FastAPI · REST API')}<div class="inner">${stats([['Status',connection.online?'Connected':'Offline · using saved data'],['Service origin',apiOrigin],['API version',connection.version||'Unavailable'],['Data source',connection.source],['Last ping',connection.latency==null?'Unavailable':connection.latency+' ms'],['Last check',connection.checked?.toLocaleTimeString()||'Pending']])}<a class="btn" href="${esc(apiOrigin)}/docs" target="_blank" rel="noopener">Open Swagger docs ${icon('external',14)}</a></div></section>`;
}
