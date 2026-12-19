"use strict";
const assert = require("node:assert/strict");
const read = file => require("node:fs").readFileSync(__dirname+"/"+file,"utf8");
const html = read("index.html"), source = read("app.js");
const [version,schema] = read("VERSION").trim().split(" ");
assert.equal(schema,"1");
for (const file of [source,read("sw.js")]) assert(file.includes('"'+version+'"'));
for (const file of [html,read("style.css")])
  for (const match of file.matchAll(/\?v=([.\d]+)/g)) assert.equal(match[1],version);
for (const text of ["reserve.","HOUSEHOLD LEDGER","BUILT BY BAKER",'role="progressbar"',
  'aria-labelledby="startup-message"','role="status"',"prefers-reduced-motion:reduce"])
  assert(html.includes(text));
assert(!html.includes("aria-valuenow"));
const start = source.indexOf("let startupComplete"), end = source.indexOf("// Register without prompting",start);
assert(start>0 && end>start);

async function scenario(reduce) {
  const elements = {}, events = [], delays = [];
  const $ = id => elements[id] ??= {dataset:{},setAttribute(){},sheet:true,addEventListener(){}};
  const splash = $("#startup");
  const document = {hidden:false,body:{classList:{remove(){events.push("ready");}}}};
  let response, calls = 0;
  const load = new Function("$","document","location","VERSION","api","install","matchMedia",
    "navigator","window","setTimeout","clearTimeout",
    "let online;"+source.slice(start,end)+";return loadInitialState;"
  )($,document,{search:"",replace(){events.push("fresh");}},version,
    async()=>{calls++;return response();},()=>events.push("installed"),()=>({matches:reduce}),
    {serviceWorker:{}},{caches:{}},(fn,ms)=>{delays.push(ms);return 1;},()=>{});
  response = ()=>{throw Error("unavailable");};
  await load();
  assert.equal(splash.dataset.phase,"error");
  for (const action of ["retry","reload","repair"]) assert.equal($("#startup-"+action).hidden,false);
  response = ()=>({version:"older"});
  await load(true);
  assert.deepEqual(events,["fresh"]);
  let release;
  response = ()=>new Promise(resolve=>{release=resolve;});
  const pending = load(true);
  await load();
  assert.equal(calls,3);
  assert.equal(splash.dataset.phase,"loading");
  assert.equal($("#startup-retry").hidden,true);
  release({version});
  await pending;
  assert.deepEqual(events,["fresh","installed","ready"]);
  assert.equal(splash.dataset.phase,"ready");
  assert.equal(!!splash.hidden,reduce);
  assert.deepEqual(delays,reduce?[10000,10000,10000,10000]:[10000,10000,10000,10000,180]);
  await load();
  assert.equal(calls,3);
}
Promise.all([scenario(true),scenario(false)]).then(()=>console.log("Cold startup, retry, update and resume checks passed."));
