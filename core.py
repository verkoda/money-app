"""One household ledger per revision. Money in storage and Link is integer cents."""

from pathlib import Path
from decimal import Decimal
import datetime as dt, json, sqlite3, uuid, re, os, copy

DB = Path(os.environ.get("RESERVE_DATA", "/var/lib/reserve")) / "reserve.db"
STATUSES = ("unmarked", "cleared", "partial", "pending", "moved", "forecast")


def check(ok, message="Invalid record"):
    if not ok:
        raise ValueError(message)


def new_id():
    return str(uuid.uuid4())


def blank():
    return dict(amount=None, paid=None, date=None, status="unmarked", note="")


def row(name, kind="bill"):
    return dict(
        id=new_id(),
        name=name,
        kind=kind,
        day=None,
        method="manual",
        annualMonth=None,
        include=True,
        debt=False,
        notes="",
        months=[blank() for _ in range(12)],
    )


def valid_int(n, a, b):
    return type(n) == int and a <= n <= b


def cents(v):
    if v is None:
        return None
    check(
        type(v) in (int, float, str)
        and re.fullmatch(r"\d{1,10}(?:\.\d{1,2})?", str(v)),
        "Expected nonnegative dollars with at most two decimals",
    )
    return int(Decimal(str(v)) * 100)


def validate(d):
    check(
        set(d) == {"schema", "years", "debts"}
        and d["schema"] == 2
        and type(d["years"]) == dict
        and d["years"]
        and type(d["debts"]) == list
    )
    seen = set()

    def item(r):
        check(
            re.fullmatch("[a-zA-Z0-9-]{1,80}", r["id"]) and r["id"] not in seen,
            "Duplicate or invalid ID",
        )
        seen.add(r["id"])
        check(
            type(r["name"]) == str
            and r["name"].strip()
            and len(r["name"]) <= 120
            and r["name"].isprintable(),
            "Check name",
        )

    def money(v):
        check(v is None or valid_int(v, 0, 999999999999), "Invalid cents")

    def note(v):
        check(type(v) == str and len(v) <= 4000, "Invalid notes")

    def day(v):
        check(v is None or valid_int(v, 1, 31), "Invalid due day")

    for y, o in d["years"].items():
        check(
            re.fullmatch(r"[0-9]{4}", y)
            and 1900 <= int(y) <= 2200
            and set(o) == {"rows"}
            and type(o["rows"]) == list,
            "Invalid year",
        )
        for r in o["rows"]:
            item(r)
            day(r["day"])
            note(r["notes"])
            check(
                set(r) == set(row(""))
                and r["kind"] in ("bill", "income")
                and r["method"] in ("auto", "manual", "other", "card")
                and type(r["include"]) == type(r["debt"]) == bool
            )
            a = r["annualMonth"]
            check(a is None or valid_int(a, 0, 11))
            check(type(r["months"]) == list and len(r["months"]) == 12)
            for m, c in enumerate(r["months"]):
                check(
                    set(c) == set(blank()) and c["status"] in STATUSES, "Invalid status"
                )
                money(c["amount"])
                money(c["paid"])
                note(c["note"])
                day(c["date"])
                check(
                    a in (None, m) or c == blank(),
                    "Annual schedule would hide a recorded month",
                )
    for b in d["debts"]:
        item(b)
        check(set(b) == {"id", "name", "balance", "payment", "limit", "apr", "history"})
        for k in ("balance", "payment", "limit"):
            money(b[k])
        check(
            b["apr"] is None or type(b["apr"]) in (float, int) and 0 <= b["apr"] <= 1000
        )
        check(type(b["history"]) == list)
        for date, v in b["history"]:
            dt.date.fromisoformat(date)
            money(v)
    check(len(seen) <= 5000 and len(json.dumps(d)) <= 12000000, "Ledger size limit")
    return d


def prototype(d):
    if d.get("schema") == 2:
        return validate(d)
    check(d["schema"] == 1, "Unsupported JSON")
    for o in d["years"].values():
        for r in o["rows"]:
            for c in r["months"]:
                for k in ("amount", "paid"):
                    c[k] = cents(c[k])
    for b in d["debts"]:
        for k in ("balance", "payment", "limit"):
            b[k] = cents(b[k])
        b["history"] = []
    return validate(dict(schema=2, years=d["years"], debts=d["debts"]))


def connect(path=DB):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.execute("pragma synchronous=FULL")
    return db


def migrate(path=DB):
    os.umask(0o077)
    db = connect(path)
    db.execute("pragma journal_mode=WAL")
    with db:
        db.execute("begin immediate")
        if db.execute("pragma user_version").fetchone()[0] == 0:
            db.execute(
                "create table ledger(id integer primary key check(id=1),revision integer not null,body text not null check(json_valid(body)))"
            )
            db.execute("create table receipts(id text primary key,body text not null)")
            db.execute(
                "create table imports(revision integer primary key, original blob, report text)"
            )
            d = dict(
                schema=2, years={str(dt.date.today().year): dict(rows=[])}, debts=[]
            )
            db.execute("insert into ledger values(1,0,?)", (json.dumps(d),))
            db.execute("pragma user_version=1")
        check(db.execute("pragma user_version").fetchone()[0] == 1, "Unknown schema")
        # Additive table: keep user_version and old ledger JSON compatible with rollback.
        db.execute("create table if not exists debt_plans(id text primary key,created text not null,body text not null check(json_valid(body)))")
        from notifications import init_notifications
        init_notifications(db)
        validate(read(db)[1])
    db.close()


def normalize_bill_dates(d):
    """Promote effective bill dates to monthly due dates without changing history.
    Keep the schema-2 keys for older exports and rollback compatibility.
    """
    for o in d["years"].values():
        for r in o["rows"]:
            if r["kind"] != "bill":
                continue
            if r["day"] is not None:
                for m, c in enumerate(r["months"]):
                    if r["annualMonth"] in (None, m) and c["date"] is None:
                        c["date"] = r["day"]
            r["day"] = None
    return d


def read(db):
    rev, s = db.execute("select revision,body from ledger").fetchone()
    return rev, normalize_bill_dates(json.loads(s))


class Conflict(Exception):
    pass


def guard(rev, expected):
    if type(expected) != int or expected != rev:
        raise Conflict("Revision changed. Reload and reapply your edit.")


def write(db, rev, d):
    validate(d)
    normalize_bill_dates(d)
    if not db.execute(
        "update ledger set revision=revision+1,body=? where revision=?",
        (json.dumps(d), rev),
    ).rowcount:
        raise Conflict()
    return rev + 1


def summary(d, y, m):
    income = bills = debt = unknown = forecast = 0
    for r in d["years"][str(y)]["rows"]:
        if (
            r["annualMonth"] not in (None, m)
            or r["kind"] == "bill"
            and not r["include"]
        ):
            continue
        c = r["months"][m]
        v = c["amount"]
        if v is None:
            unknown += 1
            continue
        forecast += c["status"] == "forecast"
        if r["kind"] == "income":
            income += v
        else:
            bills += v
            debt += v if r["debt"] else 0
    return dict(
        income=income,
        bills=bills,
        debt=debt,
        after=income - bills,
        unknown=unknown,
        forecast=forecast,
    )


if __name__ == "__main__":
    migrate()
