"use strict";
// Standalone checks of the shipped calculator. No DOM, real data or packages.
const fs = require("node:fs"), assert = require("node:assert/strict");
const source = fs.readFileSync(require("node:path").join(__dirname,"app.js"),"utf8");
const start=source.indexOf("const PLAN_LIMIT="),end=source.indexOf("function planAccount(",start);
assert(start>=0&&end>start);
const project=new Function(source.slice(start,end)+";return projectDebt")();
const account=(id,balance,payment,apr=0)=>({id,name:id,balance,payment,apr});
let r=project([account("a",10000,1000),account("b",10000,1000)],6000,"2027-01");
assert.equal(r.finish,"2027-04");assert.equal(r.payoff.a,"2027-02");assert.deepEqual(r.rows[0].payments,[5000,1000]);assert.deepEqual(r.rows[2].payments,[0,6000]);assert.equal(r.paid,20000);assert.equal(r.interest,0);
r=project([account("a",10000,1000,12)],5100,"2027-01");assert.equal(r.finish,"2027-02");assert.equal(r.interest,150);assert.equal(r.paid,10150);
r=project([account("a",1000,1000),account("b",10000,1000)],6000,"2027-01");assert.deepEqual(r.rows[0].payments,[1000,5000]);
r=project([account("a",0,10000),account("b",10000,1000)],2000,"2027-01");assert.equal(r.finish,"2027-05");assert.equal(r.payoff.a,null);
assert(project([account("a",10000,1000)],500,"2027-01").error);
assert(project([account("a",10000,1000,null)],5000,"2027-01").error);
r=project([account("a",10000,0,60)],1,"2027-01");assert(!r.complete&&r.error&&r.rows.length<=360);
r=project([account("constructor",1000,100)],1000,"2027-12");assert.equal(r.payoff.constructor,"2027-12");
r=project([account("a",1000,100),account("b",1000,100)],2000,"2027-12");assert.equal(r.finish,"2027-12");assert.equal(r.paid,2000);
assert.equal(project([account("a",10000,0)],1000,"2027-12").finish,"2028-09");
r=project([account("a",0,100)],1000,"2027-12");assert(r.complete&&r.finish===null&&r.rows.length===0);
assert(project([account("a",100,1),account("a",100,1)],100,"2027-12").error);
let seed=42;const rnd=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
for(let t=0;t<100;t++){
  const accounts=Array.from({length:1+Math.floor(rnd()*5)},(_,i)=>account("d"+i,Math.floor(rnd()*100000),Math.floor(rnd()*2000),Math.round(rnd()*3000)/100));
  const budget=accounts.reduce((s,a)=>s+a.payment,0)+Math.floor(rnd()*5000)+1;
  const p=project(accounts,budget,"2027-01");let prev=accounts.reduce((s,a)=>s+a.balance,0);
  for(const m of p.rows){assert(m.paid<=budget&&m.balances.every(v=>v>=0)&&m.total===prev+m.interest-m.paid);prev=m.total;}
  if(p.complete)assert.equal(prev,0);
}
console.log("12 deterministic cases and 100 randomized payoff scenarios passed.");
