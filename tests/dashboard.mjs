// Run with Node 22+ and Chrome. No npm dependencies or existing browser profile.
import {spawn} from 'node:child_process';
import {readFileSync,mkdtempSync,writeFileSync,mkdirSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {once} from 'node:events';
import assert from 'node:assert/strict';
const profile=mkdtempSync(join(tmpdir(),'rq11-browser-'));
const chrome=spawn('google-chrome',['--headless','--disable-gpu','--disable-background-networking','--no-first-run','--disable-sync','--user-data-dir='+profile,'--remote-debugging-pipe','about:blank'],{stdio:['ignore','ignore','pipe','pipe','pipe']});
chrome.stderr.on('data',()=>{});
let id=0,buffer='',sessionId;
const pending=new Map(),errors=[];
chrome.stdio[4].on('data',chunk=>{
  buffer+=chunk;
  while(buffer.includes('\0')){
    const pos=buffer.indexOf('\0'),msg=JSON.parse(buffer.slice(0,pos));buffer=buffer.slice(pos+1);
    if(msg.method==='Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.exception?.description);
    if(pending.has(msg.id)){pending.get(msg.id)(msg);pending.delete(msg.id)}
  }
});
function send(method,params={}){
  return new Promise((ok,fail)=>{
    const seq=++id;
    const timeout=setTimeout(()=>fail(Error(method+' timed out')),10000);
    pending.set(seq,m=>{clearTimeout(timeout);m.error?fail(Error(m.error.message)):ok(m.result)});
    chrome.stdio[3].write(JSON.stringify({id:seq,method,params,sessionId})+'\0');
  });
}
async function run(expression){
  const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
  if(r.exceptionDetails)throw Error(r.exceptionDetails.exception.description);
  return r.result.value;
}
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function capture(width,height,name){
  await send('Emulation.setDeviceMetricsOverride',{width,height,mobile:false,deviceScaleFactor:1});
  await wait(120);
  assert.equal(await run('document.documentElement.scrollWidth - document.documentElement.clientWidth'),0);
  const image=await send('Page.captureScreenshot',{format:'png'});
  writeFileSync('dist/'+name+'.png',Buffer.from(image.data,'base64'));
}
try{
  const {targetId}=await send('Target.createTarget',{url:'about:blank'});
  sessionId=(await send('Target.attachToTarget',{targetId,flatten:true})).sessionId;
  await send('Runtime.enable');await send('Page.enable');
  mkdirSync('dist',{recursive:true});
  await send('Page.navigate',{url:process.argv[2]||pathToFileURL(resolve('server/dashboard.html')).href});
  await wait(500);
  assert.deepEqual(errors,[]);
  assert.equal(await run('document.querySelector("#status").textContent'),'Running');
  await capture(1380,1080,'dashboard');
  await capture(390,1900,'dashboard-mobile');
  await capture(320,1800,'dashboard-narrow');
  await run('document.querySelector("#pause").click()');
  assert.equal(await run('paused'),true);
  await run("document.querySelector('#pause').click(); document.querySelectorAll('[data-min]')[2].click()");
  assert.equal(await run('range'),60);
  await run("document.querySelector('[data-view=bench]').click()");
  assert.match(await run('document.body.innerText'),/Drift/);
  await run("document.querySelector('[data-view=logs]').click()");
  assert.match(await run('document.body.innerText'),/Full-length benchmark passed/);
  await run("document.querySelector('[data-view=overview]').click()");
  for(const [key,expected] of [['stall','Stalled'],['fail','FAILED'],['low','Rental time is short'],['end','Complete']]){
    await run("document.querySelector('#scenario').value='"+key+"';document.querySelector('#scenario').dispatchEvent(new Event('change'))");
    assert.ok((await run("document.body.innerText")).includes(expected),key);
  }
  assert.deepEqual(errors,[]);
  const html=readFileSync('server/dashboard.html','utf8').replace('data-source="demo"','data-source="ssh"');
  await send('Page.navigate',{url:'about:blank'});
  await wait(100);
  await run("window.fetch=async()=>{throw Error('offline')}");
  await send("Page.setDocumentContent",{frameId:(await send("Page.getFrameTree")).frameTree.frame.id,html});
  await wait(160);
  assert.match(await run('document.body.innerText'),/Local monitor unavailable/);
  assert.doesNotMatch(await run('document.body.innerText'),/1,348|Simulation/);
  await run(`window.fetch=async()=>({ok:true,json:async()=>({points:[],sample:{time:1700000000,step:'full',status:'running',gpu:{name:'test GPU'},counts:{humaneval:1,mbpp:0,apps:0},tokens:32,seconds:2,ram:[2,32],disk:[4,100],logs:['Sample event'],trials:[]}})});update()`);
  assert.match(await run('document.body.innerText'),/Sample event/);
  assert.deepEqual(errors,[]);
  console.log('Mock SSH data and connection failure passed.');
  console.log('Layout, pause/resume, chart window, navigation and four scenarios passed.');
}finally{
  const exit=once(chrome,'exit');chrome.kill();await exit;
  rmSync(profile,{recursive:true,force:true});
}
