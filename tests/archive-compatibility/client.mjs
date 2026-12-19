import { isIPv4, createConnection, BlockList } from 'node:net'
import { once } from 'node:events'

// Only the embedded Arti client can request a connection. Refuse non-public,
// malformed or host-name destinations, and close even in-flight connections.
const denied = new BlockList()
for (const [ip,bits] of [
  ['0.0.0.0',8],['10.0.0.0',8],['100.64.0.0',10],['127.0.0.0',8],
  ['169.254.0.0',16],['172.16.0.0',12],['192.0.0.0',24],['192.0.2.0',24],
  ['192.88.99.0',24],['192.168.0.0',16],['198.18.0.0',15],['198.51.100.0',24],
  ['203.0.113.0',24],['224.0.0.0',3]
]) denied.addSubnet(ip,bits)
export function relay(target) {
  const match = /^(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})$/.exec(target)
  if (!match || !isIPv4(match[1]) || denied.check(match[1]) ||
      +match[2]<1 || +match[2]>65535 || [25,465,587].includes(+match[2])) throw new Error('invalid relay')
  return {host:match[1],port:+match[2]}
}

export async function createClient(signal) {
  if (process.platform!=='linux' || process.env.GITHUB_ACTIONS!=='true') throw new Error('offline')
  const {TorClient, ArtiSocket, Log, storage}=await import('tor-js/wasm-base64')
  signal.throwIfAborted()
  const sockets = new Set()
  let closed = false
  const provider = {
    async connect(target) {
      signal.throwIfAborted()
      if (closed || sockets.size>=32) throw new Error('closed')
      const sock=createConnection(relay(target))
      sockets.add(sock)
      sock.once('close',()=>sockets.delete(sock))
      sock.on('error',()=>{})
      try {
        await once(sock,'connect',{signal:AbortSignal.any([signal,AbortSignal.timeout(9500)])})
        if (closed) throw new Error('closed')
        return await ArtiSocket.fromNodeSocket(sock)
      } catch (error) {sock.destroy();throw error}
    },
    close(){
      closed=true
      for(const sock of sockets) sock.destroy()
    }
  }
  return new TorClient({
    log:new Log({rawLog:()=>{},rawLogOnce:()=>{}}), storage:new storage.MemoryStorage(), socketProvider:provider
  })
}
