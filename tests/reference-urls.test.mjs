import test from 'node:test';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {createDB} from '../companion/storage.mjs';
import {handleApi} from '../lib/core.mjs';
import {normalizeReference,parseReferences,exportReferences,bibliographyLabel} from '../lib/references.mjs';

const prefix='https://example.invalid/';
const title='مواعيد القطارات';
const link=prefix+'س'.repeat(690)+'/a%2Fb%3Fc%23d%252F?line=A%26B%3D2#%E7%AB%99';
const canonical=new URL(link).href;
const longField={message:'A bibliographic field is too long.'};
const url=URL=>normalizeReference({title,URL}).url;

test('URL validation preserves encoded delimiters, literal percent escapes and separate destinations',()=>{
 assert.ok(link.length<4000&&canonical.length>4000);
 for(const path of [link,link.replace('%2F','/'),link.replace('%2F','%252F')]){
  const source={id:'test',...normalizeReference({title,type:'article-journal',URL:path})};
  const exact=new URL(path).href;
  assert.equal(source.url,exact);
  assert.equal(url(exact),exact);
  assert.ok(bibliographyLabel(source).includes(exact));
  for(const format of ['csl-json','ris']){
   const file=exportReferences([source],format);
   const [again]=parseReferences(file,format).records;
   assert.equal(again.url,exact);
   assert.equal(JSON.parse(again.metadata).csl.URL,exact);
  }
 }
});

test('plain, encoded and decoded length limits apply before and after URL normalization',()=>{
 const exact=prefix+'x'.repeat(4000-prefix.length);
 assert.equal(url(exact),exact);
 assert.throws(()=>url(exact+'x'),longField);
 assert.throws(()=>url(prefix+'x/../'.repeat(801)),longField);
 const expanded=prefix+'س'.repeat(400)+'x'.repeat(4000-prefix.length-400);
 assert.equal(url(new URL(expanded).href),new URL(expanded).href);
 assert.throws(()=>url(new URL(expanded+'x').href),longField);
 const maximum=prefix+'س'.repeat(1600)+'x'.repeat(10000-prefix.length-9600);
 assert.equal(url(maximum).length,10000);
 assert.equal(url(url(maximum)),url(maximum));
 assert.throws(()=>url(maximum+'x'),longField);
 assert.throws(()=>url(new URL(maximum+'x').href),longField);
});

test('long input cannot gain space by recursive decoding or hide control characters and malformed bytes',()=>{
 for(const suffix of ['%zz','%C0%AF','%E0%A4','%00','%0A','%250D','%7F','%E2%80%AE','\n','\ud800']){
  const raw=canonical+suffix+'tail';
  assert.throws(()=>url(raw),longField);
 }
 assert.throws(()=>url(prefix+'%2541'.repeat(1600)),longField);
 assert.throws(()=>url(prefix+'%2F'.repeat(1400)),longField);
 assert.throws(()=>url('file:///'+canonical.slice(prefix.length)),longField);
 assert.equal(url('javascript:alert(1)'),'');
 assert.equal(url('data:text/plain,hello'),'');
 assert.throws(()=>url({href:link}),/invalid type/);
 assert.throws(()=>parseReferences(JSON.stringify([{title,URL:link,abstract:'س'.repeat(524288)}]),'csl-json'),/1 MiB/);
});

