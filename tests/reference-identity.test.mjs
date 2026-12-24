import test from 'node:test';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {createDB} from '../companion/storage.mjs';
import {handleApi} from '../lib/core.mjs';

// Exercise the actual companion routes and SQLite migrations. No listener,
// account, network lookup or filesystem database is required.
async function fixture(t){
 const db=createDB(':memory:',fileURLToPath(new URL('../drizzle',import.meta.url)));
 t.after(()=>db.close());
 const call=async(route,data,method=data?'POST':'GET',status=200)=>{
  const response=await handleApi(new Request('https://test.invalid/api/'+route,{
   method,headers:{'content-type':'application/json'},body:JSON.stringify(data)
  }),{db,bucket:{},local:true,user:{userId:'reader'}});
  const value=await response.json();
  assert.equal(response.status,status,value.error);
  return value;
 };
 const project=await call('projects',{title:'Timetable review'},'POST',201);
 const path='projects/'+project.id;
 const add=async source=>(await call(path+'/sources',source))[0];
 const preview=(text,format='csl-json')=>call(path+'/bibliography/preview',{text,format});
 const apply=(text,sha256,format='csl-json')=>call(path+'/bibliography/import',{text,format,sha256},'POST',201);
 return {call,path,add,preview,apply,db};
}

test('a matching title cannot transfer an exclusion to a different report on direct entry',async t=>{
 const {add,call,path}=await fixture(t);
 const paper={title:'Annual timetable',authors:'Transit Group',year:2022};
 const first=await add(paper);
 await call('sources/'+first.id,{stage:'full_text',decision:'exclude',reason:'Before 2023'},'PATCH');
 const next=await add({...paper,year:2024});
 assert.notEqual(next.id,first.id);
 assert.equal(next.duplicate,false);
 assert.deepEqual(await add(paper),{id:first.id,duplicate:true});
 const saved=(await call(path)).sources;
 assert.equal(saved.find(r=>r.id===next.id).decision,'unknown');
 assert.equal(saved.find(r=>r.id===first.id).reason,'Before 2023');
});

test('the preview separates namesakes and explains real repeats within and across bibliography files',async t=>{
 const {preview,apply,call,path}=await fixture(t);
 const title='جدول الرحلات';
 const base={title,type:'article-journal',author:[{literal:'Transit Group'}],issued:{'date-parts':[[2024,1,1]]}};
 const records=[base,{...base,author:[{literal:'Rail Group'}]},
  {...base,issued:{'date-parts':[[2024,1,2]]}},{...base,page:'7–11'},
  {...base,URL:'https://example.invalid/rail'},{...base,abstract:'Night trains only.'},
  {...base,id:'record-2'}, {...base,DOI:'10.99999/train'},
  {...base,DOI:'https://doi.org/10.99999/TRAIN'}, {...base,note:'Local note'}];
 const text=JSON.stringify(records);
 const report=await preview(text);
 assert.equal(report.added,8);
 assert.equal(report.duplicates,2);
 assert.equal(report.entries[1].sameTitle,true);
 assert.equal(report.entries[8].match,'doi');
 assert.equal(report.entries[9].match,'details');
 assert.equal((await call(path)).sources.length,0);
 const result=await apply(text,report.sha256);
 assert.equal(result.added,8);
 assert.equal(result.ids[8].id,result.ids[7].id);
 assert.equal(result.ids[9].id,result.ids[0].id);
 const repeat=await preview(text);
 assert.equal(repeat.added,0);
 assert.equal(repeat.duplicates,10);
 const csl=await call(path+'/bibliography');
 assert.equal(csl.length,8);
 assert.equal((await preview(JSON.stringify(csl))).added,0,'exported internal IDs still identify unchanged records');
});

test('RIS and direct records keep significant title punctuation, long suffixes and author identity',async t=>{
 const {add,preview,apply,call,path}=await fixture(t);
 const prefix='Train '.repeat(180);
 const entries=['Line A+B','Line A-B',prefix+'north',prefix+'south'];
 for(const title of entries)assert.equal((await add({title})).duplicate,false);
 const text=['First group','Second group','First group'].map(name=>
  'TY  - JOUR\nTI  - Transit audit\nAU  - '+name+'\nPY  - 2023\nER  -\n').join('');
 const report=await preview(text,'ris');
 assert.equal(report.added,2);
 assert.equal(report.duplicates,1);
 await apply(text,report.sha256,'ris');
 assert.equal((await preview(text,'ris')).added,0);
 assert.equal((await call(path)).sources.length,6);
});

