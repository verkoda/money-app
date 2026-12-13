import csv, io, calendar, zipfile, datetime as dt, json, re, copy
from core import blank, row, cents, check, prototype, validate, summary, normalize_bill_dates

COLUMNS = "year month name kind amount due_date status annual_month include_in_gross_bills debt notes paid method line_notes".split()
COLORS = {
    "00FF00": "cleared",
    "00FF7F": "cleared",
    "FF00FF": "partial",
    "FFFF00": "pending",
    "FF9900": "moved",
    "FFA500": "moved",
    "00FFFF": "forecast",
    "FFFFFF": "unmarked",
}


def export(d=None):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(COLUMNS)

    def safe(s):
        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s

    def usd(v):
        return "" if v is None else f"{v/100:.2f}"

    if d:
        for y, o in d["years"].items():
            for r in o["rows"]:
                for i, c in enumerate(r["months"]):
                    if r["annualMonth"] in (None, i):
                        w.writerow(
                            [
                                y,
                                i + 1,
                                safe(r["name"]),
                                r["kind"],
                                usd(c["amount"]),
                                c["date"] or r["day"],
                                c["status"],
                                i + 1 if r["annualMonth"] != None else "",
                                r["include"],
                                r["debt"],
                                safe(c["note"]),
                                usd(c["paid"]),
                                r["method"],
                                safe(r["notes"]),
                            ]
                        )
    return out.getvalue().encode("utf-8-sig")


def norm(x):
    return re.sub("[^a-z0-9]+", "_", str(x or "").lower()).strip("_")


def number(x):
    if x in ("", None):
        return None
    if type(x) == str:
        x = x.strip().removeprefix("$")
        if "," in x:
            check(
                re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d{1,2})?", x),
                "Bad thousands grouping",
            )
        x = x.replace(",", "")
    return cents(x)


def integer(x):
    if x in ("", None):
        return None
    if isinstance(x, dt.date):
        return x.day
    check(re.fullmatch(r"\d{1,4}", str(x)), "Expected whole number")
    return int(x)


def flag(x, default):
    if x in ("", None):
        return default
    s = str(x).lower()
    check(s in ("true", "yes", "1", "false", "no", "0"), "Invalid boolean")
    return s in ("true", "yes", "1")


def month(x):
    if isinstance(x, dt.date):
        return x.month
    for i in range(1, 13):
        if norm(x) in (
            calendar.month_abbr[i].lower(),
            calendar.month_name[i].lower(),
            str(i),
        ):
            return i
    raise ValueError("Invalid month")


def sheets(raw, ext, warnings):
    if ext == "csv":
        yield "CSV", [
            [(v, None, None) for v in r]
            for r in csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
        ]
        return
    check(ext == "xlsx", "Choose CSV, XLSX or JSON")
    import openpyxl

    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(sum(i.file_size for i in z.infolist()) < 16000000, "Workbook too large")
    a = openpyxl.load_workbook(io.BytesIO(raw), keep_links=False)
    b = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, keep_links=False)
    for ws in a:
        check(ws.max_row * ws.max_column < 100000, "Sheet too large")
        data = []
        for cells in ws.rows:
            values = []
            for c in cells:
                value = c.value
                if c.data_type == "f":
                    value = b[ws.title][c.coordinate].value
                    warnings.append(
                        f"{ws.title} {c.coordinate} formula, verify cached result {value}"
                    )
                    if value is None:
                        value = "#UNCALCULATED"
                color = c.fill.fgColor
                values.append(
                    (
                        value,
                        (
                            (color.rgb[-6:].upper() if color.type == "rgb" else "?")
                            if c.fill.patternType == "solid"
                            else None
                        ),
                        c.comment.text if c.comment else None,
                    )
                )
            data.append(values)
        yield ws.title, data


