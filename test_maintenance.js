"use strict";
// Synthetic fixtures only. Run with node test_maintenance.js.
const fs=require("node:fs"),assert=require("node:assert/strict");
const source=fs.readFileSync(require("node:path").join(__dirname,"app.js"),"utf8");
const start=source.indexOf("async function prepareCSVExport("),end=source.indexOf("async function prepareCalendarPDF(",start);
assert(start>=0&&end>start);
const harness=`
let busy=false,failed=false,onSubmit=null,noticeText="",fetches=[],shared=[],revoked=[],timers=[],seq=0,mode="ok",supports=true,shareError=null;
let dialog={open:false,listeners:[],addEventListener(n,fn){this.listeners.push(fn);},close(){this.open=false;for(const fn of this.listeners.splice(0))fn();}};
const field=()=>({hidden:false,textContent:"",href:"",download:""});
let panel;
const form={innerHTML:"",contains(p){return p===panel;}};
const openEditor=()=>{dialog.open=true;const fields={};panel={innerHTML:"",querySelector(s){return fields[s]??(fields[s]=field());}};};
const $=()=>panel,notice=s=>noticeText=s,esc=s=>String(s).replaceAll("<","&lt;").replaceAll(">","&gt;");
const setTimeout=(fn,ms)=>{let id=++seq;timers.push({fn,ms,id});return id;};
const clearTimeout=id=>{timers=timers.filter(t=>t.id!==id);};
class AbortController{constructor(){this.signal={aborted:false};}abort(){this.signal.aborted=true;}}
class File{constructor(parts,name,opts){this.parts=parts;this.name=name;this.type=opts.type;}}
const URL={createObjectURL:()=>"blob:fixture",revokeObjectURL:url=>revoked.push(url)};
const navigator={canShare:()=>supports,share:({files})=>{shared.push(files[0]);return shareError?Promise.reject(shareError):Promise.resolve();}};
let resolveFetch;
const fetch=async(path,opts)=>{fetches.push({path,opts});if(mode==="deferred")await new Promise(resolve=>resolveFetch=resolve);return {ok:mode!=="http",headers:{get:()=>mode==="wrong"?"text/html":"text/csv; charset=utf-8"},blob:async()=>({synthetic:true})};};
`;
const checks=`
return (async()=>{
await prepareCSVExport("unknown");assert.equal(fetches.length,0);
failed=true;await prepareCSVExport("ledger");assert.match(noticeText,/unsaved/);assert.equal(fetches.length,0);failed=false;
await prepareCSVExport("ledger");assert.equal(fetches[0].path,"/ledger.csv");assert.equal(fetches[0].opts.cache,"no-store");assert.equal(fetches[0].opts.credentials,"same-origin");assert.match(form.innerHTML,/Done \\/ Back to Settings/);assert.match(panel.innerHTML,/Share CSV/);assert.equal(panel.querySelector("#csv-download").download,"reserve-ledger.csv");
await panel.querySelector("#csv-share").onclick();assert.equal(shared[0].name,"reserve-ledger.csv");assert.match(panel.querySelector("#csv-message").textContent,/CSV shared/);assert.equal(dialog.open,true);
shareError={name:"AbortError"};await panel.querySelector("#csv-share").onclick();assert.equal(dialog.open,true);shareError=null;
dialog.close();assert.equal(fetches[0].opts.signal.aborted,true);assert.equal(timers.filter(t=>t.ms===30000).length,1);timers.find(t=>t.ms===30000).fn();assert.equal(revoked[0],"blob:fixture");
supports=false;await prepareCSVExport("template");assert.equal(fetches.at(-1).path,"/template.csv");assert.equal(panel.querySelector("#csv-share").hidden,true);assert.equal(panel.querySelector("#csv-download").download,"reserve-template.csv");dialog.close();
mode="wrong";await prepareCSVExport("ledger");assert.match(panel.innerHTML,/CSV unavailable/);dialog.close();
mode="http";await prepareCSVExport("ledger");assert.match(panel.innerHTML,/CSV unavailable/);dialog.close();
mode="deferred";const pending=prepareCSVExport("ledger");const oldPanel=panel;const before=fetches.length;await prepareCSVExport("template");assert.equal(fetches.length,before);dialog.close();resolveFetch();await pending;assert.equal(oldPanel.innerHTML,"");
})();`;
(async()=>{
await new Function("assert",harness+source.slice(start,end)+checks)(assert);
assert(!source.includes('["Verified FORGE backup"'));
assert(!source.includes('href="/ledger.csv" download'));
assert(!source.includes('href="/template.csv" download'));
assert(source.includes('notice("Imported " + r.count + " entries · revision " + revision, 4000)'));
console.log("Maintenance export, settings and import-notice checks passed.");
})().catch(e=>{console.error(e);process.exitCode=1;});
