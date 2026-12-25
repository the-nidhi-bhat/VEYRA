from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
PITCH = ROOT / "submission" / "veyra_idea_pitch.pptx"
NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}


def slide_text(package: zipfile.ZipFile, name: str) -> str:
    root = ET.fromstring(package.read(name))
    return "\n".join(node.text or "" for node in root.findall(".//a:t", NS))


class Experiment013PitchTests(unittest.TestCase):
    def test_pitch_is_three_slide_editable_package_with_honest_claims(self):
        with zipfile.ZipFile(PITCH) as package:
            self.assertIsNone(package.testzip())
            presentation = ET.fromstring(package.read("ppt/presentation.xml"))
            slide_ids = presentation.findall("p:sldIdLst/p:sldId", NS)
            self.assertEqual(len(slide_ids), 3)
            size = presentation.find("p:sldSz", NS)
            slide_width, slide_height = int(size.attrib["cx"]), int(size.attrib["cy"])
            texts = [slide_text(package, f"ppt/slides/slide{i}.xml") for i in range(1, 4)]
            self.assertIn("Verify What You Pay For", texts[0])
            self.assertIn("SYNTHETIC TEST ONLY", texts[1])
            self.assertIn("240/240", texts[1])
            self.assertIn("67/89", texts[1])
            self.assertIn("do not prove exact model identity", texts[2])
            self.assertIn("[Verified team member names]", texts[2])
            self.assertFalse(any(name.startswith("ppt/notesSlides/") for name in package.namelist()))
            for index in range(1, 4):
                root = ET.fromstring(package.read(f"ppt/slides/slide{index}.xml"))
                for transform in root.findall(".//a:xfrm", NS):
                    offset = transform.find("a:off", NS)
                    extent = transform.find("a:ext", NS)
                    if offset is None or extent is None:
                        continue
                    self.assertLessEqual(int(offset.attrib["x"]) + int(extent.attrib["cx"]), slide_width)
                    self.assertLessEqual(int(offset.attrib["y"]) + int(extent.attrib["cy"]), slide_height)

    def test_pitch_generator_reproduces_a_valid_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "reproduced.pptx"
            result = subprocess.run(
                [sys.executable, str(ROOT / "submission" / "build_pitch.py"), "--output", str(output)],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("3-slide", result.stdout)
            with zipfile.ZipFile(output) as package:
                self.assertIsNone(package.testzip())
                self.assertEqual(
                    len([n for n in package.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")]),
                    3,
                )
