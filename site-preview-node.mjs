// Portable Phantom static preview kit: no package install, external requests,
// dynamic code, uploads, development watcher, account or capability.
import {createServer} from 'node:http';
import {openSync,closeSync,fstatSync,readSync,constants} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {dirname,join} from 'node:path';

const MANIFEST_SHA='__PHANTOM_MANIFEST_SHA256__';
const ROOT=dirname(fileURLToPath(import.meta.url));
const LIMIT=256*1024, LIFETIME=30*60*1000, TOTAL_REQUESTS=2000, WINDOW_REQUESTS=120;
const allowed=/^(?:[a-z][a-z0-9-]{0,31}\.html|style\.css|brand\.svg)$/;
const hex=/^[a-f0-9]{64}$/;
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
let port=4173;
if(process.argv.length===4&&process.argv[2]==='--port'&&/^[0-9]{4,5}$/.test(process.argv[3]))port=Number(process.argv[3]);
else if(process.argv.length!==2){console.error('Usage: node preview.mjs [--port 4174]');process.exit(2)}
if(!Number.isInteger(port)||port<1024||port>65535){console.error('Choose a local port 1024–65535.');process.exit(2)}

function readBounded(name,max){
 const fd=openSync(join(ROOT,name),constants.O_RDONLY|(constants.O_NOFOLLOW||0));
 try{
  const s=fstatSync(fd);
  if(!s.isFile()||s.size<1||s.size>max)throw Error('Invalid preview file');
  const bytes=Buffer.alloc(s.size);let offset=0;
  while(offset<bytes.length){const n=readSync(fd,bytes,offset,bytes.length-offset,offset);if(n<=0)throw Error('Truncated preview file');offset+=n}
  if(fstatSync(fd).size!==s.size)throw Error('Preview file changed');
  return bytes
 }finally{closeSync(fd)}
}
const files=new Map();
try{
 if(!hex.test(MANIFEST_SHA))throw Error('Run the exported preview kit, not the source template');
 const raw=readBounded('phantom-manifest.json',LIMIT);
 if(sha(raw)!==MANIFEST_SHA)throw Error('Manifest does not match the exported project');
 const m=JSON.parse(raw.toString('utf8'));
 if(m.format!=='phantom-multipage-static/v3'||m.entry!=='index.html'||!Array.isArray(m.pages)||m.pages.length<2||m.pages.length>5||!Array.isArray(m.files)||m.files.length!==m.pages.length+2)throw Error('Unsupported project');
 const exact=new Set(m.pages.map(p=>p.path));
 if(exact.size!==m.pages.length||!exact.has('index.html')||[...exact].some(p=>typeof p!=='string'||!allowed.test(p)||!p.endsWith('.html')))throw Error('Invalid pages');
 exact.add('style.css');exact.add('brand.svg');
 let sum=0;
 for(const f of m.files){
  if(!f||typeof f.name!=='string'||!exact.delete(f.name)||!allowed.test(f.name)||!Number.isSafeInteger(f.bytes)||f.bytes<1||f.bytes>LIMIT||!hex.test(f.sha256||''))throw Error('Invalid file manifest');
  sum+=f.bytes;if(sum>LIMIT)throw Error('Site exceeds size limit');
  const bytes=readBounded(f.name,f.bytes);
  if(bytes.length!==f.bytes||sha(bytes)!==f.sha256)throw Error('Site file does not match exported bytes');
  files.set(f.name,bytes);
 }
 if(exact.size)throw Error('Missing site files');
}catch(error){console.error('Preview refused: '+String(error.message).slice(0,160));process.exit(1)}
// No runtime file reads after verified startup. Loopback host and exact
// authority only; no request-selected filesystem path or proxy trust.
const authority='127.0.0.1:'+port,origin='http://'+authority;
const headers={
 'Content-Security-Policy':"default-src 'none'; script-src 'none'; connect-src 'none'; style-src 'self'; img-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'",
 'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Cache-Control':'no-store',
 'Cross-Origin-Resource-Policy':'same-origin','Cross-Origin-Opener-Policy':'same-origin',
 'Permissions-Policy':'camera=(), microphone=(), geolocation=(), payment=()'
};
let remaining=TOTAL_REQUESTS,windowStart=Date.now(),windowCount=0,closed=false;
const sockets=new Set();
function stop(){if(closed)return;closed=true;clearTimeout(expiry);server.close();for(const s of sockets)s.end();setTimeout(()=>{for(const s of sockets)s.destroy()},1000).unref()}
function reply(res,status,body,mime='text/plain; charset=utf-8',head=false){
 const data=Buffer.isBuffer(body)?body:Buffer.from(body);
 res.writeHead(status,{...headers,'Content-Type':mime,'Content-Length':data.length});
 res.end(head?undefined:data);
}
const server=createServer({requestTimeout:5000,headersTimeout:5000,keepAliveTimeout:3000,maxHeaderSize:8192},(req,res)=>{
 const head=req.method==='HEAD';
 if(closed||remaining--<=0){reply(res,429,'Preview session ended.',undefined,head);stop();return}
 if(Date.now()-windowStart>=60000){windowStart=Date.now();windowCount=0}
 if(++windowCount>WINDOW_REQUESTS){reply(res,429,'Preview request limit.',undefined,head);return}
 if(req.headers.host!==authority||req.headers.origin&&req.headers.origin!==origin||req.headers['sec-fetch-site']&& !['same-origin','none'].includes(req.headers['sec-fetch-site'])){reply(res,403,'Local preview only.',undefined,head);return}
 if(req.method!=='GET'&&!head){reply(res,405,'Read-only preview.');return}
 const path=req.url==='/'?'index.html':typeof req.url==='string'&&req.url.startsWith('/')?req.url.slice(1):'';
 if(!allowed.test(path)||!files.has(path)){reply(res,404,'Page not available.',undefined,head);return}
 const mime=path.endsWith('.html')?'text/html; charset=utf-8':path==='style.css'?'text/css; charset=utf-8':'image/svg+xml';
 reply(res,200,files.get(path),mime,head)
});
server.maxConnections=16;server.maxHeadersCount=24;
server.on('connection',s=>{sockets.add(s);s.setTimeout(8000,()=>s.destroy());s.on('close',()=>sockets.delete(s))});
server.on('error',()=>{console.error('Local preview could not start. Choose another local port.');process.exitCode=1;stop()});
const expiry=setTimeout(stop,LIFETIME);expiry.unref();
process.on('SIGINT',stop);process.on('SIGTERM',stop);
server.listen(port,'127.0.0.1',()=>console.log('Phantom local preview: '+origin+'/ (30 min max; Ctrl+C to stop)'));
