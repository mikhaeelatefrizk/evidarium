import {test} from 'node:test';
import assert from 'node:assert/strict';
import {checkCompanionRelease} from '../scripts/check-companion-release.mjs';

const manifest={d1:'DB',r2:'BUCKET'};
const release={
  version:'0.8.8',runtime:'0.8.8',manifest,
  english:'<p class="eyebrow">Local edition · Release 0.8.8</p><caption>Release 0.8.8 capacity and scope</caption>',
  arabic:'<p class="eyebrow">النسخة المحلية · الإصدار 0.8.8</p><caption>سعة الإصدار 0.8.8 ونطاقه</caption>'
};

test('companion checks work before and after a local framework build',()=>{
  checkCompanionRelease(release);
  checkCompanionRelease({...release,builtManifest:{r2:'BUCKET',d1:'DB'}});
});
test('source and generated bindings reject project associations or drift without printing identifiers',()=>{
  for(const key of ['manifest','builtManifest']){
    for(const invalid of [null,{},[],{d1:'DB'},{...manifest,r2:'OTHER'},{...manifest,d1:'OTHER'},
      {...manifest,project_id:'synthetic-private-value'},{...manifest,project_id:null},{...manifest,deploy:true}]){
      assert.throws(()=>checkCompanionRelease({...release,[key]:invalid}),error=>{
        assert.match(error.message,key==='manifest'?/Source manifest/:/Generated manifest/);
        assert.doesNotMatch(error.message,/synthetic-private-value/);
        return true;
      });
    }
  }
});
test('a stale runtime or package version cannot pass',()=>{
  assert.throws(()=>checkCompanionRelease({...release,runtime:'0.8.0'}),/Runtime/);
  assert.throws(()=>checkCompanionRelease({...release,version:'0.8'}),/package release/);
  assert.throws(()=>checkCompanionRelease({...release,version:'0.8.9',runtime:'0.8.9'}),/guide release label/);
});
test('both visible release labels and capacity captions must match the package',()=>{
  for(const language of ['english','arabic']){
    const html=release[language];
    const stale=html.replace('0.8.8','0.8.0')+'<!--'+html+'-->';
    assert.throws(()=>checkCompanionRelease({...release,[language]:stale}),/guide release label/);
    const caption=html.replace(/0\.8\.8(?=[^<]*<\/caption>)/,'0.8');
    assert.throws(()=>checkCompanionRelease({...release,[language]:caption}),/capacity caption/);
  }
});
