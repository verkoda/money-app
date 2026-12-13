"""reserve-link/1: an append-only, owner-authorized Sheets mailbox."""

import datetime as dt, json, os, time, uuid
from pathlib import Path
from core import (
    DB,
    read,
    write,
    connect,
    guard,
    Conflict,
    check,
    valid_int,
    row,
    summary,
)

ACTIONS = {
    "add_bill": {"name", "amount", "day"},
    "amount": {"amount"},
    "status": {"status"},
    "due": {"day"},
    "income": {"amount"},
    "summary": set(),
    "health": set(),
}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def execute(d, a, p):
    check(a in ACTIONS and type(p) == dict, "action")
    if a == "health":
        check(not p)
        return None, {"state": "responding"}
    required = ACTIONS[a] | {"year", "month"}
    optional = set() if a == "summary" else {"id", "name"} if a != "add_bill" else set()
    if a == "status":
        optional.add("amount")
    check(required <= set(p) <= required | optional, "fields")
    check(valid_int(p["year"], 1900, 2200) and valid_int(p["month"], 1, 12), "date")
    y = str(p["year"])
    m = p["month"] - 1
    if a == "summary":
        return None, summary(d, y, m)
    rs = d["years"][y]["rows"]
    check(("name" in p) != ("id" in p), "selector")
    found = [
        r
        for r in rs
        if (
            r["id"] == p["id"]
            if "id" in p
            else r["name"].strip().casefold() == p["name"].strip().casefold()
        )
    ]
    if a == "add_bill" or a == "income" and not found and "name" in p:
        check(not found, "duplicate")
        r = row(p["name"], "income" if a == "income" else "bill")
        rs.append(r)
        if a == "add_bill":
            r["day"] = p["day"]
    else:
        check(len(found) == 1, "ambiguous or missing")
        r = found[0]
        check(
            r["annualMonth"] in (None, m) and (a != "income" or r["kind"] == "income"),
            "schedule or kind",
        )
    c = r["months"][m]
    if "amount" in p:
        check(valid_int(p["amount"], 0, 999999999999), "amount")
        c["amount"] = p["amount"]
    if a == "status":
        c["status"] = p["status"]
    if a == "due":
        check(valid_int(p["day"], 1, 31))
        c["date"] = p["day"]
    return r["id"], None


def process(db, fields, index=2):
    key = str(fields[0]) if fields else ""
    try:
        check(str(uuid.UUID(key)) == key)
    except ValueError:
        return [
            f"invalid-row-{index}",
            "rejected",
            read(db)[0],
            "",
            now(),
            "invalid id",
            "",
        ]
    with db:
        db.execute("begin immediate")
        prior = db.execute("select body from receipts where id=?", (key,)).fetchone()
        if prior:
            return json.loads(prior[0])
        rev, d = read(db)
        result = [key, "rejected", rev, "", now(), "invalid command", ""]
        try:
            _, protocol, action, payload, expected, submitted = fields
            check(protocol == "reserve-link/1" and len(payload) <= 2048)
            check(dt.datetime.fromisoformat(submitted).tzinfo is not None)
            check(type(expected) in (int, str) and str(expected).isdigit())
            guard(rev, int(expected))
            rid, answer = execute(d, action, json.loads(payload))
            if rid:
                rev = write(db, rev, d)
            result = [
                key,
                "saved" if rid else "read",
                rev,
                rid or "",
                now(),
                "",
                json.dumps(answer) if answer else "",
            ]
        except Conflict:
            result[5] = "stale revision"
        except (TypeError, ValueError, AttributeError, KeyError, IndexError) as exc:
            if str(exc) in ("duplicate", "ambiguous or missing", "schedule or kind"):
                result[5] = str(exc)
        db.execute("insert into receipts values(?,?)", (key, json.dumps(result)))
    return result


def poll(session, base, db):
    def api(r, values=None):
        resp = session.request(
            "GET" if values is None else "PUT",
            base + r,
            params=(
                {"valueRenderOption": "FORMULA"}
                if values is None
                else {"valueInputOption": "RAW"}
            ),
            json=None if values is None else {"values": values},
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json().get("values", [])

    check(api("Status!B2") == [["reserve-link/1"]])
    commands = api("Commands!A2:F2001")
    receipts = api("Receipts!A2:G2001")
    count = 0
    for i, line in enumerate(commands):
        if not line or i < len(receipts) and receipts[i]:
            continue
        api(f"Receipts!A{i+2}:G{i+2}", [process(db, line, i + 2)])
        count += 1
        if count == 5:
            break
    api("Status!B3:B5", [["online"], [now()], [read(db)[0]]])


if __name__ == "__main__":
    from google.oauth2.service_account import Credentials
    from google.auth.transport.requests import AuthorizedSession

    creds = Credentials.from_service_account_file(
        Path(os.environ["CREDENTIALS_DIRECTORY"]) / "google.json",
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    session = AuthorizedSession(creds)
    base = (
        "https://sheets.googleapis.com/v4/spreadsheets/"
        + os.environ["SHEET_ID"]
        + "/values/"
    )
    db = connect()
    path = DB.parent / "link.json"
    while True:
        try:
            poll(session, base, db)
            state = "connected"
        except Exception:
            state = "failed"
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(state=state, checked=now())))
        temp.replace(path)
        time.sleep(30)
