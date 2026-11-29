// Build a bounded, deterministic context from the released candidate KG using its existing validator.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const here=path.dirname(fileURLToPath(import.meta.url));
const root=path.resolve(process.argv[2]??path.join(here,'../..'));
const {loadKG}=await import(pathToFileURL(path.join(root,'tests/integration/prepare-llm-bundle.mjs')).href);
const k=loadKG(root),policy=JSON.parse(fs.readFileSync(path.join(here,'knowledge-policy.json'),'utf8'));
const selected=new Set();
function walk(id){if(selected.has(id))return;const r=k.records.get(id);assert.equal(r?.type,'Claim');assert.equal(r.status,'CANDIDATE');selected.add(id);for(const e of k.edges)if(e.from===id&&e.type==='requires')walk(e.to);}
for(const s of Object.values(policy))for(const id of s.roots)walk(id);
const roots=new Set(Object.values(policy).flatMap(x=>x.roots));
const claims={};
for(const id of [...selected].sort()){
 const r=k.records.get(id),c=k.records.get(r.context);assert.equal(c.type,'Context');
 const sources=new Map();for(const e of k.edges.filter(e=>e.from===id&&e.type==='supported_by')){const ev=k.records.get(e.to);assert.equal(ev.type,'Evidence');for(const sid of ev.sources){const s=k.records.get(sid);assert.equal(s.type,'Source');assert.equal(s.rights,'UNKNOWN_NO_IMPORT');sources.set(sid,{ref:sid,locator:s.anchor.file+':'+s.anchor.line,rights:s.rights});}}
 assert.ok(sources.size);
 const cases=[];
 if(roots.has(id)){
  const g=[...k.records.entries()].find(([,g])=>g.type==='CaseGroup'&&g.claim===id);assert.ok(g);
  for(const [vid,v] of k.records)if(v.type==='CaseView'&&v.group===g[0]){
   assert.equal(v.evidenceKind,'SYNTHETIC_EXPECTED_NOT_OBSERVED');const b=k.bindings.filter(b=>b.view===vid&&b.role==='PRIMARY_TARGET');assert.equal(b.length,1);assert.equal(b[0].claim,id);
   cases.push({ref:vid,direction:v.direction,polarity:v.polarity,role:v.polarity==='NEGATIVE'?'REJECTED_OR_UNSUPPORTED_NOT_FACT':'SCOPED_POSITIVE_SYNTHETIC',question:v.question,answer:v.example?.expectedResult??v.example?.viewSpecificWitness??v.example?.scenario,explanation:v.explanation});
  }
  assert.deepEqual(cases.map(v=>v.direction+'/'+v.polarity).sort(),['FORWARD/NEGATIVE','FORWARD/POSITIVE','REVERSE/NEGATIVE','REVERSE/POSITIVE']);
 }
 claims[id]={owner:r.owner,status:r.status,statement:r.statement,condition:c.condition,limits:r.limits,sources:[...sources.values()],requires:k.edges.filter(e=>e.from===id&&e.type==='requires').map(e=>e.to).sort(),cases};
}
const out={format:'audio-kg-music-context/1',status:'CANDIDATE_ONLY_NOT_ACCEPTED',acceptedClaims:0,kgBase:k.cov.base,kgTree:k.cov.tree,validatedOwners:k.cov.modules.map(x=>x.owner),policySha256:createHash('sha256').update(fs.readFileSync(path.join(here,'knowledge-policy.json'))).digest('hex'),policy,claims};
fs.writeFileSync(process.argv[3]??path.join(here,'knowledge-context.json'),JSON.stringify(out,null,2)+'\n');
console.log(JSON.stringify({owners:out.validatedOwners.length,roots:roots.size,closure:selected.size,cases:Object.values(claims).reduce((a,c)=>a+c.cases.length,0),acceptedClaims:0}));
