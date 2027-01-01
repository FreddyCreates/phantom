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
 /* Context must be trusted local UI state, not utterance/provider data.
  * Return null for ordinary chat; unavailable for recognized inert commands.
  * No side effects, dispatch, or user-created selectors/URLs. */
 function interpret(text,context){
   if(!context||context.finalized!==true||context.reviewed!==true)return null;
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
 const api=Object.freeze({interpret});
 if(typeof module==="object"&&module.exports)module.exports=api;
 else root.PhantomVoiceWorkspace=api;
})(globalThis);
