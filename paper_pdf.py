"""Render a saved original Phantom manuscript, never a third-party PDF."""
import io, re, html
def available():
    try:
        import reportlab
        return True
    except ImportError:return False
def render_pdf(content,name):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import letter
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Deck",fontName="Helvetica-Bold",fontSize=10,leading=13,textColor=HexColor("#10705e"),spaceAfter=16))
    styles.add(ParagraphStyle(name="PaperBody",fontName="Helvetica",fontSize=10.5,leading=16,spaceAfter=7,textColor=HexColor("#172536"),alignment=TA_LEFT,splitLongWords=1))
    styles.add(ParagraphStyle(name="PaperHead",fontName="Helvetica-Bold",fontSize=16,leading=21,textColor=HexColor("#152d3e"),spaceBefore=14,spaceAfter=9,keepWithNext=True))
    styles.add(ParagraphStyle(name="PaperTitle",fontName="Helvetica-Bold",fontSize=27,leading=33,textColor=HexColor("#102434"),spaceAfter=18,keepWithNext=True))
    lines=content.splitlines();doc=[Paragraph("PHANTOM &nbsp; / &nbsp; PERSONAL WORKSPACE",styles["Deck"])]
    if not lines or not lines[0].startswith("# "):doc.append(Paragraph(html.escape(name.replace(".md","").replace("-"," ").title()),styles["PaperTitle"]))
    for line in lines:
        if not line.strip():doc.append(Spacer(1,5));continue
        m=re.match(r"^(#{1,5})\s+(.*)$",line)
        if m:doc.append(Paragraph(html.escape(m[2]),styles["PaperTitle" if len(m[1])==1 else "PaperHead"]));continue
        v=html.escape(line)
        if line.startswith(("- ","* ")):v="&#8226; "+html.escape(line[2:])
        doc.append(Paragraph(v,styles["PaperBody"]))
    out=io.BytesIO()
    def footer(c,d):
        c.setStrokeColor(HexColor("#b7c6c9"));c.line(48,43,564,43)
        c.setFont("Helvetica",9);c.setFillColor(HexColor("#56707b"));c.drawString(48,29,"Phantom · Private working document")
        c.drawRightString(564,29,str(d.page))
    SimpleDocTemplate(out,pagesize=letter,leftMargin=48,rightMargin=48,topMargin=48,bottomMargin=61,title=name,author="Phantom workspace").build(doc,onFirstPage=footer,onLaterPages=footer)
    return out.getvalue()