test('project interchange preserves separate decisions, claim links and manuscript citations for namesakes',async t=>{
 const {call,path,add}=await fixture(t);
 const title='Annual timetable';
 const prior=await add({title,year:2021});
 const body={schema:'evidarium.project.v1',sources:[
  {id:'early',title,year:2022,stage:'full_text',decision:'exclude',reason:'Before cutoff'},
  {id:'late',title,year:2024,stage:'full_text',decision:'include',reason:'In scope'}
 ],claims:[{statement:'Later schedule',source_id:'late',quote:'Two additional trains.'}],
 manuscripts:[{title:'Methods',content:'Compare [S:early] and [S:late, p. 3].'}]};
 assert.equal((await call(path+'/import',body)).added,2);
 const doc=await call(path+'/export');
 assert.equal(doc.sources.length,3);
 const early=doc.sources.find(s=>s.year===2022),late=doc.sources.find(s=>s.year===2024);
 assert.equal(early.decision,'exclude');
 assert.equal(late.decision,'include');
 assert.equal(doc.sources.find(s=>s.id===prior.id).decision,'unknown');
 assert.equal(doc.claims[0].source_id,late.id);
 assert.equal(doc.manuscripts[0].content,'Compare [S:'+early.id+'] and [S:'+late.id+', p. 3].');
 const replay=await call('projects',{title:'Replay'},'POST',201);
 assert.equal((await call('projects/'+replay.id+'/import',doc)).added,3);
 const copied=await call('projects/'+replay.id+'/export');
 assert.equal(copied.claims[0].source_id,copied.sources.find(s=>s.year===2024).id);
});

test('project interchange refuses to collapse two source decisions even when identifiers match',async t=>{
 const {call,path}=await fixture(t);
 const before=await call(path);
 for(const doi of ['','10.99999/report']){
  const source={title:'Station report',doi};
  const body={schema:'evidarium.project.v1',sources:[
   {...source,id:'north',decision:'exclude',reason:'Out of scope'},
   {...source,id:'south',decision:'include',reason:'In scope'}
  ],claims:[{statement:'Southern service',source_id:'south',quote:'One train.'}]};
  const refused=await call(path+'/import',body,'POST',400);
  assert.match(refused.error,/Two imported references/);
  assert.deepEqual(await call(path),before);
 }
});

test('a full bibliography of long namesakes rechecks in batches of compact IDs',async t=>{
 const {preview,apply,db}=await fixture(t);
 const title='س'.repeat(1900);
 const rows=Array.from({length:200},(_,i)=>({title,author:[{literal:'Group '+i}]}));
 const text=JSON.stringify(rows);
 const initial=await preview(text);
 assert.equal(initial.added,200);
 await apply(text,initial.sha256);
 const sizes=[],prepare=db.prepare.bind(db);
 db.prepare=sql=>{
  const statement=prepare(sql);
  if(!sql.includes('json_each'))return statement;
  return {bind(...args){
   const ids=JSON.parse(args.at(-1));
   assert.ok(ids.every(id=>id.length<100));
   sizes.push(ids.length);
   return statement.bind(...args);
  }};
 };
 const repeat=await preview(text);
 assert.equal(repeat.duplicates,200);
 assert.equal(sizes.reduce((total,n)=>total+n,0),200);
 assert.ok(sizes.length<10&&Math.max(...sizes)<=32);
});

test('matching uses stored URLs even when encoding a valid non-Latin path expands its length',async t=>{
 const {preview,apply}=await fixture(t);
 const url='https://example.invalid/'+'س'.repeat(690);
 const first={title:'مواعيد القطارات',URL:url};
 const text=JSON.stringify([first,{...first,URL:url+'ب'}]);
 const report=await preview(text);
 assert.equal(report.added,2);
 await apply(text,report.sha256);
 assert.equal((await preview(text)).duplicates,2);
});
