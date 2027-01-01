/* Search only the exact saved guest-session response already present in the UI.
   No external retrieval, model calls, local persistence or permission changes. */
(function(root,factory){const api=factory();if(typeof module==="object"&&module.exports)module.exports=api;else root.PhantomWorkSearch=api})(typeof globalThis!=="undefined"?globalThis:this,function(){
 const MAX_QUERY=120,MAX_TEXT=100000,MAX_RESULTS=24;
 const scopeOk=s=>typeof s==="string"&&/^[a-f0-9]{64}$/.test(s),hashOk=scopeOk;
 const text=(v,n=MAX_TEXT)=>typeof v==="string"?v.slice(0,n):"";
 const norm=v=>text(v).normalize("NFKC").toLowerCase();
 const brief=(v,n)=>text(v).replace(/\s+/gu," ").trim().slice(0,n);
 const fileOk=v=>typeof v==="string"&&v.length<=200&&/^[A-Za-z0-9_./-]+$/.test(v)&&!v.startsWith("/")&&!v.includes("..")&&!v.includes("//");
 function search(state,value,scope){
  if(!state||!scopeOk(scope)||state.history_scope!==scope)return {matches:[],total:0};
  const q=norm(text(value,MAX_QUERY)).trim(),terms=q.split(/\s+/u).filter(Boolean);
  if(!terms.length||terms.length>12)return {matches:[],total:0};
  let matches=[],total=0;
  function add(entry,body="",meta=""){
   const label=text(entry.title,240),content=text(body),index=norm(label+" "+text(entry.thread,120)+" "+text(entry.sha256,64)+" "+text(meta,1000)+" "+content);
   if(!terms.every(term=>index.includes(term)))return;
   total++;
   if(matches.length>=MAX_RESULTS)return;
   const exact=text(content),first=exact.toLowerCase().indexOf(terms.find(term=>exact.toLowerCase().includes(term))||terms[0]);
   const start=first>70?first-70:0,raw=exact.slice(start,start+240);
   matches.push({...entry,title:label,excerpt:brief(raw,220),excerptTruncated:start>0||start+raw.length<exact.length,thread:text(entry.thread,120)});
  }
  const thread=id=>text(state.chat_threads?.find(t=>t.id===(id||"main"))?.title,120)||"Saved conversation";
  for(const kind of ["research","build","web","browser"]){
   const run=state.runs?.[kind],r=run?.result;if(run?.state!=="complete"||!r)continue;
   const common={kind,thread:thread(run.thread_id)};
   if(kind==="research"){
    if(!hashOk(r.sha256))continue;
    const register=text(r.content);
    for(const line of register.split(/\r?\n/).slice(0,120)){
     const citation=line.match(/^\s*-\s+\[(S\d{1,3})\]\s+(.+)$/u);
     if(!citation)continue;
     add({...common,title:citation[2].split(" — ")[0].slice(0,180),reference:citation[1],view:"source",provenance:"Saved citation "+citation[1],sha256:r.sha256},line,r.topic||"");
    }
    add({...common,title:r.topic||state.research_request?.topic||"Research source register",view:"source",provenance:"Saved source register",sha256:r.sha256},register);
    if(r.report?.format==="phantom-evidence-report/v1"&&hashOk(r.report.sha256)&&r.report.source_register_sha256===r.sha256)
     add({...common,title:r.report.title||"Evidence report",view:"report",provenance:"Saved evidence report",sha256:r.report.sha256},r.report.markdown,r.topic||"");
    if(r.synthesis?.format==="phantom-evidence-report/v1"&&hashOk(r.synthesis.sha256)&&r.synthesis.source_register_sha256===r.sha256&&hashOk(r.synthesis.packet_sha256)&&r.synthesis.packet_sha256===r.synthesis_option?.packet_sha256)
     add({...common,title:r.synthesis.title||"Organized evidence synthesis",view:"synthesis",provenance:"Saved model-organized evidence",sha256:r.synthesis.sha256},r.synthesis.markdown,r.topic||"");
   }else if(kind==="build"){
    const files=r.project?.files||{},manifest=Array.isArray(r.manifest?.files)?r.manifest.files:[];
    for(const file of manifest.slice(0,40)){
     if(!fileOk(file?.name)||!hashOk(file.sha256)||!Object.hasOwn(files,file.name)||typeof files[file.name]!=="string")continue;
     add({...common,title:file.name,file:file.name,view:"source",provenance:"Saved project file",sha256:file.sha256},files[file.name],text(r.project?.title,240)+" "+text(r.project?.summary,1000));
    }
   }else if(kind==="web"&&hashOk(r.sha256)){
    add({...common,title:r.title||"Saved public page",view:"source",provenance:"Saved public page · "+text(r.receipt?.source_url,220),sha256:r.sha256},r.content,r.receipt?.source_url);
   }else if(kind==="browser"&&hashOk(r.sha256)){
    add({...common,title:r.title||"Notes capture",view:"preview",provenance:"Saved local capture",sha256:r.sha256},"",r.title);
   }
  }
  for(const image of (Array.isArray(state.images)?state.images:[]).slice(0,3)){
   if(!image||typeof image.id!=="string"||!/^[a-f0-9]{32}$/.test(image.id)||!hashOk(image.sha256))continue;
   add({kind:"image",image:image.id,title:image.name,thread:thread(image.thread_id),view:"preview",provenance:"Saved image filename · no OCR",sha256:image.sha256});
  }
  return {matches,total};
 }
 return Object.freeze({search,MAX_QUERY,MAX_RESULTS});
});
