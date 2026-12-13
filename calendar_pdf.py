import io, calendar, os
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from core import summary

font = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
pdfmetrics.registerFont(TTFont("Ledger", font if os.path.exists(font) else "Vera.ttf"))
LABEL = dict(
    cleared="Cleared",
    partial="Partial",
    pending="Pending",
    moved="Moved",
    forecast="Est.",
    unmarked="Open",
)


def wrap(s, width=98):
    line = ""
    for ch in s:
        if pdfmetrics.stringWidth(line + ch, "Ledger", 8.5) > width:
            cut = line.rfind(" ")
            if cut > 0:
                yield line[:cut]
                line = line[cut + 1 :]
            else:
                yield line
                line = ""
        line += ch
    yield line


def generate(d, y, m):
    out = io.BytesIO()
    p = Canvas(out, pagesize=(792, 612))
    p.setTitle("RESERVE household calendar")
    weeks = calendar.Calendar(6).monthdayscalendar(y, m + 1)
    h = 462 / len(weeks)
    capacity = int((h - 18) / 10)
    lines = {i: [] for i in range(32)}
    for r in d["years"][str(y)]["rows"]:
        if r["annualMonth"] not in (None, m):
            continue
        c = r["months"][m]
        day = c["date"] or r["day"] or 0
        if day > calendar.monthrange(y, m + 1)[1]:
            day = 0
        price = "Unknown" if c["amount"] is None else f"${c['amount']/100:,.2f}"
        prefix = (
            "Income · "
            if r["kind"] == "income"
            else "" if r["include"] else "Detail · "
        )
        block = [(s, False) for s in wrap(prefix + r["name"])] + [
            (s, True) for s in wrap(price + " / " + LABEL[c["status"]])
        ]
        target = lines[day]
        size = capacity if day else 44
        left = size - len(target) % size
        if len(block) > left and left < size:
            target.extend([("", False)] * left)
        target.extend(block)
    t = summary(d, y, m)

    def label(x, y, text, size=9, color="#29211E"):
        p.setFillColor(color)
        p.setFont("Ledger", size)
        p.drawString(x, y, text)

    def header(sub):
        label(25, 569, calendar.month_name[m + 1] + " " + str(y), 21, "#8C4C32")
        label(25, 551, "RESERVE   /   " + sub, 10, "#70594D")
        label(447, 571, f"Gross bills   ${t['bills']/100:,.2f}", 15)
        label(
            447,
            552,
            f"{t['unknown']} unknown   /   {t['forecast']} estimates included in schedule",
        )
        label(
            25,
            48,
            "Open = unreconciled     Cleared = paid in full     Partial = part paid     Pending = paid, awaiting clearance     Moved = second account",
        )
        label(
            25,
            32,
            "Est. = forecast     Unknown = no amount     Detail = excluded from bills     + = see next page",
        )
        label(715, 32, "Page " + str(p.getPageNumber()))

    header("Household calendar")
    for j, name in enumerate("SUN MON TUE WED THU FRI SAT".split()):
        label(29 + j * 106, 526, name)
    overflow = []
    for i, week in enumerate(weeks):
        for j, day in enumerate(week):
            x = 25 + 106 * j
            top = 518 - h * i
            p.setStrokeColorRGB(0.78, 0.72, 0.66)
            p.rect(x, top - h, 106, h)
            if not day:
                continue
            entries = lines[day]
            label(
                x + 4,
                top - 12,
                str(day) + ("   +" if len(entries) > capacity else ""),
                10,
            )
            for k, (s, dim) in enumerate(entries[:capacity]):
                label(x + 4, top - 23 - 10 * k, s, 8.5, "#8C4C32" if dim else "#29211E")
            if len(entries) > capacity:
                overflow.append((str(day), entries[capacity:]))
    if lines[0]:
        label(580, 526, "Undated items follow")
        overflow.append(("Date needed", lines[0]))
    p.showPage()
    column = 0
    for day, items in overflow:
        items = [pair for pair in items if pair[0]]
        while items:
            if column == 0:
                header("Continued dates and exceptions")
            x = 25 + column * 106
            p.setStrokeColorRGB(0.78, 0.72, 0.66)
            p.rect(x, 58, 106, 465)
            label(x + 4, 507, day, 10)
            cut = 43
            if len(items) > cut:
                while cut and not items[cut - 1][1]:
                    cut -= 1
                if not cut:
                    cut = 43
            for i, (s, dim) in enumerate(items[:cut]):
                label(x + 4, 493 - i * 10, s, 8.5, "#8C4C32" if dim else "#29211E")
            del items[:cut]
            column = (column + 1) % 7
            if not column:
                p.showPage()
    if column:
        p.showPage()
    p.save()
    return out.getvalue()
