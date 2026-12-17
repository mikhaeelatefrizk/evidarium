/** Offline checks for the public companion. Never print manifest contents. */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

function bindings(manifest, label){
  assert.ok(manifest && typeof manifest==='object' && !Array.isArray(manifest) &&
    Object.keys(manifest).length===2 && Object.hasOwn(manifest,'d1') && Object.hasOwn(manifest,'r2') &&
    manifest.d1==='DB' && manifest.r2==='BUCKET',
    label+' must contain only the local DB and BUCKET bindings.');
}

export function checkCompanionRelease(release){
  const {version,runtime,english,arabic}=release;
  bindings(release.manifest,'Source manifest');
  if(Object.hasOwn(release,'builtManifest'))bindings(release.builtManifest,'Generated manifest');
  assert.ok(typeof version==='string' && /^\d+\.\d+\.\d+$/.test(version),'Expected a package release version.');
  assert.ok(runtime===version,'Runtime and package versions differ.');
  for(const [label,html,heading,caption] of [
    ['English',english,'Local edition · Release '+version,'Release '+version+' capacity and scope'],
    ['Arabic',arabic,'النسخة المحلية · الإصدار '+version,'سعة الإصدار '+version+' ونطاقه']
  ]){
    const visible=html.replace(/<!--[\s\S]*?-->/g,'');
    assert.ok(visible.includes('<p class="eyebrow">'+heading+'</p>'),label+' guide release label is stale.');
    assert.ok(visible.includes('<caption>'+caption+'</caption>'),label+' guide capacity caption is stale.');
  }
}

if(import.meta.main){
  const args=process.argv.slice(2);
  assert.ok(!args.length || (args.length===1 && args[0]==='--built'),'Usage: node scripts/check-companion-release.mjs [--built]');
  const read=file=>readFileSync(new URL('../'+file,import.meta.url),'utf8');
  function manifest(file){
    try{return JSON.parse(read(file))}
    catch{throw Error('Missing or invalid '+file)}
  }
  const {VERSION}=await import('../lib/core.mjs');
  const {version}=JSON.parse(read('package.json'));
  checkCompanionRelease({
    version,runtime:VERSION,manifest:manifest('.openai/hosting.json'),
    english:read('public/guide.html'),arabic:read('public/guide-ar.html'),
    ...(args.length?{builtManifest:manifest('dist/.openai/hosting.json')}:{})
  });
  console.log('Companion '+version+' runtime, English and Arabic guides and '+
    (args.length?'source and generated bindings':'source bindings')+' verified.');
}
