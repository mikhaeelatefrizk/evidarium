// Private transport proof. Never forwards a caller-selected host, path, method,
// headers, identifiers or terms. No ordinary HTTP fetch fallback is available.
export const check = 'https://check.torproject.org/api/ip'
const archive = 'https://archivep75mbjunhxc6x4j5mwjmomyxb573v42baldlqu56ruil2oiad.onion/advancedsearch.php'
const query = 'mediatype:texts AND (collection:arxiv OR collection:pubmed OR collection:biorxiv) AND ("public libraries")'
const columns = ['identifier', 'mediatype', 'collection']
const params = new URLSearchParams({q:query})
for (const col of columns) params.append('fl[]', col)
export const pinnedURL = archive + '?' + params + '&rows=1&page=1&output=json'

class Invalid extends Error {}
function requireValid(value, reason) {
  if (!value) throw new Invalid(reason)
}

async function readJson(client, url, signal, max) {
  const r = await client.fetch(url, { signal, method: 'GET', headers: {
    'Accept': 'application/json', 'Accept-Encoding':'identity',
    'Cache-Control':'no-store', 'User-Agent':'Evidarium-Research/1.0'
  } })
  try {
    requireValid(!r.redirected && !r.headers.has('location') && (!r.url || r.url===url), 'redirect')
    requireValid(r.status === 200, 'http-' + r.status)
    requireValid(!r.headers.has('retry-after'), 'busy')
    requireValid(/^application\/json(?:\s*;\s*charset="?utf-8"?)?$/i.test(r.headers.get('content-type')), 'format')
    requireValid((r.headers.get('content-encoding') || 'identity').toLowerCase()==='identity', 'encoding')
    const size = r.headers.get('content-length')
    requireValid(size===null || (!r.headers.has('transfer-encoding') && /^\d{1,8}$/.test(size) && +size<=max), 'size')
    const chunks=[]
    let bytes=0
    for await (const part of r.body) {
      signal.throwIfAborted()
      bytes += part.byteLength
      requireValid(bytes<=max,'size')
      chunks.push(part)
    }
    requireValid(size===null || +size===bytes,'size')
    return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks)))
  } finally {
    if (r.body && !r.body.locked) void r.body.cancel().catch(()=>{})
  }
}

function confirmResult(data) {
  const h = data?.responseHeader, p = h?.params, r = data?.response
  requireValid(h?.status===0 && !data.error && p?.qin?.replaceAll('&quot;', '"')===query &&
    p.fields===columns.join(',') && p.rows===1 && p.start===0 && p.wt==='json', 'wrong-query')
  requireValid(Number.isSafeInteger(r?.numFound) && r.numFound>0 && r.start===0 &&
    Array.isArray(r.docs) && r.docs.length===1,'no-sample')
  const row = r.docs[0]
  requireValid(row?.mediatype==='texts' && typeof row.identifier==='string' &&
    /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(row.identifier) &&
    Array.isArray(row.collection) && row.collection.some(c=>['arxiv','pubmed','biorxiv'].includes(c)), 'sample')
}

// Injection is only for network-free regression tests. The production factory is fixed.
export async function run(create, signal) {
  const started = performance.now()
  const trace = { stage:'load', torChecked:false, onionChecked:false }
  const elapsed = () => Math.round(performance.now()-started)
  let client, abort
  const stopped = new Promise((_, reject)=>{
    abort=()=>reject(new Invalid('timeout-or-cancel'))
    signal.addEventListener('abort', abort, {once:true})
    if (signal.aborted) abort()
  })
  try {
    await Promise.race([stopped, (async()=>{
      signal.throwIfAborted()
      client = await create(signal)
      signal.throwIfAborted()
      trace.stage='bootstrap'
      await client.ready()
      signal.throwIfAborted()
      trace.bootstrapMs=elapsed()
      trace.stage='check'
      const result=await readJson(client, check, signal, 4096)
      requireValid(result?.IsTor===true,'unverified')
      trace.torChecked=true
      trace.checkMs=elapsed()
      signal.throwIfAborted()
      trace.stage='onion'
      confirmResult(await readJson(client,pinnedURL,signal,65536))
      signal.throwIfAborted()
      trace.onionChecked=true
      trace.stage='complete'
    })()])
  } catch(e) {
    trace.reason = e instanceof Invalid ? e.message :
      ['TLS','CONNECTION','BOOTSTRAP','TIMEOUT','HTTP','INTERNAL'].includes(e?.code) ? e.code : 'unavailable'
  } finally {
    signal.removeEventListener('abort', abort)
    client?.close()
  }
  return {...trace, elapsedMs: elapsed()}
}