def parse(raw, ext):
    warnings = []
    errors = []
    changes = []
    accounts = []
    seen = set()
    checks = []
    if ext == "json":
        return (
            prototype(json.loads(raw)),
            ["JSON replaces the whole ledger and debt list."],
            [],
            [],
            [],
        )
    for title, lines in sheets(raw, ext, warnings):
        if norm(title) in ("averages", "average"):
            warnings.append(
                title + " retained as original only. Trends recomputes averages."
            )
            continue
        cc = norm(title) == "cc_tracker"
        year = re.search(r"(19|20|21)\d\d", title)
        head = None
        section = "bill"
        for n, line in enumerate(lines, 1):
            vals = [x[0] for x in line]
            loc = f"{title} row {n}"
            if not any(x not in ("", None) for x in vals):
                continue
            if head is None:
                aliases = dict(
                    bill="name",
                    bills="name",
                    bill_name="name",
                    account="name",
                    account_name="name",
                    due="due_date",
                    due_day="due_date",
                    day="due_date",
                    type="kind",
                    credit_limit="limit",
                    monthly_payment="payment",
                    current_balance="balance",
                    renewal_month="annual_month",
                )
                h = [aliases.get(norm(x), norm(x)) for x in vals]
                if "name" not in h:
                    warnings.append(loc + " skipped before header")
                    continue
                head = h
                months = {}
                for j, v in enumerate(vals):
                    try:
                        months[j] = month(v)
                    except ValueError:
                        pass
                if len(set(filter(bool, head))) != len(list(filter(bool, head))):
                    errors.append(loc + " duplicate headers")
                if (
                    not cc
                    and not months
                    and not {"year", "month", "amount"} <= set(head)
                ):
                    errors.append(loc + " missing month/amount columns")
                if not cc and not months and "kind" not in head:
                    errors.append(loc + " missing kind")
                for j, k in enumerate(h):
                    if (
                        k
                        and k
                        not in COLUMNS
                        + [
                            "balance",
                            "payment",
                            "apr",
                            "limit",
                            "total",
                            "annual_total",
                        ]
                        and j not in months
                    ):
                        warnings.append(loc + " unmapped column " + k)
                continue
            try:
                check(len(vals) <= len(head), "Extra fields")
                fields = dict(zip(head, vals))
                get = fields.get
                name = str(get("name") or "").strip()
                check(name, "Missing name")
                if cc:
                    import uuid

                    apr = get("apr")
                    accounts.append(
                        dict(
                            id=str(uuid.uuid4()),
                            name=name,
                            history=[],
                            apr=(
                                None
                                if apr in ("", None)
                                else float(str(apr).rstrip("%"))
                            ),
                            **{
                                k: number(get(k))
                                for k in ("balance", "payment", "limit")
                            },
                        )
                    )
                    warnings.append(
                        loc + " verify account balance and APR in percentage points"
                    )
                    continue
                if norm(name) in (
                    "income",
                    "bills",
                    "annual_subscriptions",
                    "expenses",
                ) and not any(vals[j] not in (None, "") for j in months):
                    section = "income" if norm(name) == "income" else "bill"
                    warnings.append(loc + " section " + name)
                    continue
                y = str(integer(get("year") or (year and year[0])))
                check(y != "None", "Missing year")
                if norm(name) in (
                    "gross_pay",
                    "gross_bills",
                    "after_bill_pay",
                    "total_debt",
                    "total_debt_payments",
                ):
                    checks.append(
                        (y, norm(name), {i: vals[j] for j, i in months.items()}, loc)
                    )
                    continue
                kind = norm(get("kind")) or (
                    "income"
                    if re.search(r"paycheck|pay \d|income|salary", name, re.I)
                    else section
                )
                if not get("kind"):
                    warnings.append(loc + " inferred " + kind + " for " + name)
                a = get("annual_month")
                annual = month(a) - 1 if a not in (None, "") else None
                due = integer(get("due_date"))
                meta = dict(
                    annualMonth=annual,
                    include=flag(get("include_in_gross_bills"), True),
                    debt=flag(get("debt"), False),
                    method=get("method") or "manual",
                    notes=str(get("line_notes") or ""),
                )
                total = 0
                for j, i in (
                    months or {head.index("amount"): month(get("month"))}
                ).items():
                    v, color, note = line[j]
                    if annual not in (None, i - 1):
                        check(
                            months and v in (None, "") and not note,
                            "Value outside renewal month",
                        )
                        continue
                    key = (y, name.casefold(), kind, i)
                    check(key not in seen, "Duplicate input " + name)
                    seen.add(key)
                    status = norm(get("status")) or COLORS.get(color, "unmarked")
                    if color and color not in COLORS:
                        warnings.append(
                            loc + f" month {i} unmapped fill {color}, review {status}"
                        )
                    c = dict(
                        amount=number(v),
                        paid=number(get("paid")),
                        note="\n".join(filter(None, [str(get("notes") or ""), note])),
                        status=status,
                        date=due,
                    )
                    total += c["amount"] or 0
                    changes.append((y, name, kind, i - 1, meta, c))
                source = get("annual_total") or get("total")
                if source not in (None, "") and number(source) != total:
                    warnings.append(loc + " annual total differs from sum")
            except (ValueError, TypeError, IndexError) as e:
                errors.append(loc + " " + str(e))
        if not head:
            errors.append(title + " header not recognized")
    return None, warnings, errors, changes, (accounts, checks)


