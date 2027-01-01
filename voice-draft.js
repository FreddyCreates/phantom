/* Phantom's browser adapter for the unchanged PocketVoiceTurn engine.
 * No model, network, payment or job submission is invoked here.
 */
(function(root){
  "use strict";
  function createVoiceDraft(turn, clock=()=>Date.now()){
    let segments=[], speaking=false,last=clock(),finished=false;
    return {
      speech(flag){if(finished)return;speaking=flag;last=clock()},
      results(list){
        if(finished)return;
        // Browser result list is cumulative, interim alternatives may be rewritten.
        segments=Array.from(list,r=>({text:String(r[0]?.transcript||"").trim(),final:!!r.isFinal}));
        last=clock();
      },
      transcript(){return segments.map(r=>r.text).filter(Boolean).join(" ")},
      decision(){
        const text=this.transcript(), allFinal=segments.length>0&&segments.every(r=>r.final);
        if(!text)return {end:false,reason:"waiting_for_words",incomplete:true};
        if(speaking)return {end:false,reason:"speech_active",incomplete:false};
        const silence=Math.max(0,clock()-last);
        // Pocket's final-complete rule can close immediately. Wait a short
        // settling interval to permit a subsequent fragment from the browser.
        if(silence<1400)return {end:false,reason:"settling",incomplete:turn.isLinguisticallyIncomplete(text)};
        return turn.shouldEndTurn({scenario:"dictation",transcript:text,silenceMs:silence,isFinal:allFinal,speechActive:speaking});
      },
      finish(){if(finished)return null;finished=true;const text=this.transcript();return {text,incomplete:turn.isLinguisticallyIncomplete(text),hasInterim:segments.some(s=>!s.final)}},
      cancel(){finished=true;segments=[]}
    };
  }
  if(typeof module==="object"&&module.exports)module.exports={createVoiceDraft};
  else root.PhantomVoiceDraft={createVoiceDraft};
})(globalThis);
