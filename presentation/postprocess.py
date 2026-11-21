"""Post-process the deck written by build_deck.js (pptxgenjs cannot do these things).

1. Write the BankCascade theme (colours from design/tokens.json, Inter fonts) into theme1.xml.
2. Give every slide after the first a Morph transition (DESIGN_BOOK §6.1: 0.7 s, by object).
3. Mend <c:crossesAt val="autoZero"/>, a pptxgenjs chart fault PowerPoint offers to repair.
4. Drop chart <c:axId> references to undeclared axes (made PowerPoint repair the deck lazily,
   when slide 10's chart was first rendered).
5. Drop [Content_Types].xml overrides that point at parts the package does not contain.

Usage: python postprocess.py BankCascade.pptx
String edits only (no XML re-serialisation), so namespaces are left exactly as written.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MORPH_MS = 700

NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
NS_P159 = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"
NS_P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
MORPH = (
    f'<mc:AlternateContent xmlns:mc="{NS_MC}">'
    f'<mc:Choice xmlns:p159="{NS_P159}" Requires="p159">'
    f'<p:transition xmlns:p14="{NS_P14}" spd="slow" p14:dur="{MORPH_MS}">'
    '<p159:morph option="byObject"/></p:transition></mc:Choice>'
    '<mc:Fallback><p:transition spd="slow"><p:fade/></p:transition></mc:Fallback>'
    "</mc:AlternateContent>"
)


def theme_xml(xml: str) -> str:
    """Replace colour scheme and major/minor Latin fonts."""
    t = json.loads((ROOT / "design" / "tokens.json").read_text(encoding="utf-8"))["pptx-theme"]
    for slot in (
        "dk1",
        "lt1",
        "dk2",
        "lt2",
        "accent1",
        "accent2",
        "accent3",
        "accent4",
        "accent5",
        "accent6",
        "hlink",
        "folHlink",
    ):
        val = t[slot]
        xml, n = re.subn(
            rf"(<a:{slot}>)(.*?)(</a:{slot}>)",
            rf'\g<1><a:srgbClr val="{val}"/>\g<3>',
            xml,
            count=1,
            flags=re.S,
        )
        assert n == 1, f"theme slot {slot} not found"
    xml = re.sub(r'(<a:clrScheme name=")[^"]*(")', r"\1BankCascade\2", xml, count=1)
    for kind, font in (("majorFont", t["major-font"]), ("minorFont", t["minor-font"])):
        xml = re.sub(
            rf'(<a:{kind}>\s*<a:latin typeface=")[^"]*(")', rf"\g<1>{font}\g<2>", xml, count=1
        )
    return xml


def add_morph(xml: str) -> str:
    """Insert the Morph transition right after </p:clrMapOvr> (before any <p:timing>)."""
    if "p159:morph" in xml:
        return xml
    xml = re.sub(r"<p:transition\b.*?</p:transition>|<p:transition\b[^>]*/>", "", xml, flags=re.S)
    if "</p:clrMapOvr>" in xml:
        return xml.replace("</p:clrMapOvr>", "</p:clrMapOvr>" + MORPH, 1)
    return xml.replace("</p:cSld>", "</p:cSld>" + MORPH, 1)


def drop_undeclared_axis_ids(xml: str) -> str:
    """Remove <c:axId> references to axes the chart never declares.

    pptxgenjs writes a third axId (a 3-D series axis) into 2-D bar charts without declaring
    that axis. The validator passes it, but PowerPoint repairs the deck the first time it
    renders the chart's slide.
    """
    declared = set(re.findall(r'<c:(?:cat|val|date|ser)Ax>\s*<c:axId val="(\d+)"/>', xml))

    def keep(m: re.Match[str]) -> str:
        return m.group(0) if m.group(1) in declared else ""

    return re.sub(r'<c:axId val="(\d+)"/>', keep, xml)


def drop_dangling_overrides(xml: str, parts: set[str]) -> str:
    """Remove <Override> entries for parts that are not in the package.

    pptxgenjs declares one slideMaster override per slide (slideMaster2..N) although it writes
    a single master; PowerPoint tolerates it, but a package should not declare absent parts.
    """

    def keep(m: re.Match[str]) -> str:
        return m.group(0) if m.group(1).lstrip("/") in parts else ""

    return re.sub(r'<Override PartName="([^"]+)"[^>]*/>', keep, xml)


def main(path: str) -> None:
    src = Path(path)
    fd, tmp_name = tempfile.mkstemp(suffix=".pptx")
    os.close(fd)  # Windows: an open descriptor blocks the final move
    tmp = Path(tmp_name)
    slides = 0
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            name = item.filename
            if name.endswith("/"):  # folder entries break cloud co-editing
                continue
            data = zin.read(name)
            if name.startswith("ppt/theme/theme") and name.endswith(".xml"):
                data = theme_xml(data.decode("utf-8")).encode("utf-8")
            m = re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name)
            if m and int(m.group(1)) > 1 and not os.environ.get("NOMORPH"):
                data = add_morph(data.decode("utf-8")).encode("utf-8")
                slides += 1
            if name == "[Content_Types].xml":
                data = drop_dangling_overrides(data.decode("utf-8"), set(zin.namelist())).encode(
                    "utf-8"
                )
            if name.startswith("ppt/charts/") and name.endswith(".xml"):
                bad, good = b'<c:crossesAt val="autoZero"/>', b'<c:crosses val="autoZero"/>'
                data = data.replace(bad, good)
                if re.fullmatch(r"ppt/charts/chart\d+\.xml", name):
                    data = drop_undeclared_axis_ids(data.decode("utf-8")).encode("utf-8")
            zout.writestr(item, data)
    shutil.move(tmp, src)
    print(f"postprocessed {src}: theme + Morph on {slides} slides")


if __name__ == "__main__":
    main(sys.argv[1])