test('offline bibliography downloads, reimport and project restore keep the same URL and screening decision',async t=>{
 const db=createDB(':memory:',fileURLToPath(new URL('../drizzle',import.meta.url)));
 t.after(()=>db.close());
 const call=async(route,data,method=data?'POST':'GET',status=200)=>{
  const response=await handleApi(new Request('https://test.invalid/api/'+route,{
   method,headers:{'content-type':'application/json'},body:JSON.stringify(data)
  }),{db,bucket:{},local:true,user:{userId:'reader'}});
  assert.equal(response.status,status,route);
  return response;
 };
 const create=async()=> 'projects/'+(await (await call('projects',{title:'Schedules'},'POST',201)).json()).id;
 const a=await create();
 const bibliography=a+'/bibliography';
 const body={format:'csl-json',text:JSON.stringify([{title,type:'article-journal',URL:link}])};
 const {sha256}=await (await call(bibliography+'/preview',body)).json();
 const {ids}=await (await call(bibliography+'/import',{...body,sha256},'POST',201)).json();
 await call('sources/'+ids[0].id,{stage:'full_text',decision:'include',reason:'Route verified'},'PATCH');
 for(const format of ['csl-json','ris']){
  const text=await (await call(bibliography+'?format='+format)).text();
  assert.equal(parseReferences(text,format).records[0].url,canonical);
  const repeat=await (await call(bibliography+'/preview',{text,format})).json();
  assert.equal(repeat.duplicates,1);
  assert.equal(repeat.added,0);
  const imported=await (await call(bibliography+'/import',{text,format,sha256:repeat.sha256},'POST',201)).json();
  assert.equal(imported.ids[0].id,ids[0].id);
 }
 const archive=await (await call(a+'/export')).json();
 const b=await create();
 await call(b+'/import',archive);
 const restored=await (await call(b+'/export')).json();
 assert.equal(restored.sources.length,1);
 const [source]=restored.sources;
 assert.equal(source.url,canonical);
 assert.equal(JSON.parse(source.metadata).csl.URL,canonical);
 assert.equal(source.decision,'include');
 assert.equal(source.reason,'Route verified');
 assert.equal((await (await call(b+'/bibliography')).json())[0].URL,canonical);
 const over=structuredClone(archive);
 over.sources[0].url=prefix+'x'.repeat(10001-prefix.length);
 const c=await create();
 await call(c+'/import',over,'POST',400);
 const invalid=structuredClone(archive);
 invalid.sources[0].metadata=JSON.stringify({csl:{title,URL:canonical+'%0A'}});
 await call(c+'/import',invalid,'POST',400);
 const bad={format:'csl-json',text:JSON.stringify([{title:'Valid first record'},{title,URL:canonical+'%C0%AF'}])};
 await call(c+'/bibliography/preview',bad,'POST',400);
 await call(c+'/bibliography/import',{...bad,sha256},'POST',400);
 assert.equal((await (await call(c)).json()).sources.length,0);
});

async function directFixture(t){
 const db=createDB(':memory:',fileURLToPath(new URL('../drizzle',import.meta.url)));
 t.after(()=>db.close());
 async function api(route,data,status=200,method=data?'POST':'GET'){
  const response=await handleApi(new Request('https://test.invalid/api/'+route,{
   method,headers:{'content-type':'application/json'},body:JSON.stringify(data)
  }),{db,bucket:{},local:true,user:{userId:'reader'}});
  const result=await response.json();
  assert.equal(response.status,status,result.error||route);
  return result;
 }
 const project=async()=> 'projects/'+(await api('projects',{title:'Transit schedules'},201)).id;
 const path=await project();
 const add=(data,status)=>api(path+'/sources',data,status);
 const archive=()=>api(path+'/export');
 return {db,api,project,path,add,archive};
}

test('direct sources apply URL bounds before saving any records and keep international links exportable',async t=>{
 const {api,project,path,add,archive}=await directFixture(t);
 const before=await api(path);
 for(const bad of [prefix+'a'.repeat(4001),prefix+'س'.repeat(1700),canonical+'%0A']){
  await add([{title:'Would otherwise have been written'},{title,url:bad}],400);
  assert.deepEqual(await api(path),before);
 }
 const [added]=await add({title,url:link});
 assert.deepEqual(await add({title,url:canonical}),[{...added,duplicate:true}]);
 await add({title:'Unsupported location',url:'javascript:alert(1)'});
 const saved=await archive();
 assert.equal(saved.sources.find(s=>s.id===added.id).url,canonical);
 assert.equal(saved.sources.find(s=>s.id!==added.id).url,null);
 const next=await project();
 await api(next+'/import',saved);
 const exported=await api(next+'/bibliography');
 assert.equal(exported.find(s=>s.title===title).URL,canonical);
 assert.equal(exported.find(s=>s.title!==title).URL,'');
});

