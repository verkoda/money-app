"""Repayment-plan snapshots, separate from the schema-2 ledger document.
All amounts here are integer cents. No payment execution or ledger edits.
"""
import datetime as dt
import json
from core import check, valid_int, new_id, read, guard

MAX_PLANS = 6
MAX_ACCOUNTS = 20
MAX_CENTS = 999999999999


def list_plans(db):
    # Keep plan records out of old JSON ledger format and Link payloads.
    return [json.loads(s) for (s,) in db.execute(
        "select body from debt_plans order by created, id"
    )]


def make_plan(ledger, body, today=None):
    today = today or dt.date.today()
    name = body.get("name")
    check(type(name) is str and 0 < len(name.strip()) <= 80 and name.isprintable(), "Enter a plan name")
    budget = body.get("budget")
    check(valid_int(budget, 1, MAX_CENTS), "Enter a positive monthly budget")
    start = body.get("start")
    check(type(start) is str and len(start) == 7, "Choose a first payment month")
    date = dt.date.fromisoformat(start + "-01")
    check(date.strftime("%Y-%m") == start, "Invalid payment month")
    offset = (date.year - today.year) * 12 + date.month - today.month
    check(0 <= offset <= 36, "Choose a payment month within the next 36 months")
    ids = body.get("order")
    check(type(ids) is list and 1 <= len(ids) <= MAX_ACCOUNTS and all(type(i) is str for i in ids), "Choose 1–20 accounts")
    check(len(set(ids)) == len(ids), "Duplicate account")
    lookup = {a["id"]: a for a in ledger["debts"]}
    accounts = []
    for i in ids:
        check(i in lookup, "Account no longer exists")
        a = lookup[i]
        check(valid_int(a["balance"], 0, MAX_CENTS), "Enter all selected balances first")
        check(valid_int(a["payment"], 0, MAX_CENTS), "Enter all selected monthly payments first")
        check(type(a["apr"]) in (int, float) and 0 <= a["apr"] <= 1000, "Enter all selected APRs first")
        accounts.append({k: a[k] for k in ("id", "name", "balance", "payment", "apr")})
    check(any(a["balance"] > 0 for a in accounts), "Selected accounts already have zero balances")
    check(budget >= sum(a["payment"] for a in accounts if a["balance"] > 0), "Budget is below recorded monthly payments")
    return dict(id=new_id(), name=name.strip(), budget=budget, start=start,
                created=today.isoformat(), accounts=accounts)


def mutate_plan(db, body):
    """Serialize with ledger and Link writes using the existing revision guard."""
    with db:
        db.execute("begin immediate")
        rev, ledger = read(db)
        guard(rev, body["revision"])
        action = body.get("action")
        if action == "create":
            check(db.execute("select count(*) from debt_plans").fetchone()[0] < MAX_PLANS,
                  "Up to six saved plans; remove one first")
            plan = make_plan(ledger, body)
            db.execute("insert into debt_plans values(?,?,?)",
                       (plan["id"], plan["created"], json.dumps(plan, allow_nan=False)))
            selected = plan["id"]
        elif action == "delete":
            check(db.execute("delete from debt_plans where id=?", (body.get("id"),)).rowcount == 1,
                  "Plan no longer exists")
            selected = None
        else:
            raise ValueError("Unknown plan action")
        # No ledger body changes. One revision covers ledger and plan writes.
        check(db.execute("update ledger set revision=revision+1 where revision=?", (rev,)).rowcount == 1,
              "Revision changed")
        result = dict(revision=rev+1, data=ledger, plans=list_plans(db), selectedPlan=selected)
    return result
