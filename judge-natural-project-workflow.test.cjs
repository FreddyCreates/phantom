const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs");
const {buildRequest,projectIntent,interpret,draftProjectChange}=require("./judge-voice-workspace.js");
const project={scope:"s",thread:"thread1",sameThread:true,version:2,sha:"a".repeat(64),editable:true,files:["index.html","style.css","about.html"]};
const ctx={finalized:true,reviewed:true,project};
test("natural creation uses actual existing reviewed build classification, not a model chat",()=>{
 for(const phrase of ["Build me a website for a fictional bicycle shop","Please create a static app for inventory","Could you make a landing page for a bookstore?","Design a dashboard for local events"])
  assert.deepEqual(buildRequest(phrase),{mode:"single",description:phrase});
 assert.deepEqual(buildRequest("Build me a full website for a fictional bookstore"),{mode:"multipage",description:"Build me a full website for a fictional bookstore"});
 for(const phrase of ["Can you code?","How do I build a website for a shop?","Build me a website","Build me a website for me","Build a website with https://example.invalid","Tell me about websites","Send money","Build a website "+ "x".repeat(1600)])assert.equal(buildRequest(phrase),null,phrase);
});
test("local view and file selection binds exact retained project and requires review",()=>{
 for(const [phrase,value] of [["Open the project preview","preview"],["Show project files","source"],["Show project version history","receipts"]]){
  const intent=interpret(phrase,ctx);assert.equal(intent.type,"project-view");assert.equal(intent.value,value);assert.equal(intent.sha,project.sha);assert.equal(intent.version,2);
 }
 const file=projectIntent("Inspect about.html",ctx);assert.equal(file.type,"project-file");assert.equal(file.value,"about.html");
 assert.equal(projectIntent("Inspect ../about.html",ctx),null);
 assert.equal(projectIntent("Inspect secret.html",ctx).reason,"file-not-retained");
 assert.equal(projectIntent("Show project files",{...ctx,reviewed:false}),null);
 assert.equal(projectIntent("Show project files",{...ctx,project:{...project,sameThread:false}}).reason,"open-project-conversation");
});
test("a reviewed natural literal edit prepares a real AST delta, never mutates old source or grants authorization",()=>{
 const original={title:"Original",summary:"Old summary",theme:"midnight",layout:"grid",pages:[{slug:"home",heading:"Old headline"},{slug:"about",heading:"About"}]};
 const intent=interpret('Change the homepage headline to "Build something meaningful"',ctx);
 assert.equal(intent.type,"project-change");assert.equal(intent.edit,"Build something meaningful");
 const draft=draftProjectChange(original,intent);
 assert.equal(original.pages[0].heading,"Old headline");assert.equal(draft.design.pages[0].heading,intent.edit);assert.equal(draft.design.pages[1].heading,"About");assert.equal(draft.before,"Old headline");
 assert.equal(projectIntent("Set theme to ocean",ctx).edit,"ocean");
 assert.equal(projectIntent("Change theme to red",ctx),null);
 assert.equal(projectIntent("Change headline to <script>oops</script>",ctx),null);
 assert.equal(projectIntent("Change headline to https://example.invalid",ctx),null);
 assert.equal(projectIntent("Change headline to new",{...ctx,project:{...project,version:8}}).reason,"project-edit-unavailable");
 assert.equal(projectIntent("Open project files",{...ctx,project:{...project,editable:false}}).type,"project-view");
 assert.equal(projectIntent("Edit project",{...ctx,project:{...project,editable:false}}).reason,"project-edit-unavailable");
 assert.notDeepEqual(projectIntent("Change headline to new",{...ctx,project:{...project,version:3}}),projectIntent("Change headline to new",ctx));
 assert.equal(draftProjectChange(original,{...intent,edit:"Old headline"}),null);
});
test("the existing UI mounts one reviewed path from typed and finalized voice to same existing project save",()=>{
 const s=fs.readFileSync("judge.js","utf8");
 assert.match(s,/function routeFinalTranscript[\s\S]*?if\(stageProjectCommand\(text\)\)return/);
 assert.match(s,/voice-draft"\)\.oninput[\s\S]*?if\(stageProjectCommand\(\$\("voice-draft"\)\.value\)\)return/);
 assert.match(s,/JSON\.stringify\(fresh\)!==JSON\.stringify\(intent\)/);
 assert.match(s,/function hfHold[\s\S]*?interpret\(text,\{\.\.\.voiceContext\(\),finalized:true,reviewed:true\}\)/);
 assert.match(s,/await openArtifact\("build",true\)/);
 assert.match(s,/draftProjectChange\(work\.manifest\.generation\.design_spec,intent\)/);
 assert.equal((s.match(/call\("\/api\/build\/revise"/g)||[]).length,1);
 assert.match(s,/project-editor"\)\.onsubmit=async event=>/);
});
