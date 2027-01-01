/* Pure UI projection of existing run/lane state. No admissions or network. */
(function(root,factory){const value=factory();if(typeof module==="object"&&module.exports)module.exports=value;else root.PhantomComposerMenu=value})(typeof globalThis!=="undefined"?globalThis:this,function(){
 const labels={research:"Find sources",build:"Create files",web:"Read a page",browser:"Local reading plan",services:"Open in Senda","workspace-home":"Saved work"};
 function action(key,run,reason){
  if(!Object.hasOwn(labels,key))return {action:"status",label:"Unavailable",reason:"Unknown tool."};
  if(key==="services"||key==="workspace-home")return {action:"select",label:labels[key],reason:""};
  if(run?.state==="complete")return {action:"open",label:run.outcome==="partial"?"Open saved sources":"Open saved work",reason:""};
  if(run?.state==="running"||run?.state==="pending")return {action:"status",label:"In progress",reason:reason||"Work is in progress. See Workspace."};
  if(run?.state==="interrupted"||run?.state==="unavailable")return {action:"status",label:run.state==="interrupted"?"Interrupted":"Unavailable",reason:reason||"Work did not finish. See Workspace."};
  if(reason)return {action:"status",label:"Unavailable",reason:String(reason)};
  return {action:"select",label:labels[key],reason:""};
 }
 return Object.freeze({action})
});
