// Actual local deterministic agent host. No LLM, external SDK or network.
import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const [python,server,store,claim]=process.argv.slice(2);
assert.equal(createHash('sha256').update(readFileSync(process.execPath)).digest('hex'),'7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c');
const p=spawn(python,[server,'--store',store,'--admission',claim,'mcp'],{stdio:['pipe','pipe','pipe']});
let stderr='';p.stderr.on('data',b=>stderr+=b);
const done=new Promise((resolve,reject)=>{p.on('error',reject);p.on('close',resolve);});
const rl=createInterface({input:p.stdout,crlfDelay:Infinity});const lines=rl[Symbol.asyncIterator]();
const meta={'io.modelcontextprotocol/protocolVersion':'2026-07-28','io.modelcontextprotocol/clientInfo':{name:'audio-kg-local-agent',version:'0.1.0'},'io.modelcontextprotocol/clientCapabilities':{}};
let id=0;const trace=[];
async function rpc(method,params={},override=meta){
  const q={jsonrpc:'2.0',id:++id,method,params:{...params,_meta:override}};
  p.stdin.write(JSON.stringify(q)+'\n');
  const line=await lines.next();assert(!line.done);const r=JSON.parse(line.value);assert.equal(r.id,q.id);trace.push({request:q,response:r});return r;
}
async function tool(name,args){
  const r=await rpc('tools/call',{name,arguments:args});
  assert.equal(r.result.resultType,'complete');
  assert.deepEqual(JSON.parse(r.result.content[0].text),r.result.structuredContent);
  return r.result;
}
try{
 const d=await rpc('server/discover');assert(d.result.supportedVersions.includes('2026-07-28'));
 const l=await rpc('tools/list');assert.equal(l.result.tools.length,6);
 assert.equal((await rpc('ping')).result.resultType,'complete');
 const search=await tool('search',{query:'timing'});const route=search.structuredContent.result.matches[0].route;
 const description=await tool('describe',{route,fixture:'05'});const v=description.structuredContent.result;
 const source=v.sources.find(s=>s.fixture==='05');
 const a={route,fixture:source.fixture,source_sha256:source.source_sha256,request:v.request_template};
 assert.equal((await tool('check',a)).structuredContent.result.plan.state,'EVALUATION_ONLY');
 assert.equal((await tool('plan',a)).structuredContent.result.state,'EVALUATION_ONLY');
 const run=await tool('execute',a);assert.equal(run.structuredContent.result.state,'RENDERED');
 const output_ref=run.structuredContent.result.output_ref;
 const evaluated=await tool('evaluate',{...a,output_ref});assert.equal(evaluated.structuredContent.result.report.quality_status,'PASS');
 const invalid=await tool('execute',{...a,source_sha256:'0'.repeat(64)});assert.equal(invalid.isError,true);
 const missing=await rpc('tools/list',{},{});assert.equal(missing.error.code,-32602);
 const version=await rpc('tools/list',{}, {...meta,'io.modelcontextprotocol/protocolVersion':'1900-01-01'});assert.equal(version.error.code,-32022);
 const nochange=await tool('execute',{});assert.equal(nochange.structuredContent.result.state,'NO_CHANGE');
 assert.equal((await tool('evaluate',{...a,output_ref})).structuredContent.result.report.quality_status,'PASS');
 p.stdin.end();assert.equal(await done,0);assert.equal(stderr,'');
 console.log(JSON.stringify({protocol:'2026-07-28',host:'actual-local-deterministic-agent',node:process.version,trace,output_ref,worker_exit:0}));
}catch(e){p.kill();await done;throw e;}

