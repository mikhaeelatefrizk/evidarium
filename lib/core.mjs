import {searchEuropePmc,importOpenArticle} from './papers.mjs';
import {searchProject} from './retrieval.mjs';
import {checkCitations} from './citations.mjs';
import {handleWebTasks} from './web-tasks.mjs';
import {withReferenceLock} from './reference-lock.mjs';
import {handleResearchWorkflow} from './research-workflow.mjs';
import {handleUpload} from './upload-recovery.mjs';
import {normalizeReference,referenceUrl} from './references.mjs';
import {documentText,MANUSCRIPT_LIMITS} from './manuscripts.mjs';
import {handleReviewWorkflow,readReview,validateImportedReview,importReview} from './review-workflow.mjs';
import {scienceCheck} from './science-check.mjs';
import {importProjectAtomically} from './project-import.mjs';
import {handleIndependentScreening} from './independent-screening.mjs';
import {handleFileAssociation} from './file-association.mjs';
import {commitAuditedChange,deleteOwnedFile} from './workflow-mutations.mjs';
/** Shared HTTP application: Cloudflare D1/R2 in Sites, SQLite/files on a user's computer. */
import packageInfo from '../package.json' with {type:'json'};
export const VERSION = packageInfo.version;
export const MAX_FILE = 2 * 1024 ** 3;
export const PART_SIZE = 8 * 1024 ** 2;
export const json = (data, status = 200) => new Response(JSON.stringify(data), {status, headers:{'Content-Type':'application/json','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'}});
export const uid = () => crypto.randomUUID();
export const now = () => Date.now();
export class AppError extends Error { constructor(message,status=400){super(message);this.status=status;} }
const fail=(s,n=400)=>{throw new AppError(s,n)};
export const clean=(v,max=10000)=>typeof v==='string'?v.trim().slice(0,max):'';
export function safeUrl(v){try{const u=new URL(v);return ['http:','https:'].includes(u.protocol)?u.href:null}catch{return null}}
export function normalizeDoi(v){return clean(v,300).toLowerCase().replace(/^https?:\/\/(?:dx\.)?doi\.org\//,'').replace(/^doi:\s*/,'')}
// A title alone cannot identify an edition, correction or translated report.
// Compare the actual citation fields when there is no DOI. Exclude personal
// notes and generated row IDs. RIS can represent missing fields as empty text.
export function sourceKey(s){
 const doi=normalizeDoi(s.doi);
 if(doi)return JSON.stringify(['doi',doi]);
 // Imports already normalized these fields. Reapplying raw input limits
 // here would reject valid URLs expanded by percent encoding.
 let stored;
 try{stored=JSON.parse(s.metadata||'{}')?.csl}
 catch{return JSON.stringify(['unreadable',s.id])}
 // Older direct entries could leave the DOI solely in their CSL metadata.
 const embedded=normalizeDoi(stored?.DOI);
 if(embedded)return JSON.stringify(['doi',embedded]);
 const citation={type:'article',...stored,title:s.title,URL:s.url||stored?.URL||'',
  abstract:s.abstract||stored?.abstract||''};
 if(!citation.author?.length&&s.authors)citation.author=[{literal:s.authors}];
 if(!citation.issued&&s.year)citation.issued={'date-parts':[[s.year]]};
 delete citation.id;
 delete citation.note;
 const fields=Object.keys(citation).sort().filter(key=>citation[key]!==''&&
  (!Array.isArray(citation[key])||citation[key].length)).map(key=>[key,citation[key]]);
 return JSON.stringify(['details',s.external_id||'',s.pmcid||'',s.year||null,s.authors||'',fields]);
}

// All three import paths use this same index under their existing write lease.
// Only read abstracts and CSL data for candidate titles. Bind short saved
// row IDs, never the full incoming titles, and discard unrelated details.
export async function sourceMatcher(db,project,incoming){
 const saved=await all(db,'SELECT id,title,doi FROM sources WHERE project=? ORDER BY created,id',project);
 const titles=new Set(saved.map(s=>s.title)),keys=new Map(),exportsById=new Map();
 const wanted=new Set(incoming.map(sourceKey)),ambiguous=new Set();
 // Preserve ambiguous matches for project restores. A direct citation and
 // an export alias can also point at different saved rows.
 function remember(table,key,id){
  if(!wanted.has(key))return;
  const first=keys.get(key)??exportsById.get(key);
  if(first&&first!==id)ambiguous.add(key);
  table.set(key,id);
 }
 // Include restored titles with a promoted DOI when checking older entries.
 const names=new Set(incoming.map(s=>s.title)),candidates=[];
 for(const s of saved){
  if(s.doi){
   const key=sourceKey(s);
   remember(keys,key,s.id);
  }else if(names.has(s.title))candidates.push(s.id);
 }
 const batch=32;
 for(let i=0;i<candidates.length;i+=batch){
  const ids=JSON.stringify(candidates.slice(i,i+batch));
  const records=await all(db,'SELECT id,title,doi,url,authors,year,pmcid,external_id,abstract,metadata FROM sources WHERE project=? AND id IN (SELECT value FROM json_each(?)) ORDER BY created,id',project,ids);
  for(const s of records){
   const key=sourceKey(s);
   remember(keys,key,s.id);
   // Our CSL / RIS exports put the saved row ID in the external ID field.
   // Require the citation to match too, even when that opaque ID is present.
   const alias=sourceKey({...s,external_id:s.id,pmcid:null});
   remember(exportsById,alias,s.id);
  }
 }
 return s=>{
  const key=sourceKey(s),existing=keys.get(key)??exportsById.get(key);
  if(existing)return {id:existing,duplicate:true,...(ambiguous.has(key)?{ambiguous:true}:{}),match:s.doi?'doi':'details',sameTitle:false};
  const id=uid(),sameTitle=titles.has(s.title);
  keys.set(key,id);titles.add(s.title);
  return {id,duplicate:false,match:null,sameTitle};
 };
}
export async function all(db,sql,...args){return (await db.prepare(sql).bind(...args).all()).results||[]}
export async function first(db,sql,...args){return db.prepare(sql).bind(...args).first()}
export async function run(db,sql,...args){return db.prepare(sql).bind(...args).run()}
export async function audit(db,project,action,detail){await run(db,'INSERT INTO audit (id,project,action,detail,created) VALUES (?,?,?,?,?)',uid(),project,action,JSON.stringify(detail),now())}
export async function message(db,project,role,content,model=null,status='complete'){const id=uid();await run(db,'INSERT INTO messages (id,project,role,content,status,model,created) VALUES (?,?,?,?,?,?,?)',id,project,role,content,status,model,now());return id}
export async function projectFor(db,id,owner){const p=await first(db,'SELECT * FROM projects WHERE id=? AND owner=?',id,owner);if(!p)fail('Project not found.',404);return p}
export async function projectData(db,p,{full=false}={}){const [messages,sources,files,tasks,notes,events,claims]=await Promise.all([all(db,'SELECT * FROM messages WHERE project=? ORDER BY rowid DESC'+(full?'':' LIMIT 101'),p.id),all(db,'SELECT * FROM sources WHERE project=? ORDER BY created DESC,rowid DESC',p.id),all(db,'SELECT id,project,name,mime,size,status,CASE WHEN extracted IS NOT NULL THEN 1 ELSE NULL END AS extracted,sha256,source_id,provenance,created FROM files WHERE project=? ORDER BY created DESC,rowid DESC',p.id),all(db,'SELECT * FROM tasks WHERE project=? ORDER BY created DESC,rowid DESC',p.id),all(db,'SELECT * FROM notes WHERE project=? ORDER BY created DESC,rowid DESC',p.id),all(db,'SELECT * FROM audit WHERE project=? ORDER BY created DESC,rowid DESC LIMIT 300',p.id),all(db,'SELECT * FROM claims WHERE project=? ORDER BY created DESC,rowid DESC',p.id)]);const manuscripts=await all(db,'SELECT '+(full?'*':'id,title,revision,created,updated')+' FROM manuscripts WHERE project=? ORDER BY updated DESC',p.id);for(const d of manuscripts)delete d.edit_token;return {project:p,manuscripts,messages:(full?messages:messages.slice(0,100)).reverse(),message_page:{has_older:!full&&messages.length>100,before_id:messages[Math.min(99,messages.length-1)]?.id||null},sources,files,tasks,notes,claims,audit:events}}
async function body(req){const len=Number(req.headers.get('content-length')||0);if(len>3*1024**2)fail('Request too large.',413);const raw=await req.text();if(raw.length>3*1024**2)fail('Request too large.',413);try{return JSON.parse(raw)}catch{fail('Invalid JSON.')}}
export function prismaCounts(sources){const stages={};for(const s of sources){const k=s.stage||'title_abstract';stages[k]||={include:0,exclude:0,unknown:0};stages[k][s.decision in stages[k]?s.decision:'unknown']++}return {unit:'bibliographic records, not unique studies',current_decision_counts:stages,total_records:sources.length,note:'Current recorded decisions only. These counts do not establish search completeness or constitute a complete PRISMA flow.'}}
export function toCsv(rows,keys){const cell=x=>'"'+String(x??'').replace(/^[=+@\-\t\r]/, m=>"'"+m).replaceAll('"','""')+'"';return [keys.map(cell).join(','),...rows.map(r=>keys.map(k=>cell(r[k])).join(','))].join('\r\n')}
function directDoi(value){
 if(value!=null&&(typeof value!=='string'||value.length>300||value.includes('\0')))fail('Invalid DOI. Nothing was imported.');
 return normalizeDoi(value);
}
function directSource(s){
 const title=clean(s?.title,2000);
 if(!title)fail('A source title is required.');
 let doi=directDoi(s.doi),metadata='{}',url;
 try{url=referenceUrl(s.url)||null}catch{fail('Invalid source URL. Nothing was imported.')}
 if(s.metadata){
  let parsed;
  try{parsed=JSON.parse(s.metadata)}catch{fail('Invalid bibliography metadata.')}
  const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
  if(!object(parsed)||(parsed.csl!=null&&!object(parsed.csl)))fail('Invalid bibliography metadata.');
  if(parsed.csl){
   const embedded=directDoi(parsed.csl.DOI);
   if(doi&&embedded&&doi!==embedded)fail('The source DOI conflicts with its bibliography. Nothing was imported.');
   doi||=embedded;
   try{metadata=normalizeReference({...parsed.csl,title,DOI:doi}).metadata}
   catch{fail('Invalid bibliography metadata.')}
  }
 }
 return {title,doi,url,authors:clean(s.authors,3000),
  year:Number.isFinite(Number(s.year))&&s.year?Number(s.year):null,abstract:clean(s.abstract,50000),
  origin:clean(s.origin,100)||'manual',access:s.access==='open_access'?'open_access':'unknown',
  external_id:clean(s.external_id,200)||null,pmcid:/^PMC\d+$/.test(s.pmcid||'')?s.pmcid:null,metadata};
}
export async function addSource(db,project,s){return saveSource(db,project,directSource(s))}
function saveSource(db,project,record){return withReferenceLock(db,project,token=>insertSource(db,project,record,token))}
async function insertSource(db,project,record,token){
 const match=await sourceMatcher(db,project,[record]);
 const {id,duplicate}=match(record);
 if(duplicate)return {id,duplicate};
 const inserted=await run(db,'INSERT INTO sources (id,project,title,doi,url,authors,year,abstract,origin,external_id,pmcid,access,stage,decision,reason,metadata,created) SELECT ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM reference_locks WHERE project=? AND token=?)',
  id,project,record.title,record.doi||null,record.url,record.authors,record.year,record.abstract,
  record.origin,record.external_id,record.pmcid,record.access,
  'title_abstract','unknown','',record.metadata,now(),project,token);
 if(inserted.meta?.changes!==1)fail('Reference import lease expired. Retry this record.',409);
 return {id,duplicate};
}
export async function literatureSearch(q,provider='crossref',fetcher=fetch){
 const query=clean(q,500);if(query.length<3)fail('Enter at least three characters.');
 if(!['pubmed','crossref','europepmc'].includes(provider))fail('Unknown literature provider.');
 if(provider==='europepmc')return searchEuropePmc(query,fetcher);
 if(provider==='pubmed'){
  const base='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/';
  const a=await fetcher(base+'esearch.fcgi?db=pubmed&retmode=json&retmax=20&term='+encodeURIComponent(query),{signal:AbortSignal.timeout(20000)});if(!a.ok)fail('PubMed search is unavailable. Please try again.',502);const ids=(await a.json()).esearchresult?.idlist||[];if(!ids.length)return[];
  await new Promise(r=>setTimeout(r,360));const b=await fetcher(base+'esummary.fcgi?db=pubmed&retmode=json&id='+ids.join(','),{signal:AbortSignal.timeout(20000)});if(!b.ok)fail('PubMed metadata is unavailable.',502);const res=(await b.json()).result||{};
  return ids.map(id=>res[id]).filter(Boolean).map(s=>({title:s.title,doi:s.articleids?.find(a=>a.idtype==='doi')?.value||'',url:'https://pubmed.ncbi.nlm.nih.gov/'+s.uid+'/',authors:(s.authors||[]).map(x=>x.name).join(', '),year:Number((s.pubdate||'').slice(0,4))||null,abstract:'',origin:'PubMed',external_id:s.uid}));
 }
 const res=await fetcher('https://api.crossref.org/works?rows=20&query.bibliographic='+encodeURIComponent(query),{headers:{'User-Agent':'Evidarium/'+VERSION+' (open-source research workspace)'},signal:AbortSignal.timeout(20000)});if(!res.ok)fail('Crossref search is unavailable. Please try again.',502);const data=await res.json();return(data.message?.items||[]).map(s=>({title:s.title?.[0]||'Untitled record',doi:s.DOI||'',url:s.URL||'',authors:(s.author||[]).map(a=>[a.given,a.family].filter(Boolean).join(' ')).join(', '),year:s.published?.['date-parts']?.[0]?.[0]||null,abstract:(s.abstract||'').replace(/<[^>]*>/g,' '),origin:'Crossref',external_id:s.DOI||''}));
}
export async function handleApi(req,ctx){try{return await api(req,ctx)}catch(e){return json({error:e instanceof AppError?e.message:'The request failed. Your saved records were not replaced.',...(ctx.local&&!(e instanceof AppError)?{detail:String(e.message)}:{})},e.status||500)}}
async function api(req,ctx){const {db,bucket,user,local=false}=ctx;const u=new URL(req.url);const path=u.pathname.replace(/^\/api\/?/,'');const method=req.method;const seg=path.split('/');
 if(method!=='GET'&&method!=='HEAD'){
  const origin=req.headers.get('origin');if(origin&&origin!==u.origin)fail('Cross-origin writes are not allowed.',403);
  if(req.headers.get('sec-fetch-site')==='cross-site')fail('Cross-site writes are not allowed.',403);
 }
 if(path==='bootstrap')return json({version:VERSION,user,local,limits:{fileBytes:MAX_FILE,partBytes:PART_SIZE},subscriptionMode:local?'local':'requires_local_app'});
 if(path==='science-check'&&method==='GET'){const report=await scienceCheck(local);return json(report,report.status==='passed'?200:500)}
 if(!user)fail('Sign in with ChatGPT to access your private workspace.',401);
 if(!db||!bucket)fail('Workspace storage is unavailable.',503);
 const owner=user.userId;
 if(seg[0]==='screening')return handleIndependentScreening(req,{...ctx,readBody:()=>body(req)});
 if(seg[0]==='tasks')return handleWebTasks(req,{...ctx,readBody:()=>body(req)});
 if(path==='projects'&&method==='GET')return json(await all(db,'SELECT * FROM projects WHERE owner=? ORDER BY updated DESC',owner));
 if(path==='projects'&&method==='POST'){const b=await body(req);const id=uid(),time=now();await run(db,'INSERT INTO projects (id,owner,title,question,criteria,created,updated) VALUES (?,?,?,?,?,?,?)',id,owner,clean(b.title,160)||'Untitled research',clean(b.question,10000),clean(b.criteria,20000),time,time);await audit(db,id,'project.created',{title:clean(b.title,160)});return json(await first(db,'SELECT * FROM projects WHERE id=?',id),201)}
 if(path==='search'&&method==='POST'){const b=await body(req);const p=await projectFor(db,b.project,owner);if(!p.allow_search)fail('External searches are disabled in this project brief.',409);const results=await literatureSearch(b.query,b.provider);await audit(db,b.project,'search.completed',{query:b.query,provider:b.provider||'crossref',returned:results.length,limit:20,at:new Date().toISOString(),note:'Exploratory search. Results are not an exhaustive systematic search.'});await message(db,b.project,'tool',`${{pubmed:'PubMed',crossref:'Crossref',europepmc:'Europe PMC'}[b.provider]||'Crossref'} returned ${results.length} records for “${clean(b.query,500)}”. Review them in the evidence panel; add the records you want to track.`);return json(results)}
 if(seg[0]==='projects'&&seg[1]){
  const p=await projectFor(db,seg[1],owner);
  if(seg[2]==='review'){const response=await handleReviewWorkflow(req,{...ctx,readBody:()=>body(req)},p);if(response)return response;}
  if(['bibliography','manuscripts','screening-ledger'].includes(seg[2])){const response=await handleResearchWorkflow(req,{...ctx,readBody:()=>body(req)},p);if(response)return response;}
  if(seg.length===2&&method==='GET')return json(await projectData(db,p));
  if(seg[2]==='messages'&&method==='GET'){const before=u.searchParams.get('before');if(!before)fail('A message cursor is required.');const rows=await all(db,'SELECT * FROM messages WHERE project=? AND rowid<(SELECT rowid FROM messages WHERE id=? AND project=?) ORDER BY rowid DESC LIMIT 101',p.id,before,p.id);return json({messages:rows.slice(0,100).reverse(),has_older:rows.length>100,before_id:rows[Math.min(99,rows.length-1)]?.id||null})}
  if(seg[2]==='records'&&seg[3]&&seg[4]&&method==='GET'){const table={source:'sources',file:'files',conversation:'messages',note:'notes',analysis:'tasks',claim:'claims',manuscript:'manuscripts'}[seg[3]];if(!table)fail('Unknown record type.');const record=await first(db,'SELECT * FROM '+table+' WHERE id=? AND project=?',seg[4],p.id);if(!record)fail('Record not found.',404);if(table==='files'){delete record.key;delete record.upload_id;delete record.parts}return json(record)}
  if(seg[2]==='retrieve'&&method==='GET')return json(await searchProject(db,p.id,clean(u.searchParams.get('q'),500),{kind:u.searchParams.get('kind')||'all',limit:20,offset:Number(u.searchParams.get('offset')||0)}));
  if(seg[2]==='check-citations'&&method==='POST'){
   const input=await body(req);
   try{documentText(input?.text,MANUSCRIPT_LIMITS.characters,'Content')}catch(e){fail(e.message)}
   return json(await checkCitations(db,p.id,input.text));
  }
  if(seg.length===2&&method==='PATCH'){const b=await body(req),before={title:p.title,question:p.question,criteria:p.criteria,allow_search:p.allow_search,updated:p.updated},after={title:clean(b.title,160)||p.title,question:typeof b.question==='string'?clean(b.question,10000):p.question,criteria:typeof b.criteria==='string'?clean(b.criteria,20000):p.criteria,allow_search:typeof b.allow_search==='boolean'?(b.allow_search?1:0):p.allow_search,updated:now()};return json(await commitAuditedChange(db,{project:p.id,table:'projects',id:p.id,before,after,action:'protocol.updated',detail:{before:{question:p.question,criteria:p.criteria,allow_search:!!p.allow_search},after:{question:after.question,criteria:after.criteria,allow_search:!!after.allow_search}}}))}
  if(seg[2]==='sources'&&method==='POST'){
   const b=await body(req),items=Array.isArray(b)?b:[b];
   if(items.length>200)fail('Import at most 200 records in one request.');
   // Validate the entire list before the first insert, including late DOI
   // conflicts and URLs expanded by percent encoding.
   const records=items.map(directSource),added=[];
   for(const record of records)added.push(await saveSource(db,p.id,record));
   await audit(db,p.id,'sources.added',{ids:added,source:'user-selected'});
   return json(added);
  }
  if(seg[2]==='claims'&&method==='POST'){return json(await recordClaim(db,p.id,await body(req)),201)}
  if(seg[2]==='notes'&&method==='POST'){const b=await body(req),content=clean(b.content,50000);if(!content)fail('Note is empty.');await run(db,'INSERT INTO notes (id,project,content,created) VALUES (?,?,?,?)',uid(),p.id,content,now());await audit(db,p.id,'note.saved',{characters:content.length});return json({ok:true})}
  if(seg[2]==='export'&&method==='GET'){const data=await projectData(db,p,{full:true});data.review_workspace=await readReview(db,p.id);data.audit=await all(db,'SELECT * FROM audit WHERE project=? ORDER BY created,rowid',p.id);await audit(db,p.id,'project.exported',{format:u.searchParams.get('format')||'json'});if(u.searchParams.get('format')==='csv')return new Response(toCsv(data.sources,['id','title','doi','url','authors','year','origin','stage','decision','reason']),{headers:{'Content-Type':'text/csv; charset=utf-8','Content-Disposition':'attachment; filename="evidarium-screening.csv"','Cache-Control':'no-store'}});return new Response(JSON.stringify({schema:'evidarium.project.v1',exported_at:new Date().toISOString(),...data,screening_summary:prismaCounts(data.sources),notice:'Project interchange, not a complete backup: original bytes, full manuscript/review revision histories and independent-screening records are not included. Download originals separately and use Independent review > Record & export for its paginated archive. Imported records do not restore reviewer access or establish scientific verification. Check third-party content rights before sharing.'},null,2),{headers:{'Content-Type':'application/json','Content-Disposition':'attachment; filename="evidarium-project.json"','Cache-Control':'no-store'}})}
  if(seg[2]==='import'&&method==='POST'){return json(await importProject(db,p,await body(req)))}
  if(seg[2]==='files'&&method==='POST'){const b=await body(req);if(!Number.isSafeInteger(b.size)||b.size<1||b.size>MAX_FILE)fail('Files must be between 1 byte and 2 GiB.');const count=await first(db,'SELECT COUNT(*) AS n FROM files WHERE project=?',p.id);if(count.n>=200)fail('This project already contains 200 files.');const usage=await first(db,'SELECT COALESCE(SUM(files.size),0) AS n FROM files JOIN projects ON files.project=projects.id WHERE projects.owner=?',owner);if(usage.n+b.size>8*1024**3)fail('The 8 GiB account storage allowance is reached.');const id=uid(),key=owner+'/'+p.id+'/'+id;const upload=await bucket.createMultipartUpload(key,{httpMetadata:{contentType:clean(b.mime,150)||'application/octet-stream'}});await run(db,'INSERT INTO files (id,project,name,mime,size,key,status,upload_id,parts,created) VALUES (?,?,?,?,?,?,?,?,?,?)',id,p.id,clean(b.name,240).replace(/[\/\\]/g,'_')||'file',clean(b.mime,150)||'application/octet-stream',b.size,key,'uploading',upload.uploadId,'[]',now());return json({id,partSize:PART_SIZE})}
 }
 if(seg[0]==='claims'&&seg[1]&&method==='PATCH'){const c=await first(db,'SELECT * FROM claims WHERE id=?',seg[1]);if(!c)fail('Evidence receipt not found.',404);await projectFor(db,c.project,owner);const b=await body(req);if(!['accepted','rejected','unreviewed'].includes(b.status))fail('Invalid review status.');return json(await commitAuditedChange(db,{project:c.project,table:'claims',id:c.id,before:{status:c.status},after:{status:b.status},action:'claim.reviewed',detail:{claimId:c.id,before:c.status,after:b.status,reviewer:owner}}))}
 if(seg[0]==='sources'&&seg[1]&&seg[2]==='fulltext'&&method==='POST'){const s=await first(db,'SELECT project FROM sources WHERE id=?',seg[1]);if(!s)fail('Source not found.',404);const project=await projectFor(db,s.project,owner);return json(await importOpenArticle({db,bucket,project,owner,sourceId:seg[1],fetcher:ctx.fetcher||fetch}),201)}
 if(seg[0]==='sources'&&seg[1]&&method==='PATCH'){const s=await first(db,'SELECT * FROM sources WHERE id=?',seg[1]);if(!s)fail('Source not found.',404);const p=await projectFor(db,s.project,owner);const b=await body(req);if(!['include','exclude','unknown'].includes(b.decision)||!['title_abstract','full_text','analysis'].includes(b.stage))fail('Choose a valid decision and screening stage.');if(b.decision==='exclude'&&!clean(b.reason,2000))fail('An exclusion reason is required.');const before={decision:s.decision,stage:s.stage,reason:s.reason},after={decision:b.decision,stage:b.stage,reason:clean(b.reason,2000)};return json(await commitAuditedChange(db,{project:p.id,table:'sources',id:s.id,before,after,action:'screening.decision',detail:{sourceId:s.id,previous:before,...after,criteria:p.criteria,reviewer:owner,origin:'human'}}))}
 if(seg[0]==='files'&&seg[1]){
  const f=await first(db,'SELECT * FROM files WHERE id=?',seg[1]);if(!f)fail('File not found.',404);await projectFor(db,f.project,owner);if(f.status==='deleting'&&method!=='DELETE')fail('This file is being deleted. Retry Delete to finish cleanup.',409);
  if(seg[2]==='association'&&seg.length===3)return handleFileAssociation(req,{db,readBody:()=>body(req)},f);
  if(seg[2]==='text'&&method==='GET'){if(!f.extracted)fail('This file has no extracted text.',409);return json(JSON.parse(f.extracted))}
  if(['part','complete','upload-status'].includes(seg[2])){const response=await handleUpload(req,ctx,f,seg[2]);if(response)return response;}
  if(seg.length===2&&method==='DELETE')return json(await deleteOwnedFile(db,bucket,f));
  if(seg.length===2&&method==='GET'){if(['uploading','completing'].includes(f.status))fail('Upload is incomplete.',409);const object=await bucket.get(f.key);if(!object)fail('File content is unavailable.',404);return new Response(object.body,{headers:{'Content-Type':'application/octet-stream','Content-Disposition':'attachment; filename*=UTF-8\'\''+encodeURIComponent(f.name),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}})}
 }
 if(path.startsWith('ai')||path==='chat')fail('Hosted subscription AI is not enabled. The local Evidarium app contains the account connection flow.',409);
 fail('Endpoint not found.',404);
}

export async function recordClaim(db,project,b,origin='human'){
 const statement=clean(b.statement,5000),quote=clean(b.quote,10000),stance=b.stance;
 if(!statement||quote.length<12)fail('Provide a claim and an exact supporting passage of at least 12 characters.');
 if(!['supports','contradicts','context'].includes(stance))fail('Choose supports, contradicts, or context.');
 if(Boolean(b.source_id)===Boolean(b.file_id))fail('Choose exactly one saved source or extracted file.');
 let text='',location='',source=null,file=null;
 if(b.source_id){source=await first(db,'SELECT * FROM sources WHERE id=? AND project=?',b.source_id,project);if(!source)fail('Source not found in this project.',404);text=source.abstract;location='abstract from '+source.origin;}
 else {file=await first(db,'SELECT * FROM files WHERE id=? AND project=?',b.file_id,project);if(!file?.extracted)fail('This file has no extracted text.');const d=JSON.parse(file.extracted);const segment=(d.segments||[]).find(x=>x.location===b.location);if(!segment)fail('Choose an exact extraction location, such as page 1 or text.');text=segment.text;location=segment.location;}
 const start=text.indexOf(quote);if(start<0)fail('That exact passage was not found in the selected evidence. Check the wording and location; no receipt was created.');
 const id=uid(),verification=JSON.stringify({method:'exact substring match',start,end:start+quote.length,checked_at:new Date().toISOString(),file_sha256:file?.sha256||null,scope:'Text presence only. Direction, interpretation, study quality, and scientific truth require review.',origin});
 await run(db,'INSERT INTO claims (id,project,statement,stance,source_id,file_id,location,quote,status,verification,created) VALUES (?,?,?,?,?,?,?,?,?,?,?)',id,project,statement,stance,source?.id||null,file?.id||null,location,quote,'unreviewed',verification,now());await audit(db,project,'claim.recorded',{claimId:id,origin,textMatch:true});return {id,status:'unreviewed',textMatch:true,interpretationVerified:false};
}

async function importProject(db,p,b){
 return importProjectAtomically(db,p,b);
}
