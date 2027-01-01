const test=require("node:test"),assert=require("node:assert/strict");
const {search,MAX_RESULTS}=require("./judge-work-search.js");
const A="a".repeat(64),B="b".repeat(64),C="c".repeat(64),D="d".repeat(64),E="e".repeat(64);
const state={history_scope:A, chat_threads:[{id:"main",title:"Conversation"},{id:"t1",title:"Coastal studies"},{id:"t2",title:"Garden website"}],runs:{
 research:{state:"complete",thread_id:"t1",result:{sha256:B,topic:"Coastal trees",content:"- [S1] Mangrove restoration — Example (2025). Crossref, bibliographic metadata; <https://doi.org/10.1234/fixture1>\n- [S2] Tidal marshes — Example (2024). Europe PMC, bibliographic metadata; <https://europepmc.org/article/MED/123>",report:{format:"phantom-evidence-report/v1",source_register_sha256:B,sha256:C,markdown:"Saved comparison of resilience estimates."}}},
 build:{state:"complete",thread_id:"t2",result:{project:{title:"A garden",files:{"index.html":"<h1>Rose garden</h1>","style.css":"body { color: green; }","../secret.txt":"invalid file"}},manifest:{files:[{name:"index.html",sha256:D},{name:"style.css",sha256:E},{name:"../secret.txt",sha256:E}]}}},
 web:{state:"unavailable",result:{title:"Hidden failed fixture",content:"should not be searched",sha256:D}}
},images:[{id:"1".repeat(32),thread_id:"t2",name:"layout.jpg",sha256:E}]};
test("find exact retained citation with actual source digest and conversation label",()=>{
 const m=search(state,"10.1234/fixture1",A).matches.find(x=>x.reference==="S1");
 assert.equal(m.thread,"Coastal studies");assert.equal(m.sha256,B);assert.equal(m.view,"source");assert.match(m.excerpt,/Crossref, bibliographic metadata/);assert.equal(m.provenance,"Saved citation S1");
});
test("find real project file text and filename; no path guessing",()=>{
 assert.deepEqual(search(state,"rose garden",A).matches.map(x=>[x.kind,x.file,x.sha256]),[["build","index.html",D]]);
 assert.equal(search(state,"style.css",A).matches[0].view,"source");
 assert.equal(search(state,"invalid file",A).total,0);
 assert.equal(search(state,"Hidden failed",A).total,0);
});
test("saved work can be found by originating chat label; image names only",()=>{
 const found=search(state,"garden website",A).matches;
 assert.ok(found.some(x=>x.file==="style.css"));assert.ok(found.some(x=>x.image==="1".repeat(32)));
 const image=search(state,"layout.jpg",A).matches[0];assert.equal(image.provenance,"Saved image filename · no OCR");assert.equal(image.sha256,E);
 assert.equal(search(state,"image pixels",A).total,0);
});
test("wrong scope and missing scope never index, no chat text or synthetic results",()=>{
 for(const scope of [B,null,"bad"]) assert.deepEqual(search(state,"garden",scope),{matches:[],total:0});
 assert.equal(search({...state,chat_turns:[{answer:"unrelated chat"}]},"unrelated",A).total,0);
});
test("retained report must bind exact register and synthesis must bind exact packet",()=>{
 assert.equal(search(state,"resilience estimates",A).matches[0].view,"report");
 const next=structuredClone(state);next.runs.research.result.report.source_register_sha256=E;
 assert.equal(search(next,"resilience estimates",A).total,0);
 next.runs.research.result.synthesis={format:"phantom-evidence-report/v1",source_register_sha256:B,packet_sha256:C,sha256:D,markdown:"Original organized evidence."};
 assert.equal(search(next,"organized evidence",A).total,0);
 next.runs.research.result.synthesis_option={packet_sha256:C};
 assert.equal(search(next,"organized evidence",A).matches[0].view,"synthesis");
});
test("bounded results, exact text only, no remote or generated content",()=>{
 let rows=Array.from({length:50},(_,i)=>"- [S"+(i+1)+"] test lead "+i+" — Synthetic").join("\n");
 const next={history_scope:A,runs:{research:{state:"complete",result:{sha256:B,content:rows,topic:"test"}}}};
 const data=search(next,"test",A);assert.equal(data.matches.length,MAX_RESULTS);assert.ok(data.total>MAX_RESULTS);
 assert.equal(search(next,"<script>alert(1)</script>",A).total,0);
});
