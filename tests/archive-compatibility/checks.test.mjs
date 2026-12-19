import test from 'node:test'
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { readFileSync } from 'node:fs'
import { run, check, pinnedURL } from './check.mjs'
import { relay } from './client.mjs'


test('dependency pin, direct TCP binding and embedded wasm verified statically',()=>{
  const nested = createRequire(import.meta.url)
  const source = readFileSync(new URL(import.meta.resolve('tor-js/wasm-base64')), 'utf8')
  assert.match(source, /static async fromNodeSocket\(socket\)/)
  assert.match(source, /atob\(wasmBase64\)/)
  assert.match(source, /TorClient2 as TorClient/)
  assert.match(source, /MemoryStorage: \(\) => MemoryStorage/)
  assert.equal(nested('./package-lock.json').packages['node_modules/tor-js'].version,'0.4.4')
})
test('sockets accept only public IPv4 addresses selected internally',()=>{
  assert.equal(relay('1.1.1.1:443').port,443)
  for(const addr of ['127.0.0.1','192.168.1.1','169.254.169.254','172.17.255.255','100.127.0.3','192.0.2.1','localhost','::1','10.12.34.56','[::ffff:127.0.0.1]','239.1.2.3'])
    assert.throws(()=>relay(addr+':443'))
  for (const port of [0,25,465,587,65536]) assert.throws(()=>relay('1.1.1.1:'+port))
})

function example() {
  return {
    responseHeader:{status:0,params:{
      qin:'mediatype:texts AND (collection:arxiv OR collection:pubmed OR collection:biorxiv) AND (&quot;public libraries&quot;)',
      fields:'identifier,mediatype,collection',rows:1,start:0,wt:'json'}},
    response:{numFound:2,start:0,docs:[
      {collection:['pubmed','journals'],identifier:'pubmed-PMC3222191',mediatype:'texts'}
    ]}
  }
}
async function dummy(first,second,abort=false) {
  const calls=[]
  let closed=false
  const controller = new AbortController()
  const outcome=await run(async()=>({
    ready:async()=>{if (abort) controller.abort()},
    fetch: async (url,init)=>{
      assert.equal(init.method,'GET')
      assert.equal(init.body,undefined)
      calls.push(url)
      return calls.length===1 ? first : second
    },
    close:()=>{closed=true}
  }),controller.signal)
  assert.equal(closed,true)
  return {calls,outcome}
}
test('only the Tor Project check and one pinned HTTPS onion request',async()=>{
  const {calls,outcome}=await dummy(Response.json({IsTor:true,IP:'private'}),Response.json(example()))
  assert.deepEqual(calls,[check,pinnedURL])
  assert.equal(check,'https://check.torproject.org/api/ip')
  assert.equal(new URL(pinnedURL).hostname,'archivep75mbjunhxc6x4j5mwjmomyxb573v42baldlqu56ruil2oiad.onion')
  assert.equal(outcome.stage,'complete')
  assert.equal(outcome.onionChecked,true)
  assert.doesNotMatch(JSON.stringify(outcome),/private|pubmed|onion\/|libraries/)
})
test('failed check never proceeds to onion or ordinary web',async()=>{
  for (const response of [
    Response.json({IsTor:'true'}),Response.redirect('https://example.org/'),
    Response.json({IsTor:true},{status:429}),Response.json({IsTor:false}),
    new Response('a'.repeat(4097),{headers:{'content-type':'application/json'}})
  ]) {
    const {calls,outcome}=await dummy(response)
    assert.deepEqual(calls,[check])
    assert.equal(outcome.torChecked,false)
    assert.equal(outcome.onionChecked,false)
  }
})
test('unrelated and redirected responses cannot count as onion proof',async()=>{
  for(const response of [Response.json({}),Response.redirect('https://example.org/'),Response.json({response:{numFound:2}})]){
    const {calls,outcome}=await dummy(Response.json({IsTor:true}),response)
    assert.equal(outcome.onionChecked,false)
    assert.deepEqual(calls,[check,pinnedURL])
  }
})
test('cancelled during bootstrap',async()=>{
  const {outcome,calls}=await dummy(null,null,true)
  assert.equal(outcome.onionChecked,false)
  assert.deepEqual(calls,[])
})
