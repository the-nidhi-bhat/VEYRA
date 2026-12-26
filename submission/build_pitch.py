"""Build a three-slide editable VEYRA pitch as a standard OOXML presentation."""

from __future__ import annotations

import argparse
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET


P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
DC = "http://purl.org/dc/elements/1.1/"
DCTERMS = "http://purl.org/dc/terms/"
CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
APP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
VT = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
XML = "http://www.w3.org/XML/1998/namespace"
EMU = 12700  # 1 point in DrawingML's 72-point-per-inch slide coordinate space.
WIDTH = 12_192_000
HEIGHT = 6_858_000

ET.register_namespace("p", P)
ET.register_namespace("a", A)
ET.register_namespace("r", R)
ET.register_namespace("cp", CP)
ET.register_namespace("dc", DC)
ET.register_namespace("dcterms", DCTERMS)
ET.register_namespace("vt", VT)
ET.register_namespace("", CT)

NAVY = "0C1420"
PANEL = "1A2738"
PANEL2 = "26354A"
INK = "EAF0F7"
MUTED = "B5C1D0"
CYAN = "5FD6C8"
GOLD = "FFC570"
RED = "8587F2"


def q(ns, tag):
    return f"{{{ns}}}{tag}"


def node(parent, ns, tag, attrs=None):
    element = ET.SubElement(parent, q(ns, tag))
    if attrs:
        element.attrib.update({key: str(value) for key, value in attrs.items()})
    return element


def serialize(root):
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def shape_tree(parent):
    tree = node(parent, P, "spTree")
    nv = node(tree, P, "nvGrpSpPr")
    node(nv, P, "cNvPr", {"id": "1", "name": ""})
    node(nv, P, "cNvGrpSpPr")
    node(nv, P, "nvPr")
    props = node(tree, P, "grpSpPr")
    xfrm = node(props, A, "xfrm")
    node(xfrm, A, "off", {"x": 0, "y": 0})
    node(xfrm, A, "ext", {"cx": 0, "cy": 0})
    node(xfrm, A, "chOff", {"x": 0, "y": 0})
    node(xfrm, A, "chExt", {"cx": 0, "cy": 0})
    return tree


def add_shape(tree, shape_id, name, x, y, width, height, *, fill=None, rounded=False,
              text=None, size=12, color=INK, bold=False, align="l"):
    shape = node(tree, P, "sp")
    nv = node(shape, P, "nvSpPr")
    node(nv, P, "cNvPr", {"id": shape_id, "name": name})
    node(nv, P, "cNvSpPr", {"txBox": "1" if text is not None else "0"})
    node(nv, P, "nvPr")
    sppr = node(shape, P, "spPr")
    xfrm = node(sppr, A, "xfrm")
    node(xfrm, A, "off", {"x": round(x * EMU), "y": round(y * EMU)})
    node(xfrm, A, "ext", {"cx": round(width * EMU), "cy": round(height * EMU)})
    geometry = node(sppr, A, "prstGeom", {"prst": "roundRect" if rounded else "rect"})
    node(geometry, A, "avLst")
    if fill:
        solid = node(sppr, A, "solidFill")
        node(solid, A, "srgbClr", {"val": fill})
    else:
        node(sppr, A, "noFill")
    line = node(sppr, A, "ln")
    node(line, A, "noFill")
    if text is None:
        return shape
    body = node(shape, P, "txBody")
    node(body, A, "bodyPr", {"wrap": "square", "lIns": "0", "rIns": "0", "tIns": "0", "bIns": "0", "anchor": "t"})
    node(body, A, "lstStyle")
    for line_text in str(text).split("\n"):
        paragraph = node(body, A, "p")
        node(paragraph, A, "pPr", {"algn": align})
        run = node(paragraph, A, "r")
        rpr = node(run, A, "rPr", {"lang": "en-US", "sz": round(size * 100), "b": "1" if bold else "0"})
        color_node = node(rpr, A, "solidFill")
        node(color_node, A, "srgbClr", {"val": color})
        node(rpr, A, "latin", {"typeface": "Segoe UI"})
        value = node(run, A, "t")
        value.text = line_text
        value.set(q(XML, "space"), "preserve")
        end = node(paragraph, A, "endParaRPr", {"lang": "en-US", "sz": round(size * 100)})
        endfill = node(end, A, "solidFill")
        node(endfill, A, "srgbClr", {"val": color})
    return shape


