const {test}=require("node:test"),assert=require("node:assert/strict"),{createVoiceSession}=require("./judge-conversation-voice.js");
const A="a".repeat(32),B="b".repeat(32);
function fixture(){const spoken=[],statuses=[];let cancels=0,busy=false;
 const local={localService:true,lang:"en-US"},remote={localService:false,lang:"en-US"};
 const h=createVoiceSession({synth:()=>({getVoices:()=>[remote,local],cancel:()=>cancels++,speak:u=>spoken.push(u)}),makeUtterance:text=>({text}),onStatus:s=>statuses.push(s),isBusy:()=>busy});
 return {h,spoken,statuses,local,cancels:()=>cancels,busy:v=>busy=v}}
test("explicit consent and cancellation fence every late clip response",()=>{const {h}=fixture();assert.equal(h.beginClip(false),null);const a=h.beginClip(true);assert(h.currentClip(a));assert.equal(h.beginClip(true),null);assert(h.cancelClip());assert(a.signal.aborted);assert(!h.currentClip(a));const b=h.beginClip(true);assert(h.currentClip(b));assert(!h.endClip(a));assert(h.endClip(b));assert(!h.currentClip(b))});
test("session opt-in only speaks own newly sent completed turn once",()=>{const {h,spoken,local}=fixture();h.markSent(A);h.acceptTurns([{request_id:A,state:"complete",answer:"old"}]);assert.equal(spoken.length,0);h.setSpokenReplies(true);h.acceptTurns([{request_id:A,state:"complete",answer:"old"}]);assert.equal(spoken.length,0);h.markSent(B);h.acceptTurns([{request_id:B,state:"running"}]);assert.equal(spoken.length,0);assert(h.acceptTurns([{request_id:B,state:"complete",answer:"new"}]));assert.equal(spoken[0].voice,local);assert.equal(spoken[0].text,"new");assert(!h.acceptTurns([{request_id:B,state:"complete",answer:"new"}]));assert.equal(spoken.length,1)});
test("speaking interrupt resets eligible turns and stale speech callbacks",()=>{const {h,spoken,statuses}=fixture();h.setSpokenReplies(true);h.markSent(A);h.acceptTurns([{request_id:A,state:"complete",answer:"one"}]);h.markSent(B);h.interrupt();const count=statuses.length;spoken[0].onend();assert.equal(statuses.length,count);assert(!h.acceptTurns([{request_id:B,state:"complete",answer:"two"}]));h.reset();assert(!h.spokenReplies())});
test("no speech while recording and unavailable response not narrated",()=>{const {h,spoken,busy}=fixture();h.setSpokenReplies(true);h.markSent(A);busy(true);assert(!h.acceptTurns([{request_id:A,state:"complete",answer:"one"}]));busy(false);assert(!h.acceptTurns([{request_id:A,state:"complete",answer:"one"}]));h.markSent(B);assert(!h.acceptTurns([{request_id:B,state:"unavailable",answer:"fake"}]));assert.equal(spoken.length,0)});
test("remote voices refused, never fall back silently",()=>{const statuses=[];const h=createVoiceSession({synth:()=>({cancel(){},getVoices:()=>[{localService:false}],speak(){assert.fail()}}),onStatus:s=>statuses.push(s)});assert(!h.speakLocal("text"));assert.match(statuses[0].text,/No on-device/)});
test("selected locale uses only matching installed local voices",()=>{
 let locale="es-ES";const spoken=[],statuses=[],es={localService:true,lang:"es-MX"},en={localService:true,lang:"en-US"},arRemote={localService:false,lang:"ar-SA"};
 const h=createVoiceSession({language:()=>locale,synth:()=>({cancel(){},getVoices:()=>[en,es,arRemote],speak:u=>spoken.push(u)}),makeUtterance:text=>({text}),onStatus:s=>statuses.push(s)});
 assert(h.speakLocal("Hola"));assert.equal(spoken[0].voice,es);locale="ar-SA";assert(!h.speakLocal("مرحبا"));assert.equal(spoken.length,1);assert.match(statuses.at(-1).text,/No matching on-device/);
 locale="en-US";assert(h.speakLocal("hello"));assert.equal(spoken[1].voice,en);
});
test("reviewed voice handoff speaks a new chat even without the manual checkbox, never after cancellation",()=>{
 const {h,spoken}=fixture();h.markSent(A,true);assert(h.acceptTurns([{request_id:A,state:"complete",answer:"Reviewed spoken question answered."}]));assert.equal(spoken.length,1);
 h.markSent(B,true);h.interrupt();assert(!h.acceptTurns([{request_id:B,state:"complete",answer:"Cancelled"}]));assert.equal(spoken.length,1);
});
test("new work narration follows exact acknowledged thread and consent, speaks once, not on reload",()=>{
 const {h,spoken}=fixture(),scope="a".repeat(64),other="b".repeat(64),thread="chat1";
 const run={build:{thread_id:thread,state:"complete",result:{}}};
 assert(!h.markWork({scope,thread,kind:"build"}));
 assert(h.markWork({scope,thread,kind:"build",voiceApproved:true}));
 assert(!h.acceptWork({build:{thread_id:thread,state:"running"}},{scope,thread}));
 assert(h.acceptWork(run,{scope,thread}));assert.match(spoken[0].text,/project is ready/);
 assert(!h.acceptWork(run,{scope,thread}));assert.equal(spoken.length,1);
 h.markWork({scope,thread,kind:"build",voiceApproved:true});assert(!h.acceptWork(run,{scope:other,thread}));
 h.markWork({scope,thread,kind:"build",voiceApproved:true});assert(!h.acceptWork(run,{scope,thread,hidden:true}));
 h.markWork({scope,thread,kind:"build",voiceApproved:true});h.interrupt();assert(!h.acceptWork(run,{scope,thread}));
 h.markWork({scope,thread,kind:"build",voiceApproved:true});assert(!h.acceptWork({build:{thread_id:"other",state:"complete"}},{scope,thread}));
 assert.equal(spoken.length,1);
});
test("both captured transcript paths share source-aware routing and scoped work delivery",()=>{
 const src=require("node:fs").readFileSync(require("node:path").join(__dirname,"judge.js"),"utf8");
 assert.match(src,/function routeFinalTranscript\(text,held=false\)/);assert.match(src,/routeFinalTranscript\(result.transcript\)/);assert.match(src,/routeFinalTranscript\(text,held\)/);
 assert.match(src,/sourceDraftReady\(text\)/);assert.match(src,/hfHistory&&hfScope===state\?\.history_scope&&hfThread===activeThread/);
 assert.match(src,/markWorkDelivery\("build",voiceApprovedDraft\(\)\)/);assert.match(src,/conversationVoice.acceptWork\(next.runs/);
});
