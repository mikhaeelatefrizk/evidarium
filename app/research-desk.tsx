'use client';
import {useEffect,useRef,useState} from 'react';
import {Download,FileText,Loader2,Plus,Save} from 'lucide-react';
import {useLocale} from './i18n';
import {researchMessage} from './i18n/research-messages';
type Obj=Record<string,any>;
async function api(path:string,method='GET',body?:unknown){const r=await fetch('/api/'+path,{method,headers:body?{'content-type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined});const value=await r.json() as any;if(!r.ok)throw Error(value.error||'The request failed.');return value;}
function downloadText(text:string,name:string,type='text/plain'){const url=URL.createObjectURL(new Blob([text],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
export function ResearchDesk({project,sources,onChanged,onDirty}:{project:string;sources:Obj[];onChanged:()=>Promise<void>;onDirty:(dirty:boolean)=>void}){
 const {t}=useLocale();
 const [tab,setTab]=useState('writing'),[dirty,setDirty]=useState(false);
 function changeDirty(value:boolean){setDirty(value);onDirty(value)}
 if(!project)return <div className="modal-body"><p>{t('Create or choose a research project first.')}</p></div>;
 return <div className="research-desk"><div className="desk-tabs" role="tablist" aria-label={t('Research workflow')}>{[['writing','Writing'],['references','Reference library'],['screening','Screening ledger']].map(([key,label])=><button role="tab" aria-selected={tab===key} className={tab===key?'selected':''} key={key} onClick={()=>{if(dirty&&!confirm(t('Leave this draft without saving? Download or save it first if you need these changes.')))return;changeDirty(false);setTab(key)}}>{t(label)}</button>)}</div>{tab==='writing'&&<ManuscriptEditor key={project} project={project} sources={sources} onDirty={changeDirty}/>} {tab==='references'&&<ReferenceLibrary project={project} onChanged={onChanged}/>} {tab==='screening'&&<ScreeningLedger project={project}/>}</div>;
}
function ReferenceLibrary({project,onChanged}:{project:string;onChanged:()=>Promise<void>}){
 const {t,formatNumber}=useLocale(),message=(value:string)=>researchMessage(value,t);
 const [format,setFormat]=useState('ris'),[raw,setRaw]=useState(''),[name,setName]=useState(''),[preview,setPreview]=useState<Obj|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[notice,setNotice]=useState<{added:number;duplicates:number}|null>(null);
 const path='projects/'+project+'/bibliography';
 async function load(file?:File){if(!file)return;setError('');setPreview(null);setNotice(null);try{if(file.size>1024**2)throw Error('Import up to 1 MiB and 200 records at a time.');setRaw(new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()));setName(file.name);setFormat(/\.json$/i.test(file.name)?'csl-json':'ris')}catch(e){setRaw('');setError((e as Error).message)}}
 async function inspect(){setBusy(true);setError('');setPreview(null);try{setPreview(await api(path+'/preview','POST',{text:raw,format}))}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 return <div className="modal-body">
  <p>{t('Import RIS or CSL JSON. Matching DOIs keep the saved reference and its decisions. Without a DOI, we compare the full citation, abstract and source identifiers. Check possible repeats before importing.')}</p>
  <label>{t('Bibliography file')}<input type="file" accept=".ris,.json,application/json" disabled={busy} onChange={e=>load(e.target.files?.[0])}/></label>
  <label>{t('File format')}<select value={format} disabled={busy} onChange={e=>{setFormat(e.target.value);setPreview(null)}}><option value="ris">RIS</option><option value="csl-json">CSL JSON</option></select></label>
  {name&&<small dir="auto">{name}</small>}<button className="primary" disabled={!raw||busy} onClick={inspect}>{busy&&<Loader2 className="spin" size={15}/>} {t('Preview import')}</button>
  {error&&<p role="alert" className="inline-error">{message(error)}</p>}
  {notice&&<p role="status">{t('Added {added} records; kept {duplicates} existing references.',{added:formatNumber(notice.added),duplicates:formatNumber(notice.duplicates)})}</p>}
  {preview&&<><strong>{t('{added} new · {duplicates} duplicates',{added:formatNumber(preview.added),duplicates:formatNumber(preview.duplicates)})}</strong><p className="fine-print">{message(preview.notice)}</p>{preview.warnings.map((w:string,i:number)=><p className="inline-error" key={i}>{message(w)}</p>)}
   {preview.entries.some((e:Obj)=>e.sameTitle)&&<p role="status">{t('Some references have the same title but different details. We will add them separately. Check the source file for different versions of the same report.')}</p>}
   <div className="desk-table-wrap"><table><thead><tr><th>{t('Reference')}</th><th>{t('Year')}</th><th>{t('Action')}</th></tr></thead><tbody>
    {preview.entries.map((e:Obj,i:number)=><tr key={i}>
     <td dir="auto">{e.title}<small dir="auto">{e.authors}<br/><bdi dir="ltr">{e.doi}</bdi></small></td>
     <td>{e.year||'—'}</td>
     <td>{e.duplicate?t('Keep existing'):t('Add')}
      {e.match==='doi'&&<small>{t('Matching DOI')}</small>}
      {e.match==='details'&&<small>{t('Matching reference details')}</small>}
      {e.sameTitle&&<small>{t('Same title, different details')}</small>}
     </td>
    </tr>)}
   </tbody></table></div>
   <button className="primary" disabled={busy} onClick={async()=>{setBusy(true);setError('');try{const result=await api(path+'/import','POST',{text:raw,format,sha256:preview.sha256});setNotice({added:result.added,duplicates:result.duplicates});setPreview(null);setRaw('');await onChanged()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}}>{t('Import reviewed records')}</button></>}
  <div className="divider"/><strong>{t('Export the saved reference library')}</strong><div className="desk-actions">{[['csl-json','CSL JSON'],['ris','RIS'],['bibtex','BibTeX']].map(([key,label])=><a className="secondary" href={'/api/'+path+'?format='+key} key={key} download><Download size={14}/><bdi dir="ltr">{label}</bdi></a>)}</div>
  <p className="fine-print">{t('Exports contain bibliographic metadata. Attachments and reference-manager collections are separate. Names already stored as a single display string are exported as a literal author rather than guessed.')}</p>
 </div>;
}
function ManuscriptEditor({project,sources,onDirty}:{project:string;sources:Obj[];onDirty:(v:boolean)=>void}){
 const {t,locale,formatDate,formatNumber}=useLocale(),message=(value:string)=>researchMessage(value,t);
 const [documents,setDocuments]=useState<Obj[]>([]),[doc,setDoc]=useState<Obj|null>(null),[title,setTitle]=useState(''),[content,setContent]=useState(''),[newTitle,setNewTitle]=useState(''),[source,setSource]=useState(''),[revisions,setRevisions]=useState<Obj[]>([]),[preview,setPreview]=useState<Obj|null>(null),[error,setError]=useState(''),[status,setStatus]=useState<{key:string;revision?:number}>({key:''}),[busy,setBusy]=useState(false);
 const editor=useRef<HTMLTextAreaElement>(null),path='projects/'+project+'/manuscripts',dirty=!!doc&&(title!==doc.title||content!==doc.content);
 useEffect(()=>{api(path).then(setDocuments).catch(e=>setError(e.message))},[path]);
 useEffect(()=>{onDirty(dirty)},[dirty]); // Parent callback intentionally does not trigger re-fetches.
 useEffect(()=>{setPreview(null)},[locale]);
 useEffect(()=>{if(!dirty)return;const stop=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=''};window.addEventListener('beforeunload',stop);return()=>window.removeEventListener('beforeunload',stop)},[dirty]);
 async function select(id:string){if(dirty&&!confirm(t('Discard unsaved changes to open another draft?')))return;setBusy(true);setError('');try{const value=await api(path+'/'+id);setDoc(value);setTitle(value.title);setContent(value.content);setPreview(null);setStatus({key:'Saved revision {revision}',revision:value.revision});setRevisions(await api(path+'/'+id+'/revisions'))}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 async function save(){if(!doc)return;setBusy(true);setError('');try{const value=await api(path+'/'+doc.id,'PUT',{title,content,revision:doc.revision});setDoc(value);setStatus({key:'Saved revision {revision}',revision:value.revision});setDocuments(await api(path));setRevisions(await api(path+'/'+doc.id+'/revisions'))}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 return <div className="modal-body manuscript-editor">
  <p>{t('Write your research draft here. Insert saved sources, inspect the numbered bibliography, and retain the latest 50 saved revisions. This editor does not generate or validate scientific claims.')}</p>
  <form className="desk-actions" onSubmit={async e=>{e.preventDefault();if(dirty&&!confirm(t('Discard unsaved changes before creating another draft?')))return;setBusy(true);setError('');try{const value=await api(path,'POST',{title:newTitle});setDoc(value);setTitle(value.title);setContent(value.content);setNewTitle('');setPreview(null);setRevisions([]);setDocuments(await api(path));setStatus({key:'Created revision {revision}',revision:value.revision})}catch(e){setError((e as Error).message)}finally{setBusy(false)}}}>
   <input dir="auto" aria-label={t('New manuscript title')} placeholder={t('Name a manuscript or chapter')} value={newTitle} onChange={e=>setNewTitle(e.target.value)} required maxLength={200}/><button className="secondary" disabled={busy}><Plus size={15}/> {t('Create')}</button>
  </form>
  {documents.length>0&&<label>{t('Saved manuscript')}<select value={doc?.id||''} disabled={busy} onChange={e=>select(e.target.value)}><option value="" disabled>{t('Choose a manuscript')}</option>{documents.map(d=><option key={d.id} value={d.id} dir="auto">{d.title} · {t('Revision {revision}',{revision:formatNumber(d.revision)})}</option>)}</select></label>}
  {error&&<p role="alert" className="inline-error">{message(error)}</p>}
  {doc&&<><label>{t('Title')}<input dir="auto" value={title} onChange={e=>{setTitle(e.target.value);setPreview(null)}} maxLength={200}/></label>
   <div className="desk-actions"><select aria-label={t('Source to cite')} value={source} onChange={e=>setSource(e.target.value)}><option value="">{t('Choose a saved source')}</option>{sources.map(s=><option key={s.id} value={s.id} dir="auto">{s.title}{s.decision==='exclude'?' · '+t('Excluded'):''}</option>)}</select><button className="secondary" disabled={!source} onClick={()=>{const area=editor.current,start=area?.selectionStart??content.length,end=area?.selectionEnd??start,token='[S:'+source+']';setContent(content.slice(0,start)+token+content.slice(end));setPreview(null);requestAnimationFrame(()=>{area?.focus();area?.setSelectionRange(start+token.length,start+token.length)})}}>{t('Insert citation')}</button></div>
   <label>{t('Draft')}<textarea ref={editor} dir="auto" className="draft-input" rows={18} value={content} maxLength={200000} onChange={e=>{setContent(e.target.value);setPreview(null)}} spellCheck placeholder={t('Write in paragraphs. Use # for headings, - for lists, and the source picker for citations.')}/></label>
   <div className="draft-status" role="status">{dirty?t('Unsaved changes'):t(status.key,{revision:status.revision===undefined?'':formatNumber(status.revision)})} · {t('{count} / {limit} characters',{count:formatNumber(content.length),limit:formatNumber(200000)})}</div>
   <div className="desk-actions"><button className="primary" disabled={!dirty||busy||!title.trim()} onClick={save}><Save size={15}/> {t('Save draft')}</button><button className="secondary" disabled={busy} onClick={async()=>{setBusy(true);setError('');try{setPreview({...await api(path+'/'+doc.id+'/preview','POST',{title,content,locale}),locale})}catch(e){setError((e as Error).message)}finally{setBusy(false)}}}><FileText size={15}/> {t('Preview & check citations')}</button><button className="text-button" onClick={()=>downloadText('# '+title+'\n\n'+content,'evidarium-unsaved-draft.md','text/markdown')}>{t('Download current text')}</button></div>
   {preview&&preview.locale===locale&&<><p className="fine-print">{message(preview.notice)}</p>{preview.issues.map((i:string,n:number)=><p role="alert" className="inline-error" key={n}>{message(i)}</p>)}<iframe title={t('Manuscript print preview')} sandbox="" className="draft-preview" srcDoc={preview.html}/></>}
   <details><summary>{t('Previous saved revisions')}</summary><p>{t('Loading a revision changes the editor only. Save it to create a new revision. Only the most recent 50 are retained.')}</p>{revisions.map(r=><button className="revision-row" key={r.revision} disabled={busy} onClick={async()=>{if(dirty&&!confirm(t('Discard unsaved edits and load this revision?')))return;try{const old=await api(path+'/'+doc.id+'/revisions/'+r.revision);setTitle(old.title);setContent(old.content);setPreview(null);setStatus({key:'Loaded revision {revision}; save to restore',revision:r.revision})}catch(e){setError((e as Error).message)}}}>{t('Revision {revision}',{revision:formatNumber(r.revision)})} · {formatDate(r.created)}</button>)}</details>
   <button className="text-button" disabled={busy} onClick={async()=>{if(!confirm(t('Permanently delete this manuscript and its saved revisions? Download anything you need first.')))return;setBusy(true);try{await api(path+'/'+doc.id,'DELETE');setDoc(null);setTitle('');setContent('');setPreview(null);setDocuments(await api(path));setStatus({key:'Manuscript deleted'})}catch(e){setError((e as Error).message)}finally{setBusy(false)}}}>{t('Delete manuscript & revisions')}</button>
   <strong>{t('Export the saved revision')}</strong><p className="fine-print">{t('Save changes first. HTML includes a print layout; open the downloaded file and use your browser’s Print / Save as PDF. Basic numbered references are not journal-specific formatting.')}</p><div className="desk-actions">{[['html','Print-ready HTML'],['markdown','Markdown'],['source','Source & citation report']].map(([format,label])=><a key={format} className="secondary" aria-disabled={dirty} href={dirty?undefined:'/api/'+path+'/'+doc.id+'/export?format='+format+'&locale='+locale} download><Download size={14}/>{t(label)}</a>)}</div>
  </>}
 </div>;
}
function ScreeningLedger({project}:{project:string}){
 const {t,label,formatDate,formatNumber}=useLocale(),message=(value:string)=>researchMessage(value,t);
 const [report,setReport]=useState<Obj|null>(null),[error,setError]=useState('');const path='projects/'+project+'/screening-ledger';
 useEffect(()=>{api(path).then(setReport).catch(e=>setError(e.message))},[path]);
 return <div className="modal-body">{error&&<p role="alert">{message(error)}</p>}{!report&&!error&&<p>{t('Loading recorded decisions…')}</p>}{report&&<><p>{message(report.notice)}</p><strong>{t('{records} saved records · {searches} recorded searches',{records:formatNumber(report.total_records),searches:formatNumber(report.searches.length)})}</strong>
  <div className="desk-table-wrap"><table><thead><tr>{['Recorded stage','Included','Excluded','Unreviewed'].map(key=><th key={key}>{t(key)}</th>)}</tr></thead><tbody>{Object.entries(report.stage_counts).map(([stage,count])=><tr key={stage}><td>{label(stage)}</td><td>{formatNumber((count as Obj).include)}</td><td>{formatNumber((count as Obj).exclude)}</td><td>{formatNumber((count as Obj).unknown)}</td></tr>)}</tbody></table></div>
  <div className="desk-actions"><a className="secondary" href={'/api/'+path+'?format=csv'} download><Download size={14}/> {t('Stage decisions CSV')}</a><button className="secondary" onClick={()=>downloadText(JSON.stringify(report,null,2),'evidarium-screening-ledger.json','application/json')}>{t('Download full ledger')}</button></div>
  <h3>{t('Recorded searches')}</h3>{report.searches.map((s:Obj,i:number)=><article className="ledger-search" key={i}><strong><bdi>{s.provider}</bdi> · {formatDate(s.at)}</strong><p dir="auto">{s.query}</p><small>{t('{returned} returned · per-request limit {limit}.',{returned:formatNumber(s.returned),limit:formatNumber(s.limit)})} {message(s.note)}</small></article>)}
  {!report.searches.length&&<p>{t('No search runs recorded here. Imported references do not establish a complete search history.')}</p>}
  <h3>{t('Exclusion reasons by stage')}</h3><div className="desk-table-wrap"><table><thead><tr>{['Record','Stage','Reason'].map(key=><th key={key}>{t(key)}</th>)}</tr></thead><tbody>{report.rows.filter((r:Obj)=>r.decision==='exclude').map((r:Obj,i:number)=><tr key={i}><td dir="auto">{r.title}</td><td>{label(r.stage)}</td><td dir="auto">{r.reason||t('Reason not recorded')}</td></tr>)}</tbody></table></div>
 </>}</div>;
}
