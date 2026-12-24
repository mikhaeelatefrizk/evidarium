import test from 'node:test';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {createDB} from '../companion/storage.mjs';
import {handleApi} from '../lib/core.mjs';

const citation = {title:'جدول القطارات — نشرة خيالية', doi:'10.9999/fictional-timetable'};
const screening = {stage:'full_text', decision:'exclude', reason:'هذه النشرة ليوم السبت فقط.'};
const packet = sources => ({schema:'evidarium.project.v1', sources});

async function fixture(t) {
  const db = createDB(':memory:', fileURLToPath(new URL('../drizzle', import.meta.url)));
  t.after(() => db.close());
  const call = (route, method='GET', data, database=db) => handleApi(new Request('https://test.invalid/api/'+route, {
    method, body:JSON.stringify(data), headers:{'content-type':'application/json'}
  }), {db:database, bucket:{}, user:{userId:'reader'}, local:true});
  async function create(title) {
    return 'projects/'+(await (await call('projects', 'POST', {title})).json()).id;
  }
  const target = await create('Destination');
  const read = async () => (await call(target)).json();
  const restore = (file, database) => call(target+'/import', 'POST', file, database);
  async function reject(file, status) {
    const before = await read();
    const response = await restore(file);
    assert.equal(response.status, status, await response.clone().text());
    assert.deepEqual(await read(), before, 'rejected handoff changed the destination');
    assert.equal(db.raw.prepare('SELECT count(*) n FROM reference_locks').get().n, 0);
  }
  return {db, call, create, target, read, restore, reject};
}

test('a matching DOI cannot discard a different decision, stage or reason during project handoff', async t => {
  const {call, create, target, read, reject, restore} = await fixture(t);
  const origin = await create('Original');
  const [saved] = await (await call(origin+'/sources', 'POST', citation)).json();
  assert.equal((await call('sources/'+saved.id, 'PATCH', screening)).status, 200);
  const [local] = await (await call(target+'/sources', 'POST', {...citation, doi:'https://doi.org/'+citation.doi.toUpperCase()})).json();
  await call(origin+'/sources', 'POST', {title:'Monday supplement'});
  const draft = await (await call(origin+'/manuscripts', 'POST', {title:'Review'})).json();
  assert.equal((await call(origin+'/manuscripts/'+draft.id, 'PUT',
    {title:draft.title, revision:1, content:'Saturday [S:'+saved.id+'].'})).status, 200);
  const file = await (await call(origin+'/export')).json();
  assert.equal(file.manuscripts.length, 1);
  assert.equal(file.manuscripts[0].content, 'Saturday [S:'+saved.id+'].');
  for (const change of [{decision:'include'}, {stage:'analysis'}, {reason:'تفسير آخر'}]) {
    assert.equal((await call('sources/'+local.id, 'PATCH', {...screening, ...change})).status, 200);
    await reject(file, 409);
  }
  assert.equal((await call('sources/'+local.id, 'PATCH', screening)).status, 200);
  const response = await restore(file);
  assert.equal(response.status, 200, await response.clone().text());
  assert.equal((await response.json()).added, 1);
  const result = await read();
  assert.equal(result.sources.length, 2);
  const reused = result.sources.find(s => s.id === local.id);
  for (const [key,value] of Object.entries(screening)) assert.equal(reused[key], value);
  const exported = await (await call(target+'/export')).json();
  assert.equal(exported.manuscripts[0].content, 'Saturday [S:'+local.id+'].');
});

test('distinct incoming IDs cannot be mapped onto one report or an ambiguous destination', async t => {
  const {reject, db, target} = await fixture(t);
  const first = {id:'one', ...citation, ...screening};
  const second = {...first, id:'two', doi:'DOI: '+first.doi.toUpperCase(), decision:'include'};
  for (const pair of [[first, second], [second, first]]) await reject(packet(pair), 400);
  const insert = db.raw.prepare('INSERT INTO sources (id,project,title,doi,origin,created) VALUES (?,?,?,?,?,1)');
  for (const id of ['first','second']) insert.run(id, target.split('/')[1], citation.title, citation.doi, 'manual');
  await reject(packet([citation]), 409);
});

