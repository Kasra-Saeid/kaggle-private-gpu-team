const fs=require('fs'),vm=require('vm'),assert=require('assert');
let data={run:'train-abcdef123456',state:'running',updated:Date.now()/1000},mails=[],props={};
const file={getName:()=>data.run+'.json',getSize:()=>100,getBlob:()=>({getDataAsString:()=>JSON.stringify(data)})};
function iterator(item) {
    let pending = true;
    return {hasNext:()=>pending, next:()=>{pending=false; return item;}};
}
const project = {getId:()=>'child',getName:()=>'project-'+'a'.repeat(32),getFiles:()=>iterator(file)};
const ctx={
    DriveApp:{getFolderById:()=>({getFolders:()=>iterator(project)})},
    LockService:{getScriptLock:()=>({tryLock:()=>true,releaseLock(){}})},
    PropertiesService:{getScriptProperties:()=>({
        getProperty:k=>props[k],setProperty:(k,v)=>props[k]=v,deleteProperty:k=>delete props[k]
    })},
    Session:{getEffectiveUser:()=>({getEmail:()=>'mock'})},
    MailApp:{sendEmail:(...a)=>mails.push(a)}
};
vm.runInNewContext(fs.readFileSync('scripts/Monitor.gs','utf8'),ctx);
ctx.monitor();assert.equal(mails.length,0);
data.updated-=3000;ctx.monitor();ctx.monitor();assert.equal(mails.length,1);
data.state='finished';ctx.monitor();ctx.monitor();assert.equal(mails.length,2);
data.state='failed';ctx.monitor();assert.equal(mails.length,3);console.log("monitor PASS")
data={run:'train-123456abcdef',archive:'linear-sum-adam__2026-12-23_09-01-02_Tehran__123456abcdef.zip',
      state:'running',updated:Date.now()/1000,backup:'42'};
file.getName=()=>data.archive;
file.getDescription=()=>JSON.stringify(data);
file.getId=()=>'42';
file.getBlob=()=>{throw Error('Do not read an entire ZIP')};
ctx.monitor();assert.equal(mails.length,3);
data.updated-=3000;ctx.monitor();ctx.monitor();assert.equal(mails.length,4);
data.state='finished';ctx.monitor();ctx.monitor();assert.equal(mails.length,5);
assert(mails[4][1].includes(data.archive)&&mails[4][2].includes('open?id=42'));
data.state='failed';data.backup='43';ctx.monitor();assert.equal(mails.length,5);
console.log('ZIP monitor PASS');

assert(mails[4][2].includes(project.getName()) && mails[4][2].includes('folders/child'));
