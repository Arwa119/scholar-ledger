"""One-page A4 fund term report, drawn with reportlab's canvas and built-in fonts only."""
import io
from datetime import datetime

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .db import DEMO_LINE, UPLOADS

INK, KASHI, TEAL, MARIGOLD = HexColor("#1E2A47"), HexColor("#2A5BA8"), HexColor("#1C7A6C"), HexColor("#E2A62B")
RULE, MUTED = HexColor("#D6DEE3"), HexColor("#55607A")
TINTS = [(HexColor("#DCE5F4"), KASHI), (HexColor("#D4EBE7"), TEAL), (HexColor("#FBEFD3"), HexColor("#7A5510"))]
W, H = A4
M = 40  # page margin
MAX_ROWS = 12


def _fit(text, font, size, width):
    """Truncate to one line that fits the width."""
    text = text or ""
    if stringWidth(text, font, size) <= width:
        return text
    while text and stringWidth(text + "...", font, size) > width:
        text = text[:-1]
    return text.rstrip() + "..."


def build_pdf(d) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    fund, term, summ = d["fund"], d["term"], d["summary"]
    c.setTitle(f'{fund["name"]}: {term["name"]}')
    c.setAuthor(d["trust_name"])

    # Header band with the marigold plaque ribbon.
    c.setFillColor(INK)
    c.rect(0, H - 104, W, 104, stroke=0, fill=1)
    c.setFillColor(MARIGOLD)
    c.rect(M, H - 88, 6, 64, stroke=0, fill=1)
    c.setFillColor(HexColor("#C9D3E6"))
    c.setFont("Helvetica", 10)
    c.drawString(M + 18, H - 36, d["trust_name"])
    c.setFillColor(white)
    c.setFont("Times-Bold", 24)
    c.drawString(M + 18, H - 64, _fit(fund["name"], "Times-Bold", 24, W - 2 * M - 20))
    c.setFillColor(HexColor("#C9D3E6"))
    c.setFont("Helvetica", 11)
    c.drawString(M + 18, H - 82, f'Supported by the {fund["family_name"]} family')

    # Term line.
    y = H - 136
    c.setFillColor(INK)
    c.setFont("Times-Bold", 17)
    c.drawString(M, y, f'Term report: {term["name"]}')
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9.5)
    c.drawString(M, y - 15, f'{_date(term["start_date"])} to {_date(term["end_date"])}')

    # Three-figure summary row.
    y -= 70
    avg = summ["avg_attendance"]
    figures = [(str(summ["scholars"]), "scholars supported", INK),
               (f"{avg}%" if avg is not None else "None yet", "average attendance", TEAL),
               (str(summ["achievements"]), "achievements recorded", INK)]
    for i, (big, label, colour) in enumerate(figures):
        x = M + i * 108
        c.setFillColor(colour)
        c.setFont("Helvetica-Bold", 24)
        c.drawString(x, y + 20, big)
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 9)
        c.drawString(x, y + 6, label)

    _trend(c, d["trend"], M + 360, y - 2, W - M - (M + 360), 62)

    # Scholar table.
    y -= 30
    c.setStrokeColor(RULE)
    c.setLineWidth(1)
    cols = [M, M + 36, M + 132, M + 190, M + 252, M + 296]  # avatar, name, class, attendance, grade, achievement
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Bold", 9)
    for x, label in zip(cols[1:], ["Scholar", "Class", "Attendance", "Grade", "This term"]):
        c.drawString(x, y, label)
    y -= 8
    c.line(M, y, W - M, y)

    rows = d["scholars"][:MAX_ROWS]
    row_h = 40
    for r in rows:
        y -= row_h
        mid = y + row_h / 2
        tint, ink = TINTS[sum(map(ord, r["initials"])) % 3]
        c.setFillColor(tint)
        c.circle(M + 13, mid, 13, stroke=0, fill=1)
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", 9.5)
        c.drawCentredString(M + 13, mid - 3.5, r["initials"])
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(cols[1], mid - 3.5, _fit(f'{r["first_name"]} {r["last_initial"]}.', "Helvetica-Bold", 10.5, 92))
        c.setFont("Helvetica", 10)
        c.drawString(cols[2], mid - 3.5, _fit(r["class_name"], "Helvetica", 10, 54))
        ach_w = W - M - cols[5] - 10 - (36 if r.get("photo_path") else 0)
        if r["attendance_pct"] is None:
            c.setFillColor(MUTED)
            c.setFont("Helvetica-Oblique", 9.5)
            c.drawString(cols[3], mid - 3.5, "Progress for this term is still being recorded.")
        else:
            c.setFillColor(TEAL)
            c.drawString(cols[3], mid - 3.5, f'{r["attendance_pct"]}%')
            c.setFillColor(INK)
            c.setFont("Helvetica-Bold", 10)
            c.drawString(cols[4] + 10, mid - 3.5, r["grade_band"])
            lines = simpleSplit(r["achievement"], "Helvetica", 9, ach_w)
            if len(lines) > 2:
                lines = [lines[0], _fit(" ".join(lines[1:]), "Helvetica", 9, ach_w)]
            note = _fit(r["note"], "Helvetica-Oblique", 8, ach_w) if r["note"] else None
            ty = mid + (len(lines) + bool(note) - 1) * 5.5 - 3
            c.setFillColor(MARIGOLD)
            c.circle(cols[5] + 3, ty + 3, 2.5, stroke=0, fill=1)
            c.setFillColor(INK)
            c.setFont("Helvetica", 9)
            for line in lines:
                c.drawString(cols[5] + 10, ty, line)
                ty -= 11
            if note:
                c.setFillColor(MUTED)
                c.setFont("Helvetica-Oblique", 8)
                c.drawString(cols[5] + 10, ty, note)
        if r.get("photo_path"):
            try:
                c.drawImage(ImageReader(str(UPLOADS / r["photo_path"])), W - M - 30, y + 5, 30, 30,
                            preserveAspectRatio=True, anchor="c", mask="auto")
            except Exception:
                pass  # a missing or unreadable photo must never break the report
        c.setStrokeColor(RULE)
        c.line(M, y, W - M, y)

    # Notes under the table.
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9.5)
    extra = len(d["scholars"]) - len(rows)
    for line in ([f"And {extra} more scholar{'s' if extra != 1 else ''}."] if extra > 0 else []) + (
            [f"{d['hidden_count']} more scholar{'s' if d['hidden_count'] != 1 else ''}, not named at the family's request."]
            if d["hidden_count"] else []):
        y -= 18
        c.drawString(M, y, line)
    if not d["scholars"] and not d["hidden_count"]:
        y -= 18
        c.drawString(M, y, "No scholars are linked to this fund yet.")

    # Footer.
    c.setStrokeColor(RULE)
    c.line(M, 74, W - M, 74)
    c.setFillColor(INK)
    c.setFont("Helvetica", 9)
    if d.get("share_url"):
        c.drawString(M, 58, f'Private link: {d["share_url"]}')
    c.drawString(M, 44, f'Generated {datetime.now().strftime("%d %B %Y")} by the school office, {d["trust_name"]}.')
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(M, 30, DEMO_LINE)

    c.showPage()
    c.save()
    return buf.getvalue()


