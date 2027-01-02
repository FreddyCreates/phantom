const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync("judge.html","utf8"),js=fs.readFileSync("judge.js","utf8");
const copy=js.slice(js.indexOf("const customerEnglish="),js.indexOf("const localizedNodes="));
const web=js.slice(js.indexOf("let publicCaptureOpen="),js.indexOf('function tab(view){'));
function fixture(){
 const byId=new Map();function node(tag="div"){return {tagName:tag,hidden:false,textContent:"",children:[],attrs:{},append(...v){this.children.push(...v)},replaceChildren(){this.children=[]},setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this.attrs[k];delete this[k]}}}
 const $=id=>{if(!byId.has(id))byId.set(id,node());return byId.get(id)};
 const sha="a".repeat(64),receipt={source_id:"senda",source_url:"https://senda.pocketnova.app/",sha256:sha,headings:["Senda"],excerpts:[],rendered:true},work={title:"Senda",sha256:sha,receipt};
 const ctx=vm.createContext({locale:"en-US",$,document:{createElement:node},webSources:[{id:"senda",url:receipt.source_url}],state:{runs:{web:{state:"complete",thread:"main",result:work}}},activeThread:"main",threadId:r=>r.thread,selectedArtifact:{kind:"web",work},artifactView:"preview",askSavedSource(){},console});
 vm.runInContext(copy+web,ctx);
 return {ctx,$,work,receipt,run:s=>vm.runInContext(s,ctx)};
}
test("lean About copy and accessibility, no internal IDs or demo notes",()=>{
 const panel=html.match(/<section id="about"[\s\S]*?<\/section>/)[0];
 assert.doesNotMatch(panel,/Spark|Muse|demo|fixed public|SHA-256/i);
 assert.match(panel,/Start a conversation/);assert.match(panel,/privacy/i);assert.match(panel,/Meta/);
 assert.match(html,/aria-expanded="false" aria-controls="about"/);
 const f=fixture();f.run("localizeCustomerInfo()");
 assert.equal(f.$("about-title").textContent,"Meet Phantom");
 f.ctx.locale="es-ES";f.run("localizeCustomerInfo()");
 assert.equal(f.$("about-title").textContent,"Conoce a Phantom");assert.equal(f.$("about-start").textContent,"Iniciar una conversación");
 assert.match(f.$("about-privacy").textContent,/Meta/);
 assert.match(f.$("about-boundaries").textContent,/no puede acceder/);
});
test("public static sources render truthful text-first state and reviewed original link",()=>{
 const f=fixture();f.ctx.work=f.work;
 f.run("publicSourceView(work)");
 assert.equal(f.$("public-source-view").hidden,false);
 assert.equal(f.$("browser-image").hidden,true);
 assert.equal(f.$("browser-image").src,undefined);
 assert.match(f.$("public-source-description").textContent,/little readable text/);
 assert.equal(f.$("public-source-open").href,f.receipt.source_url);
 assert.equal(f.$("public-source-ask").hidden,false);
 f.receipt.excerpts=["<script>Do not execute</script>"];f.run("publicSourceView(work)");
 assert.match(f.$("public-source-description").textContent,/saved the available public page text/);
 assert.equal(f.$("public-source-excerpts").children.at(-1).textContent,"<script>Do not execute</script>");
 f.$("public-source-capture-toggle").onclick();assert.equal(f.$("browser-image").src,"/api/web.jpg");assert.equal(f.$("browser-image").hidden,false);
 f.$("browser-image").onerror();assert.equal(f.$("browser-image").hidden,true);assert.match(f.$("public-source-capture-status").textContent,/Could not display/);
 f.run("resetPublicSource()");assert.equal(f.$("public-source-view").hidden,true);assert.equal(f.$("public-source-open").href,undefined);
});
test("unknown source or other thread never gets a direct handoff or Ask action",()=>{
 const f=fixture();f.ctx.work=f.work;f.receipt.source_url="https://example.invalid/";f.run("publicSourceView(work)");
 assert.equal(f.$("public-source-open").hidden,true);assert.equal(f.$("public-source-open").href,undefined);assert.equal(f.$("public-source-ask").hidden,true);
 f.receipt.source_url="https://senda.pocketnova.app/";f.ctx.activeThread="another";f.ctx.locale="es-ES";f.run("publicSourceView(work)");assert.equal(f.$("public-source-ask").hidden,true);assert.match(f.$("public-source-description").textContent,/poco texto legible/);
 assert.match(html,/id="public-source-open" target="_blank" rel="noopener noreferrer"/);
 assert.match(js,/tab\("preview"\);if\(!work.preview_pages\)openStaticPreview/);
});