test('direct sources use the embedded DOI and reject conflicts before an exclusion can attach to the wrong record',async t=>{
 const {api,path,add,archive}=await directFixture(t);
 const doi='10.9999/fictitious-railway';
 const record={title,metadata:JSON.stringify({csl:{DOI:'https://doi.org/'+doi.toUpperCase(),URL:link,note:'Timetable annotations'}})};
 const before=await api(path);
 for(const invalid of [
  {...record,doi:'10.9999/fictitious-bus'}, {...record,doi:doi+'x'.repeat(300)},
  {title,metadata:JSON.stringify({csl:{DOI:doi+'x'.repeat(300)}})}
 ]){
  await add([{title:'First record'},invalid],400);
  assert.deepEqual(await api(path),before);
 }
 const [added]=await add(record);
 const reason='لا توجد رحلات مسائية';
 await api('sources/'+added.id,{stage:'full_text',decision:'exclude',reason},200,'PATCH');
 assert.deepEqual(await add({title,doi:'DOI: '+doi}),[{...added,duplicate:true}]);
 const saved=await archive();
 assert.equal(saved.sources.length,1);
 assert.equal(saved.sources[0].doi,doi);
 assert.equal(saved.sources[0].url,null);
 assert.equal((await api(path+'/import',saved)).added,0);
 const [restored]=(await archive()).sources;
 assert.equal(restored.id,added.id);
 assert.equal(restored.reason,reason);
 const [exported]=await api(path+'/bibliography');
 assert.equal(exported.DOI,doi);
 assert.equal(exported.URL,canonical);
 assert.equal(exported.note,'Timetable annotations');
});

test('a prior direct entry with its DOI only in metadata cannot split into two records on restore',async t=>{
 const {db,api,path,project,add,archive}=await directFixture(t);
 const doi='10.9999/archived-transit';
 const [added]=await add({title,metadata:JSON.stringify({csl:{DOI:doi}})});
 // Recreate the prior direct-entry layout without changing its screening decision.
 db.raw.prepare("UPDATE sources SET doi=NULL,decision='include' WHERE id=?").run(added.id);
 const file=await archive();
 const before=await api(path);
 await api(path+'/import',file,409);
 assert.deepEqual(await api(path),before);
 assert.deepEqual(await add({title,doi}),[{id:added.id,duplicate:true}]);
 const fresh=await project();
 assert.equal((await api(fresh+'/import',file)).added,1);
 const [restored]=(await api(fresh)).sources;
 assert.equal(restored.doi,doi);
 assert.equal(restored.decision,'include');
});

test('metadata limit measures normalized, serialized records and leaves previous notes readable',async t=>{
 const {db,api,project,path,add,archive}=await directFixture(t);
 const base={title,URL:link,note:''};
 const room=50000-normalizeReference(base).metadata.length;
 const exact={...base,note:'م'.repeat(room)};
 const over={...exact,note:exact.note+'x'};
 assert.equal(normalizeReference(exact).metadata.length,50000);
 assert.throws(()=>normalizeReference(over),/50,000/);
 assert.throws(()=>normalizeReference({...base,note:'"'.repeat(room/2+1)}),/50,000/);
 const bad={format:'csl-json',text:JSON.stringify([{title:'Earlier entry'},over])};
 await api(path+'/bibliography/preview',bad,400);
 await api(path+'/bibliography/import',bad,400);
 await add({title,metadata:JSON.stringify({csl:over})},400);
 assert.equal((await api(path)).sources.length,0);
 const good={format:'csl-json',text:JSON.stringify([exact])};
 const {sha256}=await api(path+'/bibliography/preview',good);
 await api(path+'/bibliography/import',{...good,sha256},201);
 const saved=await archive();
 const next=await project();
 await api(next+'/import',saved);
 assert.equal((await api(next+'/bibliography'))[0].note,exact.note);
 // A previously saved note over the new write limit remains downloadable.
 const legacy=JSON.parse(saved.sources[0].metadata);
 legacy.csl.note=over.note;
 db.raw.prepare('UPDATE sources SET metadata=? WHERE id=?').run(JSON.stringify(legacy),saved.sources[0].id);
 assert.equal((await api(path+'/bibliography'))[0].note,over.note);
});
