import test from 'node:test';import assert from 'node:assert/strict';import {mkdtemp,rm,readFile,mkdir,writeFile} from 'node:fs/promises';import os from 'node:os';import path from 'node:path';import {fileURLToPath} from 'node:url';import {createHash} from 'node:crypto';
import {handleApi,PART_SIZE} from '../lib/core.mjs';import {createDB,createBucket} from '../companion/storage.mjs';import {parseReferences,exportReferences} from '../lib/references.mjs';import {renderManuscript} from '../lib/manuscripts.mjs';import {uploadFile} from '../lib/upload-client.mjs';import {handleUpload} from '../lib/upload-recovery.mjs';
async function fixture(t){const root=await mkdtemp(path.join(os.tmpdir(),'evidarium-writing-')),db=createDB(path.join(root,'db.sqlite'),fileURLToPath(new URL('../drizzle',import.meta.url))),bucket=createBucket(path.join(root,'files'));t.after(async()=>{db.close();await rm(root,{recursive:true,force:true})});const ctx={db,bucket,user:{userId:'alice'}},call=(route,method='GET',body,owner='alice',headers={})=>handleApi(new Request('https://test.invalid/api/'+route,{method,headers:{'content-type':'application/json',...headers},...(body!==undefined?{body:JSON.stringify(body)}:{})}),{...ctx,user:owner?{userId:owner}:null});const project=await(await call('projects','POST',{title:'Writing workflow'})).json();return {root,db,bucket,ctx,call,project};}
const csl=[{id:'example',type:'article-journal',title:'A measured result',author:[{family:'Rizk',given:'Mikhaeel'},{literal:'Research consortium'}],issued:{'date-parts':[[2024,6,12]]},'container-title':'Journal of Test Evidence',volume:'12',issue:'2',page:'10-18',DOI:'https://doi.org/10.1234/Example',URL:'https://example.org/paper',abstract:'A measured outcome was observed in the independent sample.'}];
const ris='TY  - JOUR\r\nTI  - A measured result\r\nAU  - Rizk, Mikhaeel\r\nAU  - Research consortium\r\nPY  - 2024\r\nDO  - 10.1234/Example\r\nAB  - A measured outcome\r\n      continued on the next line.\r\nJO  - Journal of Test Evidence\r\nVL  - 12\r\nSP  - 10\r\nEP  - 18\r\nER  -\r\n';
test('BibTeX keeps venue and degree provenance after a saved library export',async t=>{
 const {call,project}=await fixture(t),route='projects/'+project.id+'/bibliography';
 const records=[
  {type:'thesis',title:'An unspecified thesis'},
  {type:'thesis',title:'A graduate thesis',genre:"Master's thesis",publisher:'Example University'},
  {type:'paper-conference',title:'A presented paper','container-title':'Proceedings of A & B'},
  {type:'chapter',title:'A book chapter','container-title':'Handbook',publisher:'Books',ISBN:'9781234567890'},
  {type:'article-journal',title:'A journal paper','container-title':'Journal',ISSN:'1234-5678',
   author:[{given:'Eli',family:'Example',suffix:'Jr.'},{literal:'Cities and Towns'}]},
  {type:'report',title:'An issued report',publisher:'Review Council'}
 ];
 const body={format:'csl-json',text:JSON.stringify(records)};
 const preview=await(await call(route+'/preview','POST',body)).json();
 assert.equal(preview.added,records.length);
 const saved=await call(route+'/import','POST',{...body,sha256:preview.sha256});
 assert.equal(saved.status,201);
 const response=await call(route+'?format=bibtex');
 assert.equal(response.status,200);
 const bib=await response.text(),entries=bib.split('\n\n');
 assert.equal(entries.length,records.length);
 assert.doesNotMatch(bib,/@phdthesis/i);
 const entry=title=>entries.find(text=>text.includes('title = {'+title+'}'));
 assert.match(entry(records[0].title),/^@misc\{[^]*howpublished = \{Thesis\}/);
 assert.match(entry(records[1].title),/howpublished = \{Master's thesis\}/);
 assert.match(entry(records[2].title),/^@inproceedings\{[^]*booktitle = \{Proceedings of A \\& B\}/);
 assert.match(entry(records[3].title),/^@incollection\{[^]*booktitle = \{Handbook\}/);
 assert.match(entry(records[3].title),/isbn = \{9781234567890\}/);
 assert.match(entry(records[4].title),/author = \{Example, Jr\., Eli and \{Cities and Towns\}\}/);
 assert.match(entry(records[4].title),/journal = \{Journal\}/);
 assert.match(entry(records[4].title),/issn = \{1234-5678\}/);
 assert.match(entry(records[5].title),/^@techreport\{[^]*institution = \{Review Council\}/);
 const round=await(await call(route)).json();
 assert.equal(round.find(c=>c.title===records[1].title).genre,records[1].genre);
});
test('RIS THES does not imply a doctoral degree and new BibTeX fields stay escaped',()=>{
 const raw='TY  - THES\nTI  - Study\nPY  - 2025\nER  -\n';
 const thesis={id:'record',...parseReferences(raw,'ris').records[0]};
 assert.match(exportReferences([thesis],'bibtex'),/^@misc\{[^]*howpublished = \{Thesis\}/);
 const source={type:'thesis',title:'Research',genre:'Thesis }\n@article{x, title={test}} & \\input{file}'};
 const record={id:'sample',...parseReferences(JSON.stringify([source]),'csl-json').records[0]};
 const bib=exportReferences([record],'bibtex');
 assert.equal(bib.split('\n').filter(line=>line.startsWith('@')).length,1);
 assert.match(bib,/howpublished = \{Thesis \\\} @article\\\{/);
 assert.match(bib,/\\& \\textbackslash/);
});
test('RIS publication numbers follow their form, including conference ISBN and repeated SN',()=>{
 const raw='TY  - CPAPER\nTI  - Workshop\nT2  - Proceedings\nSN  - ISBN-13: 978-0-306-40615-7\nSN  - ISSN 0378-5955\nAU  - Example, Eli, Jr.\nER  -\n';
 const {records,warnings}=parseReferences(raw,'ris');
 assert.deepEqual(warnings,[]);
 const item={...records[0],id:'conference'};
 const exported=exportReferences([item],'ris');
 assert.match(exported,/AU  - Example, Eli, Jr\.\r\n/);
 assert.match(exported,/SN  - 978-0-306-40615-7\r\nSN  - 0378-5955\r\n/);
 const reimported=parseReferences(exported,'ris').records[0];
 const csl=JSON.parse(reimported.metadata).csl;
 assert.equal(csl.ISBN,'978-0-306-40615-7');
 assert.equal(csl.ISSN,'0378-5955');
 assert.deepEqual(csl.author,[{family:'Example',given:'Eli',suffix:'Jr.'}]);
 const bib=exportReferences([reimported],'bibtex');
 assert.match(bib,/author = \{Example, Jr\., Eli\}/);
 assert.match(bib,/isbn = \{978-0-306-40615-7\}/);
 assert.match(bib,/issn = \{0378-5955\}/);
 assert.match(bib,/booktitle = \{Proceedings\}/);
});
test('RIS metadata retains explicit thesis designations without guessing or changing article titles',()=>{
 const raw="TY  - THES\nTI  - R&D, and its limits\nM3  - Master's thesis\nA1  - Example, , III\nER  -\n";
 const {records,warnings}=parseReferences(raw,'ris');
 assert.deepEqual(warnings,[]);
 const exported=exportReferences([{...records[0],id:'work'}],'ris');
 assert.match(exported,/M3  - Master's thesis\r\n/);
 const round=parseReferences(exported,'ris').records[0];
 const fields=JSON.parse(round.metadata).csl;
 assert.equal(fields.genre,"Master's thesis");
 assert.equal(fields.author[0].suffix,'III');
 assert.equal(fields.title,'R&D, and its limits');
 assert.match(exportReferences([round],'bibtex'),/howpublished = \{Master's thesis\}/);
 const ambiguous=parseReferences(raw.replace('M3  -',"M3  - PhD thesis\nM3  -"),'ris');
 assert.ok(ambiguous.warnings.some(w=>w.includes('M3')));
 assert.match(exportReferences(ambiguous.records,'bibtex'),/howpublished = \{Thesis\}/);
 const long=raw.replace("Master's thesis",'x'.repeat(3001));
 assert.throws(()=>parseReferences(long,'ris'),/too long/);
 const hostile={title:'Record',type:'thesis',genre:'Test\nER  -\nTY  - JOUR\nTI  - Wrong'};
 const escaped=exportReferences(parseReferences(JSON.stringify([hostile]),'csl-json').records,'ris');
 assert.equal(parseReferences(escaped,'ris').records.length,1);
});
test('RIS ambiguous identifiers are flagged without overriding clear ones',()=>{
 const raw='TY  - BOOK\nTI  - Book\nSN  - 0-8044-2957-X\nSN  - ISBN 0378-5955\nSN  - 9780306406157\nSN  - anything else\nER  -\n';
 const {records,warnings}=parseReferences(raw,'ris');
 const fields=JSON.parse(records[0].metadata).csl;
 assert.equal(fields.ISBN,'0-8044-2957-X');
 assert.ok(!fields.ISSN);
 assert.ok(warnings.some(w=>w.includes('SN')));
 assert.ok(warnings.some(w=>w.includes('multiple ISBN')));
 const article=parseReferences('TY  - JOUR\nTI  - Article\nSN  - 2434-561X\nER  -\n','ris');
 assert.equal(JSON.parse(article.records[0].metadata).csl.ISSN,'2434-561X');
});
test('BibTeX key collisions leave existing unrelated keys unchanged',()=>{
 const records=['x-y','xy','xy2','XY','xy','!!!','α'].map((id,i)=>({id,title:'Entry '+i}));
 const bib=exportReferences(records,'bibtex');
 const keys=[...bib.matchAll(/^@misc\{([^,]+),/gm)].map(m=>m[1]);
 assert.equal(keys.length,records.length);
 assert.equal(new Set(keys.map(key=>key.toLowerCase())).size,records.length);
 assert.equal(keys[0],'evxy');
 assert.equal(keys[2],'evxy2');
 assert.equal(exportReferences(records,'bibtex'),bib);
});
test('RIS import handles CRLF, multiple authors and continuation lines without guessing names',()=>{const {records}=parseReferences(ris,'ris');assert.equal(records[0].doi,'10.1234/example');assert.equal(records[0].year,2024);assert.match(records[0].abstract,/outcome\ncontinued/);const meta=JSON.parse(records[0].metadata).csl;assert.deepEqual(meta.author,[{family:'Rizk',given:'Mikhaeel'},{literal:'Research consortium'}]);assert.equal(meta.page,'10-18');assert.equal(meta['container-title'],'Journal of Test Evidence');});
test('malformed imports fail as a whole and unsafe URLs are not executable metadata',()=>{assert.throws(()=>parseReferences(ris.replace('ER  -',''),'ris'),/missing ER/);assert.throws(()=>parseReferences(JSON.stringify([...csl,{title:''}]),'csl-json'),/no title/);assert.throws(()=>parseReferences('{}','csl-json'),/array/);assert.throws(()=>parseReferences(JSON.stringify(Array(201).fill(csl[0])),'csl-json'),/200/);assert.throws(()=>parseReferences('x'.repeat(1024**2+1),'ris'),/1 MiB/);assert.equal(parseReferences(JSON.stringify([{...csl[0],URL:'javascript:alert(1)'}]),'csl-json').records[0].url,'');});
test('CSL fields survive export and BibTeX/RIS cannot inject records through text',()=>{const source={id:'source-1',...parseReferences(JSON.stringify(csl),'csl-json').records[0]},round=JSON.parse(exportReferences([source],'csl-json'))[0];assert.deepEqual(round.author,csl[0].author);assert.deepEqual(round.issued,csl[0].issued);assert.equal(round['container-title'],csl[0]['container-title']);assert.equal(round.DOI,'10.1234/example');const bad={...source,title:'Bad }\n@article{evil, title={x}} & \\input{secret}'};const bib=exportReferences([bad],'bibtex');assert.equal(bib.split('\n').filter(x=>x.startsWith('@')).length,1);assert.match(bib,/\\textbackslash/);const output=exportReferences([{...source,title:'a\nER  -\nTY  - BOOK'}],'ris');assert.equal(output.split('\r\n').filter(x=>x==='ER  -').length,1);});
test('reference preview/import is explicit, duplicates preserve decisions and metadata round trips',async t=>{const {call,project}=await fixture(t),route='projects/'+project.id+'/bibliography',body={text:JSON.stringify(csl),format:'csl-json'};const preview=await(await call(route+'/preview','POST',body)).json();assert.equal(preview.added,1);assert.equal((await(await call('projects/'+project.id)).json()).sources.length,0);assert.equal((await call(route+'/import','POST',{...body,sha256:'wrong'})).status,409);assert.equal((await call(route+'/import','POST',{...body,sha256:preview.sha256})).status,201);let data=await(await call('projects/'+project.id)).json();const id=data.sources[0].id;await call('sources/'+id,'PATCH',{stage:'full_text',decision:'exclude',reason:'Wrong population'});const second=await(await call(route+'/preview','POST',body)).json();assert.equal(second.duplicates,1);await call(route+'/import','POST',{...body,sha256:second.sha256});data=await(await call('projects/'+project.id)).json();assert.equal(data.sources.length,1);assert.equal(data.sources[0].reason,'Wrong population');const refs=await(await call(route)).json();assert.deepEqual(refs[0].author,csl[0].author);assert.equal((await call(route,'GET',undefined,'bob')).status,404);assert.equal((await call(route+'/preview','POST',body,'alice',{origin:'https://other.invalid'})).status,403);});
test('draft save, cross-tab conflict, history and citation preview use actual stored references',async t=>{const {call,project}=await fixture(t),prefix='projects/'+project.id;const [source]=await(await call(prefix+'/sources','POST',{title:'Known study',doi:'10.1234/example',authors:'Example author',year:2024})).json();const draft=await(await call(prefix+'/manuscripts','POST',{title:'Thesis chapter'})).json();const content='# Finding\n\nAn observation [S:'+source.id+'].\n\n- First\n- Second';const saved=await call(prefix+'/manuscripts/'+draft.id,'PUT',{title:draft.title,content,revision:1});assert.equal(saved.status,200);assert.equal((await saved.json()).revision,2);assert.equal((await call(prefix+'/manuscripts/'+draft.id,'PUT',{title:'Stale',content:'Overwrite',revision:1})).status,409);const history=await(await call(prefix+'/manuscripts/'+draft.id+'/revisions')).json();assert.deepEqual(history.map(r=>r.revision),[2,1]);const preview=await(await call(prefix+'/manuscripts/'+draft.id+'/preview','POST',{title:draft.title,content})).json();assert.equal(preview.references[0].id,source.id);assert.match(preview.html,/observation \[1\]/);assert.match(preview.html,/<ul><li>First<\/li><li>Second<\/li><\/ul>/);assert.deepEqual(preview.issues,[]);assert.equal((await call(prefix+'/manuscripts/'+draft.id,'GET',undefined,'bob')).status,404);const md=await(await call(prefix+'/manuscripts/'+draft.id+'/export?format=markdown')).text();assert.match(md,/## References/);assert.match(md,/Known study/);const matches=await(await call(prefix+'/retrieve?q=observation&kind=manuscript')).json();assert.equal(matches.results[0].id,draft.id);});
test('simultaneous draft saves accept exactly one and retain consistent revision/audit records',async t=>{const {call,project,db}=await fixture(t),prefix='projects/'+project.id+'/manuscripts',d=await(await call(prefix,'POST',{title:'Concurrent draft'})).json();const results=await Promise.all(['one','two'].map(content=>call(prefix+'/'+d.id,'PUT',{title:d.title,content,revision:1})));assert.deepEqual(results.map(r=>r.status).sort(),[200,409]);assert.equal(db.raw.prepare('SELECT COUNT(*) n FROM manuscript_revisions WHERE document=?').get(d.id).n,2);assert.equal(db.raw.prepare("SELECT COUNT(*) n FROM audit WHERE action='manuscript.saved'").get().n,1);});
test('retained draft revisions are bounded and restoring text creates a new revision',async t=>{const {call,project}=await fixture(t),prefix='projects/'+project.id+'/manuscripts',d=await(await call(prefix,'POST',{title:'History'})).json();for(let revision=1;revision<=52;revision++)assert.equal((await call(prefix+'/'+d.id,'PUT',{title:d.title,content:'Version '+revision,revision})).status,200);const list=await(await call(prefix+'/'+d.id+'/revisions')).json();assert.equal(list.length,50);assert.equal(list.at(-1).revision,4);assert.equal((await call(prefix+'/'+d.id+'/revisions/1')).status,404);const older=await(await call(prefix+'/'+d.id+'/revisions/4')).json();const restored=await(await call(prefix+'/'+d.id,'PUT',{title:older.title,content:older.content,revision:53})).json();assert.equal(restored.revision,54);assert.equal(restored.content,'Version 3');});
test('print rendering escapes HTML and identifies missing/excluded citations without claiming support',()=>{const source={id:'known',title:'<img src=x onerror=alert(1)>',authors:'A',decision:'exclude'},result=renderManuscript({title:'<script>alert(1)</script>',content:'## <script>bad()</script>\nText [S:known] [S:missing]\n```\n</code><script>bad()</script>\n```'},[source]);assert.doesNotMatch(result.html,/<script>|<img/);assert.match(result.html,/&lt;script&gt;/);assert.equal(result.issues.length,2);assert.match(result.notice,/not scientific support/);});
test('project interchange retains drafts and bibliographic fields and remaps source citations',async t=>{const {call,project}=await fixture(t),p='projects/'+project.id;const b={text:JSON.stringify(csl),format:'csl-json'},preview=await(await call(p+'/bibliography/preview','POST',b)).json();await call(p+'/bibliography/import','POST',{...b,sha256:preview.sha256});const source=(await(await call(p)).json()).sources[0],d=await(await call(p+'/manuscripts','POST',{title:'Portable draft'})).json();await call(p+'/manuscripts/'+d.id,'PUT',{title:d.title,content:'Finding [S:'+source.id+']',revision:1});const exported=await(await call(p+'/export')).json();assert.equal(exported.manuscripts[0].edit_token,undefined);const other=await(await call('projects','POST',{title:'Restored project'})).json();assert.equal((await call('projects/'+other.id+'/import','POST',exported)).status,200);const restored=await(await call('projects/'+other.id+'/export')).json();assert.notEqual(restored.sources[0].id,source.id);assert.match(restored.manuscripts[0].content,new RegExp(restored.sources[0].id));assert.deepEqual(JSON.parse(restored.sources[0].metadata).csl.author,csl[0].author);});
test('screening ledger retains prior stages and reasons when records advance',async t=>{const {call,project}=await fixture(t),p='projects/'+project.id,[s]=await(await call(p+'/sources','POST',{title:'Screened study'})).json();await call('sources/'+s.id,'PATCH',{stage:'title_abstract',decision:'include',reason:''});await call('sources/'+s.id,'PATCH',{stage:'full_text',decision:'exclude',reason:'Wrong outcome'});const report=await(await call(p+'/screening-ledger')).json();assert.equal(report.stage_counts.title_abstract.include,1);assert.equal(report.stage_counts.full_text.exclude,1);assert.equal(report.rows.find(r=>r.stage==='full_text').reason,'Wrong outcome');assert.match(report.notice,/not additive PRISMA/);const csv=await(await call(p+'/screening-ledger?format=csv')).text();assert.match(csv,/Wrong outcome/);});
test('interrupted multipart upload resumes only missing parts and preserves original bytes',async t=>{const {call,project,ctx}=await fixture(t),bytes=Buffer.alloc(PART_SIZE+17,65),file=new File([bytes],'dataset.bin'),created=await(await call('projects/'+project.id+'/files','POST',{name:file.name,size:file.size})).json(),first=bytes.subarray(0,PART_SIZE);assert.equal((await handleApi(new Request('https://test.invalid/api/files/'+created.id+'/part?n=1',{method:'PUT',body:first,headers:{'x-part-sha256':createHash('sha256').update(first).digest('hex')}}),ctx)).status,200);const sent=[];await uploadFile({file,project:project.id,fileId:created.id,fetcher:async(url,options)=>{if(options.method==='PUT')sent.push(url);return handleApi(new Request('https://test.invalid'+url,options),ctx)}});assert.deepEqual(sent,['/api/files/'+created.id+'/part?n=2']);const actual=Buffer.from(await(await call('files/'+created.id)).arrayBuffer());assert.deepEqual(actual,bytes);assert.equal((await call('files/'+created.id+'/complete','POST',{})).status,200);assert.equal((await call('files/'+created.id+'/upload-status','GET',undefined,'bob')).status,404);});
test('resume rejects changed original bytes before sending any new part',async t=>{const {call,project,ctx}=await fixture(t),bytes=Buffer.alloc(PART_SIZE+2,65),created=await(await call('projects/'+project.id+'/files','POST',{name:'data.bin',size:bytes.length})).json(),chunk=bytes.subarray(0,PART_SIZE);await handleApi(new Request('https://test.invalid/api/files/'+created.id+'/part?n=1',{method:'PUT',body:chunk,headers:{'x-part-sha256':createHash('sha256').update(chunk).digest('hex')}}),ctx);bytes[0]=66;let writes=0;await assert.rejects(uploadFile({file:new File([bytes],'data.bin'),project:project.id,fileId:created.id,fetcher:(url,options)=>{if(options.method==='PUT')writes++;return handleApi(new Request('https://test.invalid'+url,options),ctx)}}),/differs/);assert.equal(writes,0);});
test('concurrent different upload parts are retained and completion recovers after database interruption',async t=>{const {call,project,ctx,db,bucket}=await fixture(t),bytes=Buffer.alloc(PART_SIZE+7,67),f=await(await call('projects/'+project.id+'/files','POST',{name:'parallel.bin',size:bytes.length})).json();const responses=await Promise.all([1,2].map(n=>{const b=bytes.subarray((n-1)*PART_SIZE,n*PART_SIZE);return handleApi(new Request('https://test.invalid/api/files/'+f.id+'/part?n='+n,{method:'PUT',body:b,headers:{'x-part-sha256':createHash('sha256').update(b).digest('hex')}}),ctx)}));assert.deepEqual(responses.map(r=>r.status),[200,200]);const stored=db.raw.prepare('SELECT * FROM files WHERE id=?').get(f.id),parts=db.raw.prepare('SELECT part_number AS partNumber,etag FROM upload_parts WHERE file=? ORDER BY part_number').all(f.id);await bucket.resumeMultipartUpload(stored.key,stored.upload_id).complete(parts);db.raw.prepare("UPDATE files SET status='completing' WHERE id=?").run(f.id);assert.equal((await call('files/'+f.id+'/complete','POST',{})).status,200);assert.deepEqual(Buffer.from(await(await call('files/'+f.id)).arrayBuffer()),bytes);assert.equal((await(await call('projects/'+project.id)).json()).audit.filter(e=>e.action==='file.stored').length,1);});
test('old upload manifests recover outside schema migration without changing part hashes',async t=>{const root=await mkdtemp(path.join(os.tmpdir(),'evidarium-migrate-'));t.after(()=>rm(root,{recursive:true,force:true}));const old=path.join(root,'old');await mkdir(old);const {readdir}=await import('node:fs/promises');const migrations=fileURLToPath(new URL('../drizzle',import.meta.url));for(const name of await readdir(migrations))if(name.endsWith('.sql')&&name<'0006')await writeFile(path.join(old,name),await readFile(path.join(migrations,name)));const filename=path.join(root,'db');let db=createDB(filename,old);db.raw.prepare('INSERT INTO files(id,project,name,mime,size,key,status,upload_id,parts,created) VALUES (?,?,?,?,?,?,?,?,?,?)').run('file','project','old.bin','application/octet-stream',3,'key','uploading','upload',JSON.stringify([{partNumber:1,size:3,etag:'etag',sha256:'old-checked-hash'}]),1);db.close();db=createDB(filename,migrations);try{assert.equal(db.raw.prepare('SELECT COUNT(*) n FROM upload_parts').get().n,0);await handleUpload(new Request('https://test.invalid/api/files/file/upload-status'),{db},db.raw.prepare('SELECT * FROM files WHERE id=?').get('file'),'upload-status');const part=db.raw.prepare('SELECT * FROM upload_parts WHERE file=?').get('file');assert.equal(part.sha256,'old-checked-hash');assert.equal(part.state,'complete');assert.equal(part.size,3)}finally{db.close()}});
test('manuscript deletion removes history and search content and foreign projects cannot access drafts',async t=>{const {call,project,db}=await fixture(t),prefix='projects/'+project.id,d=await(await call(prefix+'/manuscripts','POST',{title:'Deletable draft'})).json();await call(prefix+'/manuscripts/'+d.id,'PUT',{title:d.title,content:'Distinctivechromosome paragraph',revision:1});const other=await(await call('projects','POST',{title:'Other project'})).json();assert.equal((await call('projects/'+other.id+'/manuscripts/'+d.id)).status,404);assert.equal((await call(prefix+'/manuscripts/'+d.id,'DELETE',undefined,'bob')).status,404);assert.equal((await call(prefix+'/manuscripts/'+d.id,'DELETE')).status,200);assert.equal(db.raw.prepare('SELECT COUNT(*) n FROM manuscript_revisions WHERE document=?').get(d.id).n,0);assert.equal((await(await call(prefix+'/retrieve?q=Distinctivechromosome')).json()).results.length,0);});
test('simultaneous reference imports cannot create duplicate sources',async t=>{const {call,project}=await fixture(t),p='projects/'+project.id+'/bibliography',body={text:JSON.stringify(csl),format:'csl-json'},preview=await(await call(p+'/preview','POST',body)).json();const results=await Promise.all([1,2].map(()=>call(p+'/import','POST',{...body,sha256:preview.sha256})));assert.deepEqual(results.map(r=>r.status).sort(),[201,409]);assert.equal((await(await call('projects/'+project.id)).json()).sources.length,1);});

test('Arabic manuscript presentation keeps research content and references intact',()=>{
 const sources=[{id:'known',title:'Original English research title عنوان أصلي',authors:'Original author',year:2024,doi:'10.1234/original',decision:'exclude'},{id:'missing-metadata',title:'Untouched title'}];
 const fence=String.fromCharCode(96).repeat(3),document={title:'A researcher title عنوان الباحث',content:['Original finding نتيجة أصلية [S:known] [S:missing-metadata] [S:unknown]','','# Original heading','','- Original list item','',fence,'const original = "<value>";',fence].join('\n')};
 const before=structuredClone({document,sources}),arabic=renderManuscript(document,sources,'ar'),english=renderManuscript(document,sources);
 assert.match(arabic.html,/<html lang="ar" dir="rtl">/);assert.match(arabic.html,/<h2>المراجع<\/h2>/);assert.doesNotMatch(arabic.html,/<h2>References<\/h2>|Author not recorded|Date not recorded/);
 assert.match(arabic.html,/Original finding نتيجة أصلية \[1\] \[2\] \[S:unknown\]/);assert.match(arabic.html,/Original English research title عنوان أصلي/);assert.match(arabic.html,/const original = &quot;&lt;value&gt;&quot;;/);
 assert.deepEqual(arabic.references.map(r=>r.id),['known','missing-metadata']);assert.equal(arabic.issues.length,2);assert.match(arabic.issues[0],/يستشهد بسجل مستبعد/);assert.match(arabic.notice,/لا تثبت الدعم العلمي/);assert.match(arabic.markdown,/## المراجع/);
 assert.match(english.html,/<html lang="en" dir="ltr">/);assert.match(english.markdown,/## References/);assert.match(english.notice,/not scientific support/);assert.deepEqual({document,sources},before);
 assert.equal(renderManuscript(document,sources,'"><script>alert(1)</script>').html,english.html);
});

test('numbered citations keep the locator on each occurrence and count only prose',()=>{
 const sources=[{id:'example',title:'Code only',decision:'exclude'},{id:'study',title:'A report'},{id:'second',title:'Another report'}];
 const example=['  ````md','[S:example] [F:file, 9] [S:missing]','```','[S:study]','````still code','[S:second]','`````  '].join('\r\n');
 const content=[example,'# Result [S:study, p. 3, fig. 2]','- Also [S:second] and [S:study, القسم ٥].','`[S:missing]` or ``a ` [F:file, 12]`` then [S:study, A & <B>].'].join('\r\n');
 for(const locale of ['en','ar']){
  const rendered=renderManuscript({title:'Chapter',content},sources,locale);
  assert.deepEqual(rendered.references.map(r=>r.id),['study','second']);
  assert.deepEqual(rendered.issues,[]);
  assert.ok(rendered.markdown.includes(example+'\r\n# Result [1, p. 3, fig. 2]'));
  assert.match(rendered.html,/<pre><code>\[S:example\] \[F:file, 9\] \[S:missing\]/);
  assert.match(rendered.html,/Also \[2\] and \[1, القسم ٥\]/);
  assert.match(rendered.html,/\[S:missing\]` or ``a ` \[F:file, 12\]`` then \[1, A &amp; &lt;B&gt;\]/);
 }
});

test('an unclosed fence cannot swallow the Markdown bibliography or change the draft',()=>{
 const content='Result [S:study, § 2].\n  ~~~~text\n~~~\n```\n[S:missing] [F:file, 9]';
 const draft={title:'Chapter',content};
 const result=renderManuscript(draft,[{id:'study',title:'Known report'}]);
 assert.equal(result.issues.length,1);
 assert.match(result.issues[0],/unclosed code fence/);
 assert.match(result.markdown,/\[F:file, 9\]\n~~~~\n\n## References\n\n1\. .*Known report/);
 assert.match(result.html,/<\/code><\/pre><section><h2>References/);
 assert.equal(draft.content,content);
});

test('project imports update only complete prose citations in drafts and messages',async t=>{
 const {call,project}=await fixture(t),prefix='projects/'+project.id;
 const example='~~~md\r\n[S:old, page 1] [F:file, 9]\r\n~~~\r\n`[S:old]` [S:old, unfinished\r\n';
 const content=example+'Finding [S: old , p. 4, table 2].';
 const data={schema:'evidarium.project.v1',sources:[{id:'old',title:'Study',abstract:'Recorded text.'}],manuscripts:[{title:'Chapter',content}],messages:[{role:'user',content}]};
 assert.equal((await call(prefix+'/import','POST',data)).status,200);
 const restored=await(await call(prefix+'/export')).json();
 const id=restored.sources[0].id,expected=example+'Finding [S: '+id+' , p. 4, table 2].';
 assert.equal(restored.manuscripts[0].content,expected);
 assert.ok(restored.messages.some(m=>m.content===expected));
 const route=prefix+'/manuscripts/'+restored.manuscripts[0].id;
 const source=await(await call(route+'/export?format=source')).json();
 assert.equal(source.content,expected);
 assert.deepEqual(source.citation_report.references.map(r=>r.id),[id]);
 assert.deepEqual(source.citation_report.issues,[]);
 const markdown=await(await call(route+'/export?format=markdown')).text();
 assert.ok(markdown.includes(example+'Finding [1, p. 4, table 2].'));
 const checked=await(await call(prefix+'/check-citations','POST',{text:expected})).json();
 assert.deepEqual(checked.references.map(r=>[r.id,r.location,r.status]),[[id,'p. 4, table 2','abstract_available']]);
});

test('citation checks cover a full draft and count only prose against the 200-token limit',async t=>{
 const {call,project}=await fixture(t),route='projects/'+project.id+'/check-citations';
 const token='[S:missing, p. 7]',example='~~~\n'+token.repeat(205)+'\n~~~\n';
 const text=example.padEnd(200000-token.length,'x')+token;
 const result=await(await call(route,'POST',{text})).json();
 assert.equal(result.limit_reached,false);
 assert.deepEqual(result.references.map(r=>r.citation),[token]);
 assert.equal(result.issues,1);
 const capped=await(await call(route,'POST',{text:example+token.repeat(200)+'[S:another]'})).json();
 assert.equal(capped.limit_reached,true);
 assert.deepEqual(capped.references.map(r=>r.id),['missing']);
 assert.equal((await call(route,'POST',{text:text+'x'})).status,400);
});

test('concurrent draft creation cannot exceed the project limit or leave orphan history',async t=>{
 const {call,project,db}=await fixture(t),prefix='projects/'+project.id;
 const manuscripts=Array.from({length:19},(_,i)=>({title:'Chapter '+i,content:''}));
 assert.equal((await call(prefix+'/import','POST',{schema:'evidarium.project.v1',sources:[],manuscripts})).status,200);
 const responses=await Promise.all(['First','Second'].map(title=>call(prefix+'/manuscripts','POST',{title})));
 assert.deepEqual(responses.map(r=>r.status).sort(),[201,400]);
 assert.equal((await(await call(prefix+'/manuscripts')).json()).length,20);
 assert.equal(db.raw.prepare('SELECT COUNT(*) n FROM manuscript_revisions').get().n,20);
 assert.equal(db.raw.prepare("SELECT COUNT(*) n FROM audit WHERE action='manuscript.created'").get().n,1);
});
test('manuscript preview and presentation exports accept locale without changing saved data or source interchange',async t=>{
 const {call,project}=await fixture(t),prefix='projects/'+project.id;
 const [source]=await(await call(prefix+'/sources','POST',{title:'An unchanged reference',authors:'Same author',year:2025})).json();
 const draft=await(await call(prefix+'/manuscripts','POST',{title:'Original manuscript title عنوان أصلي'})).json(),route=prefix+'/manuscripts/'+draft.id,content='Finding from the saved study [S:'+source.id+'].';
 assert.equal((await call(route,'PUT',{title:draft.title,content,revision:1})).status,200);
 const before=await(await call(route)).json(),preview=await(await call(route+'/preview','POST',{title:draft.title,content,locale:'ar'})).json();
 assert.match(preview.html,/<html lang="ar" dir="rtl">/);assert.equal(preview.references[0].id,source.id);assert.match(preview.html,/Finding from the saved study \[1\]/);
 const html=await(await call(route+'/export?format=html&locale=ar')).text(),md=await(await call(route+'/export?format=markdown&locale=ar')).text();
 assert.match(html,/<h2>المراجع<\/h2>/);assert.match(md,/## المراجع/);assert.match(md,/An unchanged reference/);
 const canonical=await(await call(route+'/export?format=source')).json(),requestedArabic=await(await call(route+'/export?format=source&locale=ar')).json();
 assert.deepEqual(requestedArabic,canonical);assert.equal(canonical.schema,'evidarium.manuscript.v1');assert.equal(canonical.content,content);assert.equal(canonical.citation_report.references[0].id,source.id);
 assert.deepEqual(await(await call(route)).json(),before);
 assert.match(await(await call(route+'/export?format=html')).text(),/<html lang="en" dir="ltr">/);
});
