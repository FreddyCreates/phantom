const test=require("node:test"),assert=require("node:assert/strict"),L=require("./judge-locales.js");
test("36 complete core catalogs, no empty strings, RTL and unique labels",()=>{
 assert.equal(Object.keys(L.locales).length,36);assert.equal(L.keys.length,45);
 assert.deepEqual(Object.keys(L.locales).filter(k=>L.locales[k].dir==="rtl").sort(),["ar-SA","fa-IR","he-IL","ur-PK"]);
 for(const [id,loc] of Object.entries(L.locales))for(const k of L.keys){assert.equal(typeof loc.strings[k],"string");assert.ok(loc.strings[k].trim());assert.equal(L.t(id,k),loc.strings[k])}
 assert.equal(new Set(Object.values(L.locales).map(x=>x.label)).size,36);
});
test("bounded persisted display locale and safe fallback when local storage unavailable",()=>{
 let value;const storage={getItem:()=>value,setItem:(k,v)=>{assert.equal(k,"phantom.locale.v1");value=v}};
 assert.equal(L.read(storage),"en-US");assert.equal(L.save(storage,"ja-JP"),true);assert.equal(L.read(storage),"ja-JP");
 assert.equal(L.save(storage,"__proto__"),false);assert.equal(L.read(storage),"ja-JP");
 value="javascript:";assert.equal(L.read(storage),"en-US");
 assert.equal(L.read({getItem(){throw Error("denied")}}),"en-US");assert.equal(L.save({setItem(){throw Error("denied")}},"ar-SA"),true);
});
