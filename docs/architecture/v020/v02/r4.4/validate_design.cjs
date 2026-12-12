// Run with Node.js from any cwd: node validate_design.cjs
const fs=require('node:fs'),path=require('node:path');
const read=p=>JSON.parse(fs.readFileSync(path.join(__dirname,p),'utf8'));
function validate(d,p,u,prev,q,inventory){
 const ok=(v,m)=>{if(!v)throw Error(m)}, ids=new Set(d.tasks.map(x=>x.id)), nodes=new Map(d.tasks.map(x=>[x.id,x])), prior=new Map(prev.tasks.map(x=>[x.id,x]));
 ok(ids.size===40&&d.tasks.length===40,"40 unique nodes");ok(d.tasks.filter(t=>t.native_issue!==null).length===34,"34 native mappings");ok(new Set(d.tasks.filter(t=>t.native_issue!==null).map(t=>t.native_issue)).size===34,"unique native mappings");
 for(const t of d.tasks){ok(new Set(t.depends_on).size===t.depends_on.length&&t.depends_on.every(x=>ids.has(x)&&x!==t.id),"valid dependencies "+t.id);if(prior.has(t.id))ok(t.native_issue===prior.get(t.id).native_issue&&t.prior_contract.task===t.id,"history mapping");else ok(t.native_issue===null&&t.state==="PROPOSED_NOT_DISPATCHABLE","new mapping not active")}
 let done=new Set(),vis=new Set();function walk(id){ok(!vis.has(id),"cycle");if(done.has(id))return;vis.add(id);nodes.get(id).depends_on.forEach(walk);vis.delete(id);done.add(id)}ids.forEach(walk);
 const ancestors=id=>{let s=new Set();function go(x){for(const y of nodes.get(x).depends_on)if(!s.has(y)){s.add(y);go(y)}}go(id);return s};
 for(const id of ["P01","P02","P03","P04","P05","P06","F03","D03"])for(const b of ["F02","F12","F09","C02","C03"])ok(!ancestors(id).has(b),"unrelated aggregate blocks "+id);
 for(const id of ["F03","D03"])for(const b of ["A04","A05","A06","E01"])ok(ancestors(id).has(b),"admission missing");
 for(const b of ["F02","F03","F04","D03","F12","D02","E02"])ok(ancestors("Z01").has(b),"formal gate lost "+b);
 ok(d.stats.edges===d.tasks.reduce((s,t)=>s+t.depends_on.length,0),"edge count");ok(d.tasks.filter(t=>t.state==="CLOSED_HISTORICAL_SCOPED").length===20,"historical state");
 ok(u.units.length===27&&new Set(u.units.map(x=>x.id)).size===27&&u.units.filter(x=>x.required).length===22&&u.units.filter(x=>x.target_distinct_routes===2).length===15,"pool denominator");
 for(const x of inventory.units){const z=u.units.find(t=>t.id===x.id);ok(z&&z.required===x.required&&JSON.stringify(z.prior_candidate_names)===JSON.stringify(x.candidates),"inventory lost")}
 ok(JSON.stringify(q.unit_gates.map(x=>x.id))===JSON.stringify(u.units.filter(x=>x.required).map(x=>x.id)),"required ID mismatch");
 ok(q.unit_gates.reduce((s,x)=>s+x.gates.length,0)===68&&q.mandatory_frontier_objectives.length===4,"prior gate count");
 ok(p.stages.map(x=>x.id).join()==="ENGINEERING_CALLABLE,AUTHORIZED_EXPLORATORY_USE,RESEARCH_QUALIFIED_ADOPTION","stage contract");
 ok(p.inherit.r43_policy_blob===d.predecessor.policy_blob&&p.blocked_operations.includes("do not retry, split, redirect or delegate"),"policy scope");
 ok(d.transition.authority_grants===false&&d.status==="DESIGN_CANDIDATE_NOT_ACTIVE","activation not allowed");
 return {nodes:ids.size,edges:d.stats.edges,units:u.units.length,required:22,core:4,gate_objects:68};
}
const d=read('TASK_DAG.json'),p=read('USE-POLICY.json'),u=read('CANDIDATE-POOL.json'),prev=read('../r4.3/TASK_DAG.json'),q=read('../r4.3/QUALIFICATION-POLICY.json'),inv=read('../r4.1/ALGORITHM-SUPPLEMENT.json');
console.log(JSON.stringify(validate(d,p,u,prev,q,inv)));
const tests=[["global-F12-barrier",d=>d.tasks.find(t=>t.id==="D03").depends_on.push("F12")],["missing-admission",d=>d.tasks.find(t=>t.id==="F03").depends_on=d.tasks.find(t=>t.id==="F03").depends_on.filter(x=>x!=="A05")],["formal-gate-removal",d=>{for(const t of d.tasks)t.depends_on=t.depends_on.filter(x=>x!=="F12")}],["unreviewed-activation",d=>d.status="ACTIVE_R44"],["cycle",d=>d.tasks.find(t=>t.id==="A01").depends_on.push("P01")]];for(const [name,mut] of tests){const x=JSON.parse(JSON.stringify(d));mut(x);x.stats.edges=x.tasks.reduce((s,t)=>s+t.depends_on.length,0);let rejected=false;try{validate(x,p,u,prev,q,inv)}catch(e){rejected=true;console.log(name+': REJECT '+e.message)}if(!rejected)throw Error('negative accepted '+name);}
