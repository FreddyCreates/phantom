const test=require('node:test'),assert=require('node:assert/strict');
const {action}=require('./judge-composer-menu.js');
test('primary menu uses existing lane without creating another mode',()=>{
 assert.deepEqual(action('research',null,''),{action:'select',label:'Find sources',reason:''});
 assert.deepEqual(action('build',null,''),{action:'select',label:'Create files',reason:''});
});
test('completed artifact opens rather than offering duplicate admission',()=>{
 for(const key of ['research','build','web','browser'])assert.equal(action(key,{state:'complete'},'This session already has completed work.').action,'open');
 assert.equal(action('research',{state:'complete',outcome:'partial'},'Already used').label,'Open saved sources');
});
test('pending, failed, interrupted and denied never select or replay work',()=>{
 for(const state of ['pending','running','interrupted','unavailable'])assert.equal(action('build',{state},'Current run state.').action,'status');
 assert.deepEqual(action('research',null,'Global allowance exhausted.'),{action:'status',label:'Unavailable',reason:'Global allowance exhausted.'});
 assert.equal(action('unrecognized',null,'').action,'status');
});
test('workspace and existing service destinations remain user-controlled views',()=>{
 for(const k of ['workspace-home','services'])assert.equal(action(k,null,'').action,'select');
});
