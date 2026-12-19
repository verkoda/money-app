"use strict";
// Presentation regression tests. All records are fictional.
const assert=require("node:assert/strict"),fs=require("node:fs");
const source=fs.readFileSync(__dirname+"/app.js","utf8"),css=fs.readFileSync(__dirname+"/style.css","utf8");
const section=(a,b)=>{const i=source.indexOf(a),j=source.indexOf(b,i);assert(i>=0&&j>i);return source.slice(i,j);};
const scope=new Function("localStorage",
  section('"use strict";',"function annual()")+section("function ordinal(","function incomeSchedule()")+
  "return {row,ledger,totals,set(d,y,m,hide=false){db=d;year=y;month=m;hideCleared=hide;}};"
)({getItem:()=>null});
const bill=scope.row("Fictional housing",1,850),detail=scope.row("Detail only",5,25,{include:false}),income=scope.row("Pay 1",1,1200,{kind:"income"});
bill.months[11].status="cleared";
const data={years:{2026:{rows:[bill,detail,income]}},debts:[]};
scope.set(data,2026,11);
const before=structuredClone(data),markup=scope.ledger();
assert.match(markup,/class="ledger-heading"/);
assert.match(markup,/class="ledger-section bills-section".*Fictional housing.*Detail only.*Total gross bills.*\$850\.00.*class="ledger-section income-section".*Pay 1.*Total gross pay.*\$1,200\.00/s);
assert.match(markup,/aria-label="Edit Fictional housing December amount and details"/);
for(const action of ["prev","next","newyear","addbill","addincome","incomeSchedule","collapse","outstanding","cycleStatus","cell"])
  assert(markup.includes('data-act="'+action+'"'),action);
assert.equal((markup.match(/id="month"/g)||[]).length,1);
assert.equal((markup.match(/id="year"/g)||[]).length,1);
scope.set(data,2026,11,true);
const filtered=scope.ledger();
assert(!filtered.includes("Fictional housing"));
assert.match(filtered,/Detail only.*Total gross bills.*\$850\.00/s);
assert.deepEqual(scope.totals(2026,11),{income:1200,bills:850,debt:0,after:350,unknown:0,forecast:0});
assert.deepEqual(data,before); // render and filter never mutate amounts/statuses
const dock=new Function(section("function desktopEditorDock(","let editorFrame=")+"return desktopEditorDock;")();
assert.deepEqual(dock({left:950,right:1370,bottom:430,width:420},1440,900),{left:950,top:442,width:420,height:446});
assert.deepEqual(dock({left:1320,right:1870,bottom:280,width:550},1920,1080),{left:1320,top:292,width:480,height:776});
for(const [rect,w,h] of [[null,1440,900],[{left:900,right:1180,bottom:300,width:280},1200,900],[{left:900,right:1360,bottom:500,width:460},1440,750],[{left:900,right:1500,bottom:300,width:600},1440,900]])
  assert.equal(dock(rect,w,h),null);
assert(css.includes(".desktop-only{display:none!important}"));
assert(css.includes("@media screen and (min-width:1024px) and (hover:hover) and (pointer:fine)"));
assert(css.includes("@media screen and (min-width:1240px) and (hover:hover) and (pointer:fine)"));
assert(css.includes(".ledger-section,.settings-workspace{display:contents}"));
assert(source.includes('dialog.showModal()'));
assert(source.includes('if (busy || dialog.open || failed || document.hidden'));
console.log("Desktop layout markup, shared ledger math, existing controls and editor docking checks passed.");
