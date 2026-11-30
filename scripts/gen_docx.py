"""Write abstract.json into the official INMU50 templates (keeps page setup + styles, replaces body)."""
import json
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, Cm

ROOT = Path(__file__).resolve().parent.parent
A = json.loads((ROOT / "abstract.json").read_text())
OUT = ROOT / "submission"; OUT.mkdir(exist_ok=True)


def blank(path):
    d = Document(path)
    body = d.element.body
    for el in list(body):
        if el.tag != qn("w:sectPr"):
            body.remove(el)
    return d


def run(p, text, font, size, bold=False, italic=False, underline=False, sup=False):
    r = p.add_run(text)
    r.font.name = font; r.font.size = Pt(size); r.bold = bold; r.italic = italic; r.underline = underline
    r.font.superscript = sup
    rpr = r._element.get_or_add_rPr(); fonts = rpr.find(qn("w:rFonts"))
    for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(k), font)
    if size:
        szcs = rpr.makeelement(qn("w:szCs"), {qn("w:val"): str(int(size * 2))}); rpr.append(szcs)
    return r


def para(d, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=6):
    p = d.add_paragraph(); p.alignment = align
    p.paragraph_format.space_after = Pt(after); p.paragraph_format.space_before = Pt(0)
    return p



def box_table(d, width_cm=16.87):
    """A one-cell table with single borders, exactly as the official template draws the box."""
    t = d.add_table(rows=1, cols=1)
    t.autofit = False
    tblPr = t._tbl.tblPr
    w = tblPr.makeelement(qn("w:tblW"), {qn("w:w"): str(int(width_cm * 567)), qn("w:type"): "dxa"})
    tblPr.append(w)
    cell = t.rows[0].cells[0]
    cell.width = Cm(width_cm)
    tcPr = cell._tc.get_or_add_tcPr()
    bd = tcPr.makeelement(qn("w:tcBorders"), {})
    for side in ("top", "left", "bottom", "right"):
        bd.append(bd.makeelement(qn(f"w:{side}"), {
            qn("w:val"): "single", qn("w:sz"): "4", qn("w:color"): "000000"}))
    tcPr.append(bd)
    return cell.paragraphs[0]


def rule_above(p):
    """Single line above the corresponding-author line, as in the official example."""
    pPr = p._p.get_or_add_pPr()
    bdr = pPr.makeelement(qn("w:pBdr"), {})
    bdr.append(bdr.makeelement(qn("w:top"), {
        qn("w:val"): "single", qn("w:sz"): "6", qn("w:space"): "4", qn("w:color"): "000000"}))
    pPr.append(bdr)


def block(d, L, font, title_size, body_size, small_size, upper, second_title=None):
    for _ in range(2):                          # spacers: space-before is ignored at the top of a page,
        sp = para(d, WD_ALIGN_PARAGRAPH.CENTER, 0)  # and the template's banner reaches 2.56 cm down the page
        run(sp, "", font, 16)
    p = para(d, WD_ALIGN_PARAGRAPH.CENTER, 8)
    run(p, L["title"].upper().replace("Α", "α") if upper else L["title"], font, title_size, bold=True)
    if second_title:                       # the official example carries the English title on the Thai page too
        p = para(d, WD_ALIGN_PARAGRAPH.CENTER, 8)
        run(p, second_title.upper().replace("Α", "α"), "Arial", 11, bold=True)
    p = para(d, WD_ALIGN_PARAGRAPH.CENTER, 0)
    for i, au in enumerate(L["authors"]):
        if i: run(p, ", ", font, body_size)
        run(p, au["name"], font, body_size, underline=au.get("presenter", False))
        run(p, str(au["aff"]) + ("*" if au.get("corresponding") else ""), font, body_size, sup=True)
    for i, af in enumerate(L["affiliations"], 1):
        p = para(d, WD_ALIGN_PARAGRAPH.CENTER, 0)
        run(p, str(i), font, body_size, italic=True, sup=True); run(p, " " + af, font, body_size, italic=True)
    para(d, after=0)
    p = box_table(d)                                   # the abstract body sits in the template's box
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(0)
    for i, (head, text) in enumerate(L["sections"]):
        run(p, ("" if i == 0 else " ") + head + ": ", font, body_size, bold=True); run(p, text, font, body_size)
    para(d, after=0)
    p = para(d, WD_ALIGN_PARAGRAPH.LEFT, 2)
    run(p, L["kw_label"] + ": ", font, small_size, bold=True); run(p, ", ".join(L["keywords"]), font, small_size)
    p = para(d, WD_ALIGN_PARAGRAPH.LEFT, 2)
    rule_above(p)                                           # rule above the corresponding-author line
    if upper:                              # English page: "*Corresponding email: ..." as in the example
        run(p, "*Corresponding email: ", font, small_size, bold=True)
        run(p, A["email"], font, small_size)
    else:                                  # Thai page: name, then the e-mail
        run(p, "*Corresponding author: ", font, small_size, bold=True)
        run(p, f"{L['authors'][0]['name']}/ E-mail: {A['email']}", font, small_size)


def words(L):
    return sum(len(t.split()) for _, t in L["sections"])


if __name__ == "__main__":
    en, th = A["en"], A["th"]
    d = blank(ROOT / "templates" / "en.docx")
    block(d, en, "Arial", 11, 11, 11, True)
    d.save(OUT / f"Abstract_{A['file_name']}_EN.docx")
    d = blank(ROOT / "templates" / "th.docx")
    block(d, th, "TH Sarabun New", 18, 16, 14, False, second_title=en["title"])
    d.add_page_break()
    block(d, en, "Arial", 11, 11, 11, True)
    d.save(OUT / f"Abstract_{A['file_name']}.docx")
    print("EN body words:", words(en))
