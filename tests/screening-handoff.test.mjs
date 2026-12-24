/** Check the exact records passed to a ranking request without running a model.
 * The injected worker only captures the request and refuses computation. */
import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {createApplication} from '../companion/server.mjs';

test('screening handoff preserves distinct records and human decisions on refusal',async t=>{
 const dataRoot=await mkdtemp(path.join(tmpdir(),'review-handoff-'));
 const requests=[];
 const app=createApplication({dataRoot,worker:({payload})=>{
  requests.push(structuredClone(payload));
  return {promise:Promise.reject(new Error('Ranking unavailable in this installation.')),cancel(){}};
 }});
 t.after(async()=>{await app.close();await rm(dataRoot,{recursive:true,force:true})});
 async function api(route,data,method=data?'POST':'GET'){
  const response=await app.handle(new Request('http://127.0.0.1/api/'+route,{
   method,headers:{'content-type':'application/json'},body:data?JSON.stringify(data):undefined
  }));
  const result=await response.json();
  assert.ok(response.ok,JSON.stringify(result));
  return result;
 }
 const project=await api('projects',{title:'Transit records'});
 const expected=new Map();
 for(const [i,title,decision] of [
  [1,'Weekend services','include'], [2,'Weekend services','exclude'],
  [3,'مواعيد الرحلات','unknown'], [4,'مواعيد الرحلات','unknown']
 ]){
  const doi='10.1234/transit.'+i;
  const [added]=await api('projects/'+project.id+'/sources',{title,doi,abstract:''});
  assert.ok(added.id);
  if(decision!=='unknown'){
   await api('sources/'+added.id,{decision,stage:'title_abstract',
    reason:decision==='exclude'?'Other route':''},'PATCH');
  }
  expected.set(added.id,{title,doi,decision});
 }
 assert.equal(expected.size,4);
 const other=await api('projects',{title:'Separate project'});
 await api('projects/'+other.id+'/sources',{title:'Other record',abstract:''});
 const snapshot=()=>api('projects/'+project.id);
 const before=(await snapshot()).sources;
 const task=await api('tasks',{project:project.id,kind:'screen_rank',args:{stage:'title_abstract'}});
 assert.equal(task.state,'awaiting_approval');
 assert.equal(requests.length,0);
 await api('tasks/'+task.id+'/approve',{});
 let result;
 for(let i=0;i<80;i++){
  result=await snapshot();
  if(result.tasks[0].state==='failed')break;
  await delay(25);
 }
 assert.equal(result.tasks[0].state,'failed');
 assert.match(result.tasks[0].error,/Ranking unavailable/);
 assert.equal(requests.length,1);
 const [sent]=requests;
 assert.equal(sent.command,'tool');
 assert.equal(sent.kind,'screen_rank');
 assert.equal(sent.args.stage,'title_abstract');
 assert.equal(sent.project.sources.length,4);
 assert.deepEqual(new Map(sent.project.sources.map(({id,title,doi,decision})=>[id,{title,doi,decision}])),expected);
 assert.deepEqual(result.sources,before);
});