def add_text(tree, shape_id, name, x, y, w, h, text, size, color=INK, bold=False, align="l"):
    return add_shape(tree, shape_id, name, x, y, w, h, text=text, size=size, color=color, bold=bold, align=align)


def slide_xml(title, build_shapes):
    slide = ET.Element(q(P, "sld"), {"showMasterSp": "0"})
    cSld = node(slide, P, "cSld", {"name": title})
    background = node(cSld, P, "bg")
    bgpr = node(background, P, "bgPr")
    fill = node(bgpr, A, "solidFill")
    node(fill, A, "srgbClr", {"val": NAVY})
    node(bgpr, A, "effectLst")
    tree = shape_tree(cSld)
    build_shapes(tree)
    node(slide, P, "clrMapOvr").append(ET.Element(q(A, "masterClrMapping")))
    return serialize(slide)


def slide_one():
    def build(tree):
        add_shape(tree, 2, "Cyan accent", 0, 0, 9, 540, fill=CYAN)
        add_text(tree, 3, "Team and round", 42, 34, 530, 20, "TEAM INFINITY ∞   /   IDEA ROUND", 11, CYAN, True)
        add_text(tree, 4, "Title", 42, 92, 560, 142, "AI inference buyers need a way to verify service changes", 34, INK, True)
        add_text(tree, 5, "Problem alignment", 42, 258, 520, 28, "PS7 · Verify What You Pay For", 17, GOLD, True)
        add_text(tree, 6, "Problem statement", 42, 304, 500, 78,
                 "A model update, service throttle or quality drop can change the value of an inference service while buyers see only partial telemetry.", 17, MUTED)
        add_shape(tree, 7, "Customer problem panel", 620, 74, 294, 336, fill=PANEL, rounded=True)
        add_text(tree, 8, "Customer question label", 646, 100, 240, 22, "THE CUSTOMER QUESTION", 11, CYAN, True)
        add_text(tree, 9, "Customer question", 646, 138, 238, 78,
                 "What did the service return, and can I verify the report later?", 21, INK, True)
        add_text(tree, 10, "Observable signals heading", 646, 236, 230, 24, "Signals a buyer can observe", 13, GOLD, True)
        add_text(tree, 11, "Observable signals", 646, 270, 230, 110,
                 "Reported model/version\nLatency and token throughput\nKnown-answer quality probes\nRate limits and timeouts", 15, INK)
        add_text(tree, 12, "Source", 38, 512, 884, 16,
                 "Problem statement: India AI Fest 2027 · Verify What You Pay For | indiaaifest.com/ai-hackathon", 8.5, MUTED)
    return slide_xml("PS7 problem", build)