def _date(s):
    return datetime.fromisoformat(s).strftime("%d %b %Y")


def _trend(c, trend, x, y, w, h):
    """Small attendance line across terms; y is the bottom edge."""
    pts = [t for t in trend if t["avg_attendance"] is not None]
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8.5)
    c.drawString(x, y + h + 4, "Attendance across terms")
    if not pts:
        return
    lo, hi = min(min(p["avg_attendance"] for p in pts) - 5, 80), 100
    step = (w - 52) / max(len(pts) - 1, 1)  # 26pt inset keeps term labels inside the box
    xy = [(x + 26 + i * step if len(pts) > 1 else x + w / 2, y + 12 + (p["avg_attendance"] - lo) / (hi - lo) * (h - 22))
          for i, p in enumerate(pts)]
    c.setStrokeColor(RULE)
    c.line(x, y + 12, x + w, y + 12)
    c.setStrokeColor(TEAL)
    c.setLineWidth(1.6)
    for a, b in zip(xy, xy[1:]):
        c.line(*a, *b)
    c.setLineWidth(1)
    for (px, py), p in zip(xy, pts):
        c.setFillColor(TEAL)
        c.circle(px, py, 2.6, stroke=0, fill=1)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 8)
        c.drawCentredString(px, py + 5, f'{p["avg_attendance"]}%')
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 7.5)
        c.drawCentredString(px, y + 2, p["term_name"])
