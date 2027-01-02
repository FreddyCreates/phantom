/* Pure allowlisted local voice controls. No DOM, network, job dispatch or
 * credentials. Trusted caller must require explicit review of final draft. */
(function(root){
 "use strict";
 const commands=new Map();
 function register(type,value,phrases){
   for(const phrase of phrases.split("|")){
     if(commands.has(phrase))throw Error("Duplicate phrase");
     commands.set(phrase,Object.freeze({type,value}));
   }
 }
 register("clear-view","chat","clear conversation|clear chat view|new conversation|clear the window");
 register("view","chat","open chat|show chat|show conversation|back to chat|go to chat");
 register("view","work","open workspace|show workspace|open work|show work|go to workspace");
 register("tab","preview","show preview|open preview|view preview");
 register("tab","source","show source|open source|view source|show source code");
 register("tab","receipts","show receipt|show receipts|open receipt|view receipt");
 register("artifact","research","show completed research|open completed research|show research artifact|show research results");
 register("artifact","build","show completed project|open completed project|show project artifact|show project results");
 register("artifact","browser","show completed browser|open completed browser|show browser artifact|show browser capture");
 register("service","all","open services|show services");
 register("service","esim","open esim|show esim|show travel esim");
 register("service","wallet","show wallet|open senda wallet");
 register("service","swap","show swap|open swap");
 register("service","send","show send|open senda send|show pay");
 register("read","visible-answer","read the answer aloud|read the visible answer|read the answer|read this answer aloud");
 register("select-task","research","select research task|prepare research task|start research task|research|research a topic|find sources|find sources on durable workflow replay and intent logging");
 register("select-task","build","select build task|prepare build task|start build task|build|build a project|build a daily focus dashboard|create a dashboard");
 register("select-task","browser","select browser task|prepare browser task|start browser task|browser|use the browser|open the browser|create a reading plan|create a reading plan in the local notes browser");
 // A natural, explicit software brief opens the existing reviewed build lane.
 // Questions about coding, unsupported bare commands and unrelated chat stay chat.
 function buildRequest(text){
   if(typeof text!=="string"||new TextEncoder().encode(text).length>1600||/[\u0000-\u001f\u007f]/.test(text.trim()))return null;
   const v=text.trim();
   const m=/^(?:please\s+|can you\s+|could you\s+|would you\s+)?(?:build|create|make|code|design)\s+(?:me\s+)?(?:a\s+|an\s+|the\s+)?(?:(full|multi[- ]page|multipage)\s+)?(?:static\s+)?(website|web site|site|web app|app|landing page|page|dashboard)\b\s+(.+)$/i.exec(v);
   if(!m||!/[\p{L}\p{N}]/u.test(m[3])||/^(?:please[.!?]?|for me[.!?]?|for us[.!?]?)$/i.test(m[3].trim()))return null;
   // Addresses/links are handled by the existing explicit public-source gate.
   if(/https?:\/\//i.test(v))return null;
   return Object.freeze({mode:m[1]?"multipage":"single",description:v});
 }
 const fieldLimits=Object.freeze({title:100,summary:300,heading:120,theme:16,layout:16});
 function projectIntent(text,context){
   if(!context||context.finalized!==true||context.reviewed!==true||typeof text!=="string"||new TextEncoder().encode(text).length>460||/[\u0000-\u001f\u007f-\u009f]/.test(text))return null;
   const raw=text.trim(),lower=raw.toLowerCase().replace(/[.!?]$/,"");
   let type=null,value=null,field=null,edit=null;
   if(/^(?:please )?(?:open|show|view) (?:my |the )?project$/.test(lower)){type="project-view";value="preview"}
   else if(/^(?:please )?(?:open|show|view) (?:my |the )?project (?:preview|site|website)$/.test(lower)){type="project-view";value="preview"}
   else if(/^(?:please )?(?:open|show|view) (?:my |the )?project (?:files|source|code)$/.test(lower)){type="project-view";value="source"}
   else if(/^(?:please )?(?:open|show|view) (?:my |the )?project (?:receipt|version history)$/.test(lower)){type="project-view";value="receipts"}
   else if(/^(?:please )?(?:edit|revise) (?:my |the )?project$/.test(lower)){type="project-edit";value="editor"}
   else{
     const file=/^(?:please )?(?:open|show|view|inspect) (?:file )?([a-zA-Z0-9][a-zA-Z0-9._/-]{0,79}\.(?:html|css|js|svg))[.!]?$/i.exec(raw);
     if(file&&!file[1].split("/").some(x=>x==="."||x===".."||!x)){type="project-file";value=file[1]}
     else{
       const change=/^(?:please )?(?:change|update|set|rename) (?:the |my )?(project title|title|project description|description|summary|homepage headline|home page headline|headline|theme|layout) to (.+)$/i.exec(raw);
       if(!change)return null;
       field=({"project title":"title",title:"title","project description":"summary",description:"summary",summary:"summary","homepage headline":"heading","home page headline":"heading",headline:"heading",theme:"theme",layout:"layout"})[change[1].toLowerCase()];
       edit=change[2].trim();if(/^["“].*["”]$/.test(edit)||/^'.*'$/.test(edit))edit=edit.slice(1,-1).trim();
       if(!edit||new TextEncoder().encode(edit).length>fieldLimits[field]||/[<>]/.test(edit)||/https?:\/\/|www\./i.test(edit))return null;
       if(field==="theme"||field==="layout"){edit=edit.toLowerCase().replace(/[.]$/,"");if(!(field==="theme"?["midnight","garden","warm","ocean"]:["editorial","grid","stack"]).includes(edit))return null}
       type="project-change";value=field;
     }
   }
   const project=context.project;
   if(!project||project.sameThread!==true||typeof project.scope!=="string"||typeof project.thread!=="string"||typeof project.sha!=="string"||!/^[a-f0-9]{64}$/.test(project.sha)||!Number.isInteger(project.version))return Object.freeze({type:"unavailable",value:"project",reason:"open-project-conversation"});
   if(type==="project-file"&&(!Array.isArray(project.files)||!project.files.includes(value)))return Object.freeze({type:"unavailable",value:"project",reason:"file-not-retained"});
   if((type==="project-edit"||type==="project-change")&&(!project.editable||project.version>=8))return Object.freeze({type:"unavailable",value:"project",reason:"project-edit-unavailable"});
   return Object.freeze({type,value,scope:project.scope,thread:project.thread,version:project.version,sha:project.sha,...(type==="project-change"?{edit}: {})});
 }
 function draftProjectChange(design,intent){
   if(!design||typeof design!=="object"||intent?.type!=="project-change"||!Object.hasOwn(fieldLimits,intent.value)||typeof intent.edit!=="string")return null;
   const copy=JSON.parse(JSON.stringify(design));
   let target=copy,key=intent.value;
   if(key==="heading"){
     if(Array.isArray(copy.pages)){target=copy.pages.find(p=>p.slug==="home");key="heading"}else key="hero_heading";
   }
   if(!target||typeof target[key]!=="string")return null;
   const before=target[key];if(before===intent.edit)return null;
   target[key]=intent.edit;
   return {design:copy,before,after:intent.edit,field:intent.value,key};
 }
 /* Context must be trusted local UI state, not utterance/provider data.
  * Return null for ordinary chat; unavailable for recognized inert commands.
  * No side effects, dispatch, or user-created selectors/URLs. */
 function interpret(text,context){
   if(!context||context.finalized!==true||context.reviewed!==true)return null;
   const project=projectIntent(text,context);if(project)return project;
   if(typeof text!=="string"||text.length>160||!/^[\x20-\x7E]+$/.test(text))return null;
   const intent=commands.get(text.trim().toLowerCase().replace(/ +/g," ").replace(/[.!?]$/,""));
   if(!intent)return null;
   const complete=Array.isArray(context.completedArtifacts)?context.completedArtifacts:[];
   if(intent.type==="artifact"&&!complete.includes(intent.value))
     return Object.freeze({type:"unavailable",value:intent.value,reason:"artifact-not-complete"});
   if(intent.type==="tab"&&!["sample","research","build","browser"].includes(context.selectedArtifact))
     return Object.freeze({type:"unavailable",value:intent.value,reason:"no-artifact-selected"});
   if(intent.type==="read"&&context.visibleAnswerAvailable!==true)
     return Object.freeze({type:"unavailable",value:intent.value,reason:"no-visible-answer"});
   return intent;
 }
 const api=Object.freeze({interpret,buildRequest,projectIntent,draftProjectChange});
 if(typeof module==="object"&&module.exports)module.exports=api;
 else root.PhantomVoiceWorkspace=api;
})(globalThis);