def slide_two():
    def build(tree):
        add_text(tree, 2, "Title", 40, 28, 880, 42, "VEYRA turns client-visible signals into reviewable evidence", 28, INK, True)
        add_text(tree, 3, "Subtitle", 40, 76, 880, 24,
                 "Local monitoring with explicit uncertainty and a portable verification trail", 14, MUTED)
        stages = [
            ("01", "Provider request", "Adapter response"),
            ("02", "Observe", "Metadata · TTFB · tokens"),
            ("03", "Analyze", "Matched checks · probes"),
            ("04", "Record", "Authenticated local ledger"),
            ("05", "Sign", "Sanitized Ed25519 bundle"),
            ("06", "Verify", "Standalone offline CLI"),
        ]
        x = 40
        shape_id = 4
        for number, heading, caption in stages:
            add_shape(tree, shape_id, f"Architecture stage {number}", x, 122, 135, 94, fill=PANEL, rounded=True)
            add_text(tree, shape_id + 1, f"Stage {number} number", x + 12, 132, 30, 18, number, 10, CYAN, True)
            add_text(tree, shape_id + 2, f"Stage {number} title", x + 12, 154, 115, 22, heading, 13, INK, True)
            add_text(tree, shape_id + 3, f"Stage {number} description", x + 12, 181, 115, 26, caption, 9.5, MUTED)
            x += 147
            shape_id += 4
        add_shape(tree, 28, "Signals panel", 40, 238, 424, 172, fill=PANEL, rounded=True)
        add_text(tree, 29, "Signals heading", 58, 254, 380, 20, "WHAT IT CHECKS", 11, CYAN, True)
        add_text(tree, 30, "Signals", 58, 285, 390, 102,
                 "Reported identity mismatch\nLatency and token-normalized throughput\nLocal known-answer probe outcomes\nExplicit rate limits and timeouts", 14, INK)
        add_shape(tree, 31, "Evidence panel", 484, 238, 430, 172, fill=PANEL, rounded=True)
        add_text(tree, 32, "Evidence heading", 502, 254, 380, 20, "WHAT IT ADDS", 11, CYAN, True)
        add_text(tree, 33, "Evidence", 502, 285, 390, 102,
                 "Signals stay separate and explainable\nMissing telemetry can be inconclusive\nSanitized records form a hash chain\nA trusted key and checkpoint verify exports", 14, INK)
        add_shape(tree, 34, "Synthetic results band", 40, 428, 874, 60, fill=PANEL2, rounded=True)
        add_text(tree, 35, "Synthetic label", 56, 440, 122, 18, "SYNTHETIC TEST ONLY", 10, GOLD, True)
        add_text(tree, 36, "Current validation", 190, 438, 700, 34,
                 "Matched latency: 240/240 detected, 22/1,080 cross-signal false positives. Intermittent slowdown: 67/89 detected, 0/1,231 false positives.", 11.5, INK, True)
        add_text(tree, 37, "Source", 38, 512, 884, 16,
                 "Experiment 013 local simulator · No external provider validation · Wilson intervals: experiment_013/statistical_review.md", 8.5, MUTED)
    return slide_xml("VEYRA solution", build)


def slide_three():
    def build(tree):
        add_text(tree, 2, "Title", 40, 28, 880, 42, "Feasible to pilot locally; validate before production claims", 28, INK, True)
        add_text(tree, 3, "Subtitle", 40, 76, 880, 24,
                 "A practical evaluation path for PS7, with clear limits on what the evidence can prove", 14, MUTED)
        cols = [
            (40, "FEASIBILITY", CYAN,
             "Python monitor and local judge demo\nNo paid API or new model required\nWorks from client-visible adapter data\nCurrent evaluation is synthetic only"),
            (340, "EXPECTED IMPACT", GOLD,
             "Give operators a clearer change signal\nKeep latency, quality and failures distinct\nCreate evidence for service review\nNo savings or fraud claim is assumed"),
            (640, "NEXT VALIDATION", RED,
             "Authorized staging provider\nIndependent prompt and time clusters\nAt least 300 negative sessions\nMeasure FPR, sensitivity and delay"),
        ]
        for index, (x, title, accent, body) in enumerate(cols):
            add_shape(tree, 4 + index * 3, f"{title} panel", x, 128, 280, 230, fill=PANEL, rounded=True)
            add_shape(tree, 5 + index * 3, f"{title} accent", x + 18, 148, 5, 28, fill=accent)
            add_text(tree, 6 + index * 3, f"{title} heading", x + 35, 150, 220, 22, title, 11, accent, True)
            add_text(tree, 7 + index * 3, f"{title} content", x + 20, 194, 240, 130, body, 15, INK)
        add_text(tree, 14, "Limits heading", 42, 388, 100, 18, "LIMITS", 10, MUTED, True)
        add_text(tree, 15, "Limits", 42, 412, 870, 38,
                 "Behavioral differences do not prove exact model identity. A signed bundle proves integrity under its trusted key, not provider misconduct.", 13, INK)
        add_shape(tree, 16, "Team footer band", 40, 466, 874, 34, fill=PANEL2, rounded=True)
        add_text(tree, 17, "Team details placeholders", 54, 475, 845, 18,
                 "TEAM INFINITY ∞     [Verified team member names]     [Institution]     [Contact]", 11, INK, True)
        add_text(tree, 18, "Source", 38, 512, 884, 16,
                 "Challenge description: indiaaifest.com/ai-hackathon · Confirm submission details in the official portal", 8.5, MUTED)
    return slide_xml("Feasibility and impact", build)


