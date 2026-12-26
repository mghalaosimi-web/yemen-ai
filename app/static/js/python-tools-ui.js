(()=>{'use strict';
const $=id=>document.getElementById(id);
const api=async(url,options={})=>{const response=await fetch(url,{credentials:'same-origin',...options});let data={};try{data=await response.json()}catch{}if(!response.ok)throw new Error(data.detail||'تعذر تنفيذ الأداة');return data};
const status=value=>{const node=$('pythonToolsStatus');if(node)node.textContent=value};
const toast=value=>{const node=document.createElement('div');node.className='toast';node.textContent=value;document.body.append(node);setTimeout(()=>node.remove(),3200)};
const toggle=$('pythonToolsToggle'),panel=$('pythonToolsPanel');
if(!toggle||!panel)return;
toggle.addEventListener('click',()=>{panel.hidden=!panel.hidden;toggle.setAttribute('aria-expanded',String(!panel.hidden));if(!panel.hidden)loadCatalog()});
async function loadCatalog(){
 try{
  const catalog=await api('/api/tools/catalog');
  const groups=Object.entries(catalog).filter(([key,value])=>key!=='runtime_notes'&&value&&typeof value==='object'&&!Array.isArray(value));
  const labels={visualization:'التصور والرسوم',data_science:'علوم البيانات',geospatial:'التحليل الجغرافي',image_audio:'الصور والصوت وOCR',automation_documents:'الأتمتة والمستندات'};
  const names={plotly:'Plotly',matplotlib:'Matplotlib',seaborn:'Seaborn',altair:'Altair',bokeh:'Bokeh',networkx:'NetworkX',graphviz:'Graphviz',pandas:'Pandas',polars:'Polars',duckdb:'DuckDB',numpy:'NumPy',scipy:'SciPy',statsmodels:'Statsmodels',scikit_learn:'Scikit-learn',sympy:'SymPy',shapely:'Shapely',pyproj:'PyProj',folium:'Folium',geopy:'GeoPy',geopandas:'GeoPandas',pillow:'Pillow',opencv:'OpenCV',scikit_image:'scikit-image',pytesseract:'Tesseract OCR',librosa:'Librosa',soundfile:'SoundFile',faster_whisper:'Faster Whisper',piper:'Piper',kokoro:'Kokoro',easyocr:'EasyOCR',paddleocr:'PaddleOCR',playwright:'Playwright',apscheduler:'APScheduler',prefect:'Prefect',rq:'RQ',docling:'Docling',unstructured:'Unstructured',mcp:'MCP',openpyxl:'OpenPyXL'};
  const host=$('pythonToolsCatalog');let installed=0,available=0,total=0;
  if(host){
   host.replaceChildren();
   for(const[group,packages]of groups){
    const section=document.createElement('section');section.className='python-tools-catalog-group';
    const heading=document.createElement('h4');heading.textContent=labels[group]||group;section.append(heading);
    const list=document.createElement('div');list.className='python-tools-catalog-items';
    for(const[key,item]of Object.entries(packages)){
     total++;if(item.installed)installed++;if(item.available)available++;
     const card=document.createElement('article');card.className='python-library-card '+(item.available?'is-available':item.installed?'is-installed':'is-missing');
     const title=document.createElement('strong');title.textContent=names[key]||key;
     const state=document.createElement('span');state.className='python-library-state';state.textContent=item.available?'متاحة للاستخدام الآن':item.installed?'مثبتة، لكن لا توجد أداة تشغيل مفعّلة':'غير مثبتة';
     const purpose=document.createElement('p');purpose.textContent=item.purpose||'لا يتوفر وصف لهذه المكتبة.';
     const requirements=document.createElement('small');requirements.textContent='المتطلبات: '+(item.requirements||'لا توجد معلومات إضافية.');
     card.append(title,state,purpose,requirements);list.append(card);
    }
    section.append(list);host.append(section);
   }
   const notes=catalog.runtime_notes;
   if(notes){const note=document.createElement('div');note.className='python-tools-runtime-note';note.textContent=Object.values(notes).join(' · ');host.append(note)}
  }
  try{
    const registry=await api('/api/tools/registry');
    const registryHost=$('pythonToolsRegistry');
    if(registryHost){
     registryHost.replaceChildren();
     const labels={AVAILABLE:'متاحة',UNAVAILABLE:'غير متاحة',NOT_INSTALLED:'غير مثبتة',NOT_CONFIGURED:'غير مهيأة',UNSUPPORTED:'غير مدعومة',API_ONLY:'عبر API فقط',AUTOMATICALLY_ROUTABLE:'توجيه تلقائي'};
     for(const item of (registry.tools||[])){
      const card=document.createElement('article');card.className='python-library-card';
      const title=document.createElement('strong');title.textContent=item.name;
      const state=document.createElement('span');state.className='python-library-state';state.textContent=labels[item.status]||item.status;
      const purpose=document.createElement('p');purpose.textContent=item.description||'';
      const route=document.createElement('small');route.textContent='المسار: '+(item.method||'غير مفعّل')+' · الصلاحية: '+(item.permission||'—');
      const deps=document.createElement('small');deps.textContent='الاعتماديات: '+(item.dependencies||[]).join('، ');
      const limits=document.createElement('small');limits.textContent='الحدود: '+Object.entries(item.limits||{}).map(([key,value])=>key+': '+value).join(' · ');
      const schema=document.createElement('small');schema.textContent='المدخلات: '+JSON.stringify(item.input_schema||{});
      card.append(title,state,purpose,route,deps,limits,schema);registryHost.append(card);
     }
    }
   }catch(registryError){
    const registryHost=$('pythonToolsRegistry');
    if(registryHost)registryHost.textContent='تعذر تحميل سجل الأدوات: '+registryError.message;
   }
   status('المثبتة: '+installed+' من '+total+' · القابلة للاستخدام حالياً: '+available);
 }catch(error){status('تعذر فحص المكتبات: '+error.message);const host=$('pythonToolsCatalog');if(host)host.textContent=error.message}
}
$('pythonRunOcr')?.addEventListener('click',async()=>{const file=$('pythonOcrFile')?.files?.[0],button=$('pythonRunOcr'),output=$('pythonOcrResult');if(!file){toast('اختر صورة أولاً');return}const body=new FormData();body.append('file',file);button.disabled=true;output.textContent='جارٍ استخراج النص العربي والإنجليزي...';try{const result=await api('/api/tools/ocr',{method:'POST',body});output.textContent=result.text||'لم يتم العثور على نص واضح في الصورة.'}catch(error){output.textContent=error.message}finally{button.disabled=false}});
let tableFile=null;
$('pythonAnalyzeData')?.addEventListener('click',async()=>{tableFile=$('pythonDataFile')?.files?.[0]||null;if(!tableFile){toast('اختر ملف CSV أو XLSX أولاً');return}const body=new FormData();body.append('file',tableFile);const button=$('pythonAnalyzeData');button.disabled=true;$('pythonDataSummary').textContent='جارٍ تحليل البيانات...';$('pythonChartControls').hidden=true;try{const result=await api('/api/tools/analyze-file',{method:'POST',body});$('pythonDataSummary').textContent='الصفوف: '+result.rows+' · الأعمدة: '+result.columns.join('، ')+'\nالقيم المفقودة: '+JSON.stringify(result.missing_values)+'\nالإحصاءات الرقمية: '+JSON.stringify(result.numeric_summary);const x=$('pythonChartX'),y=$('pythonChartY');x.replaceChildren();y.replaceChildren();for(const name of result.columns){const a=document.createElement('option');a.value=name;a.textContent=name;x.append(a);const b=document.createElement('option');b.value=name;b.textContent=name;y.append(b)}const numeric=Object.entries(result.dtypes).filter(([,type])=>/int|float|number/i.test(type)).map(([name])=>name);if(numeric.length)y.value=numeric[0];$('pythonChartControls').hidden=false;toast('اكتمل تحليل الملف')}catch(error){$('pythonDataSummary').textContent=error.message}finally{button.disabled=false}});
$('pythonChartKind')?.addEventListener('change',()=>{const histogram=$('pythonChartKind').value==='histogram';$('pythonChartY').disabled=histogram});
async function loadPlotly(){if(window.Plotly)return true;return new Promise(resolve=>{const script=document.createElement('script');script.src='/api/tools/plotly.js';script.onload=()=>resolve(true);script.onerror=()=>resolve(false);document.head.append(script)})}
$('pythonBuildChart')?.addEventListener('click',async()=>{if(!tableFile){toast('حلل ملفاً أولاً');return}const body=new FormData();body.append('file',tableFile);body.append('x',$('pythonChartX').value);body.append('y',$('pythonChartY').value);body.append('kind',$('pythonChartKind').value);const button=$('pythonBuildChart'),host=$('pythonChart');button.disabled=true;host.textContent='جارٍ إنشاء الرسم...';try{const result=await api('/api/tools/chart-file',{method:'POST',body});if(await loadPlotly()){host.replaceChildren();const target=document.createElement('div');target.style.minHeight='340px';host.append(target);window.Plotly.newPlot(target,result.chart.data,result.chart.layout,{responsive:true,displaylogo:false})}else{host.textContent='تعذر تحميل عارض Plotly من شبكة المتصفح. بيانات الرسم:\n'+JSON.stringify(result.chart)} }catch(error){host.textContent=error.message}finally{button.disabled=false}});
})();
