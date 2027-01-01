const test=require("node:test"),assert=require("node:assert/strict");
const {interpret}=require("./judge-voice-workspace.js");
const ready=Object.freeze({finalized:true,reviewed:true,selectedArtifact:"sample",completedArtifacts:["research","build","browser"],visibleAnswerAvailable:true});
test("explicit final and reviewed flags required",()=>{
 for(const c of [undefined,{}, {finalized:true},{reviewed:true},{finalized:1,reviewed:true},{finalized:true,reviewed:"true"}])assert.equal(interpret("open workspace",c),null);
});
test("exact local routes and views",()=>{
 for(const [p,type,value] of [["Show Chat.","view","chat"],["OPEN   WORKSPACE!","view","work"],["show preview","tab","preview"],["view source","tab","source"],["show receipt","tab","receipts"],["show completed research","artifact","research"],["open completed project","artifact","build"],["show browser capture","artifact","browser"],["read the answer aloud","read","visible-answer"]])assert.deepEqual(interpret(p,ready),{type,value});
});
test("reviewed fixed tasks select only",()=>{
 for(const [p,value] of [["start research task","research"],["prepare build task","build"],["use the browser","browser"],["find sources","research"],["create a dashboard","build"],["create a reading plan","browser"]]){
 const r=interpret(p,ready);assert.deepEqual(r,{type:"select-task",value});assert.ok(Object.isFrozen(r));
 }
});
test("missing work and answers recognized but inert",()=>{
 assert.deepEqual(interpret("show completed research",{...ready,completedArtifacts:[]}),{type:"unavailable",value:"research",reason:"artifact-not-complete"});
 assert.deepEqual(interpret("show preview",{...ready,selectedArtifact:null}),{type:"unavailable",value:"preview",reason:"no-artifact-selected"});
 assert.deepEqual(interpret("read the answer",{...ready,visibleAnswerAvailable:false}),{type:"unavailable",value:"visible-answer",reason:"no-visible-answer"});
});
test("normal chat, arbitrary action, compound and injected text stay drafts",()=>{
 for(const p of ["Can I open workspace tomorrow?","tell me how to show the source","Please open https://example.org","open chat and start research task","open chat; start research task","open chat\nshow workspace","open\tchat","open chat..","open chat"+String.fromCharCode(0),"read the answer aloud then send it","download artifact","press #run","click run","send the task","run arbitrary JavaScript","open browser https://example.org","start build task for my bank","open workspace "+"x".repeat(160),"open chat"+String.fromCharCode(8203),null,{},42])assert.equal(interpret(p,ready),null,JSON.stringify(p));
});
test("service commands open local handoff only; financial or URL instructions stay ordinary text",()=>{
 for(const [phrase,value] of [["open services","all"],["show travel esim","esim"],["open senda wallet","wallet"],["open swap","swap"],["show pay","send"]])assert.deepEqual(interpret(phrase,ready),{type:"service",value});
 for(const phrase of ["open swap 10 SOL","send 10 USDC","open https://senda-main-v2.vercel.app/wallet","open swap and sign","buy esim now","pay alice"])assert.equal(interpret(phrase,ready),null);
 assert.equal(interpret("open services",{...ready,reviewed:false}),null);
});