def rels(items):
    root = ET.Element(q(REL, "Relationships"))
    for rel_id, rel_type, target in items:
        node(root, REL, "Relationship", {"Id": rel_id, "Type": rel_type, "Target": target})
    return serialize(root)


def make_package(path):
    content_types = ET.Element(q(CT, "Types"))
    node(content_types, CT, "Default", {"Extension": "rels", "ContentType": "application/vnd.openxmlformats-package.relationships+xml"})
    node(content_types, CT, "Default", {"Extension": "xml", "ContentType": "application/xml"})
    overrides = [
        ("/ppt/presentation.xml", "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"),
        ("/ppt/slideMasters/slideMaster1.xml", "application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"),
        ("/ppt/slideLayouts/slideLayout1.xml", "application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"),
        ("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
        ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml"),
        ("/docProps/app.xml", "application/vnd.openxmlformats-officedocument.extended-properties+xml"),
    ] + [(f"/ppt/slides/slide{i}.xml", "application/vnd.openxmlformats-officedocument.presentationml.slide+xml") for i in range(1, 4)]
    for part, kind in overrides:
        node(content_types, CT, "Override", {"PartName": part, "ContentType": kind})

    root_rels = rels([("rId1", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument", "ppt/presentation.xml"),
                      ("rId2", "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties", "docProps/core.xml"),
                      ("rId3", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties", "docProps/app.xml")])
    presentation = ET.Element(q(P, "presentation"), {"saveSubsetFonts": "1"})
    node(presentation, P, "sldMasterIdLst").append(ET.Element(q(P, "sldMasterId"), {"id": "2147483648", q(R, "id"): "rId4"}))
    slide_ids = node(presentation, P, "sldIdLst")
    for i in range(1, 4):
        node(slide_ids, P, "sldId", {"id": 255 + i, q(R, "id"): f"rId{i}"})
    node(presentation, P, "sldSz", {"cx": WIDTH, "cy": HEIGHT, "type": "screen16x9"})
    node(presentation, P, "notesSz", {"cx": 6_858_000, "cy": 9_144_000})
    node(presentation, P, "defaultTextStyle")
    pres_rels = rels([
        *((f"rId{i}", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide", f"slides/slide{i}.xml") for i in range(1, 4)),
        ("rId4", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster", "slideMasters/slideMaster1.xml"),
    ])

    master = ET.Element(q(P, "sldMaster"))
    master_c = node(master, P, "cSld")
    master_tree = shape_tree(master_c)
    node(master, P, "clrMap", {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2", "accent1": "accent1", "accent2": "accent2", "accent3": "accent3", "accent4": "accent4", "accent5": "accent5", "accent6": "accent6", "hlink": "hlink", "folHlink": "folHlink"})
    txstyles = node(master, P, "txStyles")
    for role in ("titleStyle", "bodyStyle", "otherStyle"):
        node(txstyles, P, role)
    master_rels = rels([
        ("rId1", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout", "../slideLayouts/slideLayout1.xml"),
        ("rId2", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme", "../theme/theme1.xml"),
    ])
    layout = ET.Element(q(P, "sldLayout"), {"type": "blank", "preserve": "1"})
    shape_tree(node(layout, P, "cSld"))
    node(layout, P, "clrMapOvr").append(ET.Element(q(A, "masterClrMapping")))
    layout_rels = rels([("rId1", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster", "../slideMasters/slideMaster1.xml")])

    theme = ET.Element(q(A, "theme"), {"name": "VEYRA Research"})
    elements = node(theme, A, "themeElements")
    colors = node(elements, A, "clrScheme", {"name": "VEYRA"})
    for name, value in (("dk1", NAVY), ("lt1", INK), ("dk2", PANEL), ("lt2", "FFFFFF"),
                        ("accent1", CYAN), ("accent2", GOLD), ("accent3", RED), ("accent4", "9AB0C7"),
                        ("accent5", "A4B4C6"), ("accent6", "E08080"), ("hlink", CYAN), ("folHlink", RED)):
        entry = node(colors, A, name)
        node(entry, A, "srgbClr", {"val": value})
    fonts = node(elements, A, "fontScheme", {"name": "VEYRA"})
    for role in ("majorFont", "minorFont"):
        family = node(fonts, A, role)
        node(family, A, "latin", {"typeface": "Aptos"})
        node(family, A, "ea", {"typeface": ""})
        node(family, A, "cs", {"typeface": ""})
    fmt = node(elements, A, "fmtScheme", {"name": "VEYRA"})
    fillstyles = node(fmt, A, "fillStyleLst")
    node(fillstyles, A, "solidFill").append(ET.Element(q(A, "schemeClr"), {"val": "phClr"}))
    node(fillstyles, A, "solidFill").append(ET.Element(q(A, "schemeClr"), {"val": "phClr"}))
    node(fillstyles, A, "solidFill").append(ET.Element(q(A, "schemeClr"), {"val": "phClr"}))
    linestyles = node(fmt, A, "lnStyleLst")
    for width in (6350, 12700, 19050):
        line = node(linestyles, A, "ln", {"w": width})
        node(line, A, "solidFill").append(ET.Element(q(A, "schemeClr"), {"val": "phClr"}))
        node(line, A, "prstDash", {"val": "solid"})
    effectstyles = node(fmt, A, "effectStyleLst")
    for _ in range(3):
        node(effectstyles, A, "effectStyle").append(ET.Element(q(A, "effectLst")))
    bgfills = node(fmt, A, "bgFillStyleLst")
    node(bgfills, A, "solidFill").append(ET.Element(q(A, "schemeClr"), {"val": "phClr"}))
    node(bgfills, A, "solidFill").append(ET.Element(q(A, "schemeClr"), {"val": "phClr"}))
    node(bgfills, A, "solidFill").append(ET.Element(q(A, "schemeClr"), {"val": "phClr"}))

    core = ET.Element(q(CP, "coreProperties"))
    node(core, DC, "title").text = "VEYRA · Verify What You Pay For"
    node(core, DC, "subject").text = "India AI Fest 2027 idea round · three-slide pitch"
    node(core, DC, "creator").text = "Team Infinity ∞"
    node(core, DC, "description").text = "Experimental inference integrity monitor. Current results are synthetic and do not prove exact model identity or provider misconduct."
    stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    node(core, DCTERMS, "created", {"type": "dcterms:W3CDTF"}).text = stamp
    node(core, DCTERMS, "modified", {"type": "dcterms:W3CDTF"}).text = stamp
    app = ET.Element(q(APP, "Properties"))
    node(app, APP, "Application").text = "VEYRA pitch builder"
    node(app, APP, "PresentationFormat").text = "On-screen Show (16:9)"
    node(app, APP, "Slides").text = "3"
    node(app, APP, "Company").text = "Team Infinity ∞"
    node(app, APP, "AppVersion").text = "1.0"

    slides = [slide_one(), slide_two(), slide_three()]
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", serialize(content_types))
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("ppt/presentation.xml", serialize(presentation))
        archive.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        archive.writestr("ppt/slideMasters/slideMaster1.xml", serialize(master))
        archive.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        archive.writestr("ppt/slideLayouts/slideLayout1.xml", serialize(layout))
        archive.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
        archive.writestr("ppt/theme/theme1.xml", serialize(theme))
        archive.writestr("docProps/core.xml", serialize(core))
        archive.writestr("docProps/app.xml", serialize(app))
        for index, content in enumerate(slides, 1):
            archive.writestr(f"ppt/slides/slide{index}.xml", content)
            archive.writestr(f"ppt/slides/_rels/slide{index}.xml.rels", rels([
                ("rId1", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout", "../slideLayouts/slideLayout1.xml")
            ]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("veyra_idea_pitch.pptx"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    make_package(args.output)
    print(f"Created editable 3-slide 16:9 pitch: {args.output}")


if __name__ == "__main__":
    main()
