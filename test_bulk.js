"use strict";
// Exercise the ledger functions directly with synthetic records only.
const assert = require("node:assert/strict");
const source = require("node:fs").readFileSync(__dirname + "/app.js", "utf8");
function section(start, end) {
  const i = source.indexOf(start), j = source.indexOf(end, i);
  assert(i >= 0 && j > i);
  return source.slice(i, j);
}
const ledger = new Function("localStorage",
  section('"use strict";', "function monthNav") +
  section("function reconciliation(", "function stillDueCard") +
  section("function convert(", "function patterns") +
  section("function amountPlan(", "function bindAmountPreview") +
  section("function opts(", "function ordinal(") +
  "return {row,amountPlan,applyAmounts,amountControls,convert,totals,reconciliation,set(data){db=data;}};"
)({getItem: () => null});

const bill = ledger.row("Sample", 12, 60);
bill.months[1].amount = null;
bill.months[2].status = "cleared";
bill.months[3].note = "Retain";
const data = {debts: [], years: {
  2025: {rows: [structuredClone(bill)]},
  2026: {rows: [bill, ledger.row("Other", 2, 300, {kind:"income"})]},
}};
ledger.set(data);
const before = structuredClone(data);
const edit = (scope, amount, fromMonth="", toMonth="") =>
  new URLSearchParams({scope, amount, fromMonth, toMonth});
const prior = edit("previous", "0");
assert.match(ledger.amountControls(11), /<option value="single">This month only/);
assert.match(ledger.amountControls(11), /value="upcoming" disabled/);
assert.match(ledger.amountControls(0), /value="previous" disabled/);
assert.equal(ledger.amountPlan(bill,11,prior).replaced,10);
assert.throws(() => ledger.applyAmounts(bill,11,prior), /Confirm/);
assert.deepEqual(data,before);
prior.set("overwrite","on");
ledger.applyAmounts(bill,11,prior);
for (let i=0; i<11; i++) {
  before.years[2026].rows[0].months[i].amount = 0;
  const t = ledger.totals(2026,i), r = ledger.reconciliation(2026,i);
  assert.deepEqual([t.bills,t.unknown,t.after,r.total,r.due,r.unknown],[0,0,300,0,0,0]);
}
assert.deepEqual(data,before);
assert.deepEqual(ledger.convert(ledger.convert(data,true)),before);
assert.throws(() => ledger.applyAmounts(bill,11,prior), /already match/);
assert.deepEqual(ledger.amountPlan(bill,9,edit("upcoming","15")).changes,[10,11]);
assert.equal(ledger.amountPlan(bill,9,edit("custom","12.34",0,1)).replaced,2);
assert.throws(() => ledger.amountPlan(bill,9,edit("custom","1",10,9)));
for (const bad of ["","-2","0.005","NaN","10000000000"])
  assert.throws(() => ledger.amountPlan(bill,1,edit("year",bad)));

const annual = ledger.row("Renewal",3,null,{annualMonth:4});
assert.throws(() => ledger.amountPlan(annual,4,edit("previous","12")), /No scheduled/);
ledger.applyAmounts(annual,4,edit("year","12"));
assert.deepEqual(annual.months.map(c=>c.amount), Array.from({length:12},(_,i)=>i===4?12:null));

const partial = ledger.row("Partial",4,50);
Object.assign(partial.months[10],{paid:20,status:"partial"});
const original = structuredClone(partial);
for (const value of [0,10,20]) {
  const f = edit("year",value);
  f.set("overwrite","on");
  assert.throws(()=>ledger.applyAmounts(partial,1,f), /November/);
  assert.deepEqual(partial,original);
}
const custom = edit("custom","25.50",9,10);
custom.set("overwrite","on");
ledger.applyAmounts(partial,2,custom);
original.months[9].amount = original.months[10].amount = 25.5;
assert.deepEqual(partial,original);
console.log("Bulk amount, historical isolation and reconciliation checks passed.");
