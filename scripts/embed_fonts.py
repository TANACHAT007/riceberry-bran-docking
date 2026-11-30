"""Embed TH Sarabun New into the abstract .docx so it renders on a machine without the font.

Word stores embedded fonts as obfuscated TrueType (.odttf): the first 32 bytes are XORed
with a key derived from the GUID in w:fontKey. The official template embeds several fonts
but not TH Sarabun New, which is the one the abstract actually uses.
"""
import re
import shutil
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = Path.home() / "Library/Fonts"
FAMILY = "TH Sarabun New"
STYLES = {                                   # w:embed<Style>  ->  file on disk
    "Regular": "THSarabunNew-Regular.ttf",
    "Bold": "THSarabunNew-Bold.ttf",
    "Italic": "THSarabunNew-Italic.ttf",
    "BoldItalic": "THSarabunNew-BoldItalic.ttf",
}
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
FONT_REL = R_NS + "/font"


def obfuscate(data: bytes, guid: str) -> bytes:
    """XOR the first 32 bytes with the 16-byte key taken from the GUID, as Word does."""
    h = guid.strip("{}").replace("-", "")
    key = bytes(int(h[i:i + 2], 16) for i in range(0, 32, 2))[::-1]
    head = bytes(b ^ key[i % 16] for i, b in enumerate(data[:32]))
    return head + data[32:]


def embed(docx: Path) -> None:
    src = zipfile.ZipFile(docx)
    parts = {n: src.read(n) for n in src.namelist()}
    src.close()

    font_table = parts["word/fontTable.xml"].decode("utf-8")
    rels_name = "word/_rels/fontTable.xml.rels"
    rels = parts[rels_name].decode("utf-8")
    ctypes = parts["[Content_Types].xml"].decode("utf-8")

    if f'<w:font w:name="{FAMILY}">' in font_table and "w:embedRegular" in \
            font_table.split(f'<w:font w:name="{FAMILY}">')[1].split("</w:font>")[0]:
        print("already embedded"); return

    used = [int(m) for m in re.findall(r'word/fonts/font(\d+)\.odttf', " ".join(parts))]
    next_font = max(used, default=0) + 1
    next_rel = max(int(m) for m in re.findall(r'Id="rId(\d+)"', rels)) + 1

    embeds = []
    for style, filename in STYLES.items():
        path = FONT_DIR / filename
        if not path.exists():
            print("missing", path); continue
        guid = "{" + str(uuid.uuid4()).upper() + "}"
        part = f"word/fonts/font{next_font}.odttf"
        parts[part] = obfuscate(path.read_bytes(), guid)
        rid = f"rId{next_rel}"
        rels = rels.replace("</Relationships>",
                            f'<Relationship Id="{rid}" Type="{FONT_REL}" '
                            f'Target="fonts/font{next_font}.odttf"/></Relationships>')
        embeds.append(f'<w:embed{style} r:id="{rid}" w:fontKey="{guid}" w:subsetted="0"/>')
        next_font += 1
        next_rel += 1

    entry = (f'<w:font w:name="{FAMILY}"><w:charset w:val="00"/><w:family w:val="swiss"/>'
             f'<w:pitch w:val="variable"/>' + "".join(embeds) + "</w:font>")
    if f'<w:font w:name="{FAMILY}">' in font_table:                 # entry exists, add embeds
        font_table = re.sub(rf'(<w:font w:name="{re.escape(FAMILY)}">)(.*?)(</w:font>)',
                            lambda m: m.group(1) + m.group(2) + "".join(embeds) + m.group(3),
                            font_table, count=1, flags=re.S)
    else:
        font_table = font_table.replace("</w:fonts>", entry + "</w:fonts>")

    if 'Extension="odttf"' not in ctypes:
        ctypes = ctypes.replace("</Types>",
            '<Default Extension="odttf" ContentType="application/vnd.openxmlformats-'
            'officedocument.obfuscatedFont"/></Types>')

    parts["word/fontTable.xml"] = font_table.encode("utf-8")
    parts[rels_name] = rels.encode("utf-8")
    parts["[Content_Types].xml"] = ctypes.encode("utf-8")

    shutil.copy2(docx, docx.with_suffix(".docx.bak"))
    with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as out:
        for name, data in parts.items():
            out.writestr(name, data)
    print(f"embedded {len(embeds)} styles of {FAMILY} into {docx.name}")


if __name__ == "__main__":
    import sys
    targets = sys.argv[1:] or [ROOT / "submission" / "Abstract_Puttitada_Pruetchayakul.docx"]
    for t in targets:
        embed(Path(t))
