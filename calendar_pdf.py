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


def draw_brand_mark(p, x, y, size=43):
    """The Ledger monogram, in an ink-efficient print treatment.
    Geometry matches assets/reserve-icon.svg; no raster dependency.
    """
    p.saveState()
    p.translate(x, y + size)
    p.scale(size / 512, -size / 512)
    p.setFillColor("#C45525")
    ribbon = p.beginPath()
    ribbon.moveTo(210, 299)
    ribbon.lineTo(258, 299)
    ribbon.lineTo(258, 395)
    ribbon.lineTo(234, 376)
    ribbon.lineTo(210, 395)
    ribbon.close()
    p.drawPath(ribbon, stroke=0, fill=1)
    p.setFillColor("#3D1C09")
    mark = p.beginPath()
    mark.moveTo(146, 365)
    mark.lineTo(146, 133)
    mark.lineTo(262, 133)
    mark.curveTo(325, 133, 361, 172, 361, 222)
    mark.curveTo(361, 270, 331, 303, 284, 311)
    mark.lineTo(365, 381)
    mark.lineTo(308, 381)
    mark.lineTo(230, 313)
    mark.lineTo(202, 313)
    mark.lineTo(202, 278)
    mark.lineTo(261, 278)
    mark.curveTo(300, 278, 321, 256, 321, 222)
    mark.curveTo(321, 188, 299, 170, 262, 170)
    mark.lineTo(182, 170)
    mark.lineTo(182, 365)
    mark.curveTo(182, 389, 146, 389, 146, 365)
    mark.close()
    p.drawPath(mark, stroke=0, fill=1)
    p.setFillColor("#C45525")
    for yy in (188, 220, 252):
        p.roundRect(208, yy, 87, 10, 5, stroke=0, fill=1)
    p.restoreState()


def brand_header(p, label, y, m, sub, t):
    # Keep the existing calendar geometry, including overflow capacity.
    draw_brand_mark(p, 12, 532, 66)
    label(72, 569, calendar.month_name[m + 1] + " " + str(y), 21, "#3D1C09")
    label(72, 551, "RESERVE   /   " + sub, 10, "#70594D")
    label(447, 571, f"Gross bills   ${t['bills']/100:,.2f}", 15)
    label(447, 552, f"{t['unknown']} unknown   /   {t['forecast']} estimates included in schedule")
    p.saveState()
    p.setStrokeColor("#794124")
    p.setLineWidth(0.65)
    p.line(25, 539, 767, 539)
    p.restoreState()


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


def generate_overflow(d, y, m):
    out = io.BytesIO()
    p = Canvas(out, pagesize=(792, 612))
    p.setTitle("RESERVE household calendar")
    p.setAuthor("RESERVE")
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
        brand_header(p, label, y, m, sub, t)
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



def adaptive_calendar(d, y, m):
    """Prefer a single readable Letter page; return None if it cannot fit."""
    weeks = calendar.Calendar(6).monthdayscalendar(y, m + 1)
    last = calendar.monthrange(y, m + 1)[1]
    entries = {i: [] for i in range(32)}
    for r in d['years'][str(y)]['rows']:
        if r['annualMonth'] not in (None, m):
            continue
        c = r['months'][m]
        day = c['date'] or r['day'] or 0
        prefix = 'Income · ' if r['kind'] == 'income' else '' if r['include'] else 'Detail · '
        price = 'Unknown' if c['amount'] is None else f"${c['amount']/100:,.2f}"
        entries[day if day <= last else 0].append((prefix + r['name'], price + ' / ' + LABEL[c['status']]))
    def wrap_at(text, width, size):
        # Break at whitespace where possible, but never clip long tokens.
        result, line = [], ''
        for word in text.split():
            trial = (line + ' ' + word).strip()
            if pdfmetrics.stringWidth(trial, 'Ledger', size) <= width:
                line = trial
                continue
            if line:
                result.append(line)
                line = ''
            for ch in word:
                if line and pdfmetrics.stringWidth(line + ch, 'Ledger', size) > width:
                    result.append(line)
                    line = ''
                line += ch
        if line:
            result.append(line)
        return result or ['']
    def blocks(items, width, size):
        return [[(s, False) for s in wrap_at(name, width, size)] +
                [(s, True) for s in wrap_at(detail, width, size)]
                for name, detail in items]
    def block_height(items, leading, gap):
        return sum(len(b) * leading + gap for b in items)
    # Slightly smaller type only if the ordinary layout cannot fit.
    for size in (9, 8.5, 8, 7.5):
        leading, gap = size + 1.2, 2
        cells = {i: blocks(entries[i], 96, size) for i in range(1, 32)}
        undated = [[], [], []]
        for block in blocks(entries[0], 234, size):
            dest = min(undated, key=lambda col: block_height(col, leading, gap))
            dest.append(block)
        extra = 0 if not entries[0] else 22 + max(block_height(col, leading, gap) for col in undated)
        available = 465 - extra
        minimums = [max(46, 22 + max((block_height(cells[day], leading, gap) for day in week if day), default=0)) for week in weeks]
        if sum(minimums) <= available:
            break
    else:
        return None
    # Equalize week heights as far as possible without squeezing busy weeks.
    heights = list(minimums)
    remaining = available - sum(heights)
    while remaining > 0.01:
        smallest = min(heights)
        indices = [i for i, h in enumerate(heights) if abs(h - smallest) < 0.001]
        higher = [h for h in heights if h > smallest + 0.001]
        add = min(remaining / len(indices), min(higher) - smallest if higher else remaining / len(indices))
        for i in indices:
            heights[i] += add
        remaining -= add * len(indices)
    out = io.BytesIO()
    p = Canvas(out, pagesize=(792, 612))
    p.setTitle('RESERVE household calendar')
    p.setAuthor('RESERVE')
    def label(x, yy, text, font_size=9, color='#29211E'):
        p.setFillColor(color)
        p.setFont('Ledger', font_size)
        p.drawString(x, yy, text)
    t = summary(d, y, m)
    brand_header(p, label, y, m, "Household calendar", t)
    for j, name in enumerate('SUN MON TUE WED THU FRI SAT'.split()):
        label(29 + j * 106, 526, name, 9, '#70594D')
    p.setStrokeColorRGB(0.78, 0.72, 0.66)
    p.setLineWidth(0.5)
    def draw_blocks(items, x, yy):
        for block in items:
            for s, dim in block:
                label(x, yy, s, size, '#8C4C32' if dim else '#29211E')
                yy -= leading
            yy -= gap
    top = 518
    for week, h in zip(weeks, heights):
        for j, day in enumerate(week):
            x = 25 + 106*j
            if not day:
                p.setFillColor('#F6F2EE')
                p.rect(x, top-h, 106, h, stroke=1, fill=1)
                continue
            p.rect(x, top-h, 106, h)
            label(x+5, top-12, str(day), 10, '#70594D')
            draw_blocks(cells[day], x+5, top-24)
        top -= h
    if extra:
        label(25, top-12, 'DATE NEEDED / OUTSIDE THIS MONTH', 9, '#8C4C32')
        for j, col in enumerate(undated):
            draw_blocks(col, 30+j*247, top-24)
    label(25, 39, 'Open = unreconciled   Cleared = paid in full   Partial = part paid   Pending = paid, awaiting clearance   Moved = second account', 8)
    label(25, 26, 'Est. = forecast   Unknown = no amount   Detail = excluded from bills', 8)
    label(715, 26, 'Page 1', 8)
    p.showPage()
    p.save()
    return out.getvalue()


def generate(d, y, m):
    return adaptive_calendar(d, y, m) or generate_overflow(d, y, m)