def preview(d, raw, ext, policy):
    check(policy in ("review", "skip", "replace"))
    whole, warnings, errors, changes, extra = parse(raw, ext)
    conflicts = []
    items = []
    count = 0
    if whole:
        result = whole
        for y, o in whole["years"].items():
            for r in o["rows"]:
                items.append(
                    [y, r["name"], r["kind"], [c["amount"] for c in r["months"]]]
                )
        items.extend(["Debt", b["name"], b["balance"]] for b in whole["debts"])
        count = len(items)
    else:
        result = copy.deepcopy(d)
        accounts, checks = extra
        originals = {r["id"] for o in d["years"].values() for r in o["rows"]}
        for y, name, kind, m, meta, c in changes:
            rs = result["years"].setdefault(y, dict(rows=[]))["rows"]
            matches = [
                r
                for r in rs
                if r["name"].casefold() == name.casefold() and r["kind"] == kind
            ]
            if len(matches) > 1:
                errors.append(name + " ambiguous")
                continue
            if not matches:
                r = row(name, kind)
                r.update(meta)
                rs.append(r)
            else:
                r = matches[0]
                if r["id"] in originals:
                    conflicts.append(f"{y}/{m+1} {name}")
                    if policy != "replace":
                        continue
                if any(r[k] != v for k, v in meta.items()):
                    errors.append(name + " conflicting line settings")
                    continue
            r["months"][m] = c
            items.append([y, m + 1, name, kind, c])
            count += 1
        account_names = set()
        for a in accounts:
            k = a["name"].casefold()
            check(k not in account_names, "Duplicate account")
            account_names.add(k)
            matches = [b for b in result["debts"] if b["name"].casefold() == k]
            if matches:
                check(len(matches) == 1, "Ambiguous debt")
                conflicts.append(a["name"])
                if policy != "replace":
                    continue
                a["id"] = matches[0]["id"]
                a["history"] = matches[0]["history"]
                result["debts"].remove(matches[0])
            result["debts"].append(a)
            items.append(a)
            count += 1
        for y, label, values, loc in checks:
            k = {
                "gross_pay": "income",
                "gross_bills": "bills",
                "after_bill_pay": "after",
            }.get(label, "debt")
            for i, v in values.items():
                if v in ("", None):
                    continue
                try:
                    if number(v) != summary(result, y, i - 1)[k]:
                        warnings.append(f"{loc} month {i} {label} mismatch")
                except (KeyError, ValueError):
                    warnings.append(loc + " verify " + label)
    try:
        validate(result)
        normalize_bill_dates(result)
    except ValueError as e:
        errors.append(str(e))
    return result, dict(
        warnings=warnings,
        errors=errors,
        conflicts=conflicts,
        items=items,
        count=count,
        ready=bool(count and not errors and (not conflicts or policy != "review")),
    )