test('reject conflicting DOI fields and invalid screening values instead of silently changing them', async t => {
  const {reject, restore, read} = await fixture(t);
  const metadata = DOI => JSON.stringify({csl:{title:citation.title, DOI}});
  for (const invalid of [
    {metadata:metadata('10.9999/another')}, {decision:'excluded'}, {stage:'final'}, {decision:null},
    {decision:'exclude'}, {decision:'exclude', reason:' \t '},
  ]) await reject(packet([{title:'Valid first record'}, {...citation, ...invalid}]), 400);
  const embedded = metadata('https://doi.org/'+citation.doi.toUpperCase());
  assert.equal((await restore(packet([{title:citation.title, metadata:embedded}]))).status, 200);
  const [result] = (await read()).sources;
  assert.equal(result.doi, citation.doi);
  assert.equal(result.stage, 'title_abstract');
  assert.equal(result.decision, 'unknown');
  const retry = await restore(packet([{...citation, metadata:embedded}]));
  assert.equal(retry.status, 200);
  assert.equal((await retry.json()).added, 0);
});

test('a concurrent screening edit prevents the complete restore from committing', async t => {
  const {db, read, restore} = await fixture(t);
  assert.equal((await restore(packet([{...citation, ...screening}]))).status, 200);
  const before = await read();
  const concurrent = {...db, batch(statements) {
    db.raw.prepare('UPDATE sources SET reason=? WHERE id=?').run('تعديل لاحق', before.sources[0].id);
    return db.batch(statements);
  }};
  const changes = {...packet([{title:'Separate record'}, {...citation, ...screening}]), notes:[{content:'Another note'}]};
  assert.equal((await restore(changes, concurrent)).status, 409);
  before.sources[0].reason = 'تعديل لاحق';
  assert.deepEqual(await read(), before);
});

test('an international bibliography can be retried in bounded batches without losing the last conflict', async t => {
  const {db, restore, read} = await fixture(t);
  const sources = Array.from({length:1000}, (_, i) => ({
    id:'timetable-'+i, title:'Horario '+i, doi:'10.9999/fictional-'+i,
    ...screening, reason:'وقت الرحلة '.repeat(50)+i,
  }));
  const data = packet(sources);
  assert.equal((await restore(data)).status, 200);
  const before = await read();
  const batches = [];
  const measured = {...db, batch(statements) {
    batches.push(statements.length);
    return db.batch(statements);
  }};
  const repeat = await restore(data, measured);
  assert.equal(repeat.status, 200, await repeat.clone().text());
  assert.equal((await repeat.json()).added, 0);
  assert.deepEqual((await read()).sources, before.sources);
  sources.at(-1).reason += ' — مسار آخر';
  const after = await read();
  assert.equal((await restore(data, measured)).status, 409);
  assert.deepEqual(await read(), after);
  assert.deepEqual(batches, [2, 2]);
});

test('project notes remap only citations in prose, including locators in bilingual text', async t => {
  const {call, create, restore, read} = await fixture(t);
  const from = await create('Notes');
  const [s] = await (await call(from+'/sources','POST',citation)).json();
  const tag='[S:'+s.id+', page 3]';
  const text='الجدول '+tag+'\r\n\nExample: `'+tag+'`\n~~~\n'+tag+'\n~~~';
  const backup = await (await call(from+'/export')).json();
  backup.notes=[{content:text}];
  const res=await restore(backup);
  assert.equal(res.status,200,await res.clone().text());
  const project=await read();
  const id=project.sources[0].id;
  assert.notEqual(id,s.id);
  assert.equal(project.notes[0].content,text.replace(s.id,id));
});

test('oversize remapped note causes a rollback before committing any imported record', async t => {
  const {reject}=await fixture(t);
  const file=packet([{id:'temp',...citation}]);
  const citationText='[S:temp]';
  file.notes=[{content:'x'.repeat(50000-citationText.length-1)+' '+citationText}];
  await reject(file,400);
});

test('restoring an overlong encoded URL cannot leave an unreadable bibliography',async t=>{
  const {reject}=await fixture(t);
  for (const tail of ['س'.repeat(1700),'x'.repeat(4001)]) {
    await reject(packet([{id:'one',title:'Other arrival'},{id:'two',...citation,url:'https://example.invalid/'+tail}]),400);
  }
});
