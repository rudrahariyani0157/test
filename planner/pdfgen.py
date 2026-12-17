from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, PageBreak
from xml.sax.saxutils import escape as e

GREEN, GOLD, PALE = colors.HexColor("#10281d"), colors.HexColor("#b9892f"), colors.HexColor("#eef2ec")


def make_pdf(it, brand, operator_quote=None):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=it["title"])
    S = lambda n, **k: ParagraphStyle(n, fontName=k.pop("f", "Helvetica"), **k)
    h1 = S("h1", f="Helvetica-Bold", fontSize=24, leading=28, textColor=GREEN, alignment=TA_CENTER)
    sub = S("sub", fontSize=10, leading=14, textColor=GOLD, alignment=TA_CENTER)
    h2 = S("h2", f="Helvetica-Bold", fontSize=13, leading=17, textColor=GREEN, spaceBefore=12, spaceAfter=5)
    body = S("b", fontSize=9.5, leading=14, textColor=colors.HexColor("#222222"))
    small = S("s", fontSize=8.5, leading=12, textColor=colors.HexColor("#555555"))
    dh = S("dh", f="Helvetica-Bold", fontSize=10.5, leading=14, textColor=GREEN)
    price = S("p", f="Helvetica-Bold", fontSize=26, leading=30, textColor=colors.white, alignment=TA_CENTER)
    pl = S("pl", fontSize=9, textColor=colors.HexColor("#e6d7b0"), alignment=TA_CENTER)
    st = []
    st += [Paragraph(e(brand.upper()), sub), Spacer(1, 6), Paragraph(e(it["title"].upper()), h1), Spacer(1, 4),
           Paragraph(e(f"{it['duration']} · {it['guests']} · from {it['start']}"), sub), Spacer(1, 10)]
    band = Table([[Paragraph(f"USD {it['price_pp']:,.0f}", price)], [Paragraph("PER PERSON · " + e(f"{it['travellers']} TRAVELLERS · TOTAL USD {it['total']:,.0f}"), pl)]], colWidths=[174 * mm])
    band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GREEN), ("TOPPADDING", (0, 0), (-1, 0), 10), ("BOTTOMPADDING", (0, 1), (-1, 1), 10)]))
    st += [band, Spacer(1, 8)]
    glance = [["Route", it["route"]], ["Season", it["season"]], ["Travellers", it["guests"]], ["Vehicle", "4x4 Safari Land Cruiser, pop-up roof"]]
    t = Table([[Paragraph(f"<b>{a}</b>", small), Paragraph(e(b), body)] for a, b in glance], colWidths=[32 * mm, 142 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PALE), ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    st += [t, Paragraph("The migration in context", h2)]
    ph = Table([[Paragraph(f"<b>{p['when']}</b><br/>{e(p['what'])}", small) for p in it["phases"]]], colWidths=[174 * mm / len(it["phases"])] * len(it["phases"]))
    ph.setStyle(TableStyle([("BACKGROUND", (i, 0), (i, 0), colors.HexColor("#f3e3bd") if p["now"] else PALE) for i, p in enumerate(it["phases"])] +
                           [("BOX", (0, 0), (-1, -1), 0.4, GOLD), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.white)]))
    st += [ph, Spacer(1, 4), Paragraph(e(it["calving_note"]), small), Paragraph("Your journey, day by day", h2)]
    for d in it["days"]:
        blk = Table([[Paragraph(f"<font color='#b9892f'>DAY {d['n']}</font> | {e(d['title'])}", dh)], [Paragraph(e(d["body"]), body)],
                     [Paragraph(f"Meals: {e(d['meals'])} | Overnight: {e(d['overnight'])}", small)]], colWidths=[174 * mm])
        blk.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f7f8f5")), ("LINEBEFORE", (0, 0), (0, -1), 2.5, GOLD),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        st += [KeepTogether([blk]), Spacer(1, 5)]
    st.append(Paragraph("Package inclusions", h2))
    st += [Paragraph("• " + e(x), body) for x in it["inclusions"]]
    st.append(Paragraph("Not included", h2))
    st += [Paragraph("• " + e(x), body) for x in it["exclusions"]]
    st.append(Paragraph("Important notes", h2))
    st += [Paragraph("• " + e(x), small) for x in it["notes"]]
    if operator_quote:
        st += [PageBreak(), Paragraph("Operator cost breakdown (internal)", h2)]
        rows = [["Item", "Detail", "USD"]] + [[Paragraph(e(l["label"]), small), Paragraph(e(l["detail"]), small), f"{l['amount']:,.2f}"] for l in operator_quote["lines"]]
        if operator_quote["margin"]: rows.append(["Margin", "", f"{operator_quote['margin']:,.2f}"])
        rows.append(["TOTAL", "", f"{operator_quote['total']:,.2f}"])
        tb = Table(rows, colWidths=[75 * mm, 77 * mm, 22 * mm], repeatRows=1)
        tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                                ("ALIGN", (2, 0), (2, -1), "RIGHT"), ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        st.append(tb)
    def foot(c, d):
        c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(colors.grey)
        c.drawString(18 * mm, 9 * mm, f"{brand} | Tanzania"); c.drawRightString(A4[0] - 18 * mm, 9 * mm, f"Page {d.page}"); c.restoreState()
    doc.build(st, onFirstPage=foot, onLaterPages=foot)
    return buf.getvalue()
