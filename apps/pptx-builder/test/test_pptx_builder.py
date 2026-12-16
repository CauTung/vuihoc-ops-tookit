import os
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from html_parser import extract_practice_id, parse_correct_answers, parse_rich_html
from pptx_updater import (
    CHECKMARK_WAITING_POS,
    NS_A,
    NS_P,
    build_presentation,
    get_image_size,
    preview_presentation,
    verify_pptx_integrity,
)


def make_minimal_png(width: int = 200, height: int = 100) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00"


def build_synthetic_template(path: str) -> None:
    png_bytes = make_minimal_png(200, 100)
    ct_xml = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="png" ContentType="image/png"/>
  <Default Extension="mp3" ContentType="audio/mpeg"/>
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
  <Override PartName="/ppt/slides/slide2.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
  <Override PartName="/ppt/slides/slide3.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
</Types>"""

    pres_xml = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
                xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldIdLst>
    <p:sldId id="256" r:id="rId1"/>
    <p:sldId id="257" r:id="rId2"/>
    <p:sldId id="258" r:id="rId3"/>
  </p:sldIdLst>
</p:presentation>"""

    pres_rels = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide3.xml"/>
</Relationships>"""

    def make_slide_xml(title_text: str, with_speaker: bool = False) -> bytes:
        speaker_xml = ""
        timing_audio = ""
        if with_speaker:
            speaker_xml = """
      <p:pic>
        <p:nvPicPr>
          <p:cNvPr id="29" name="Axel-old"/>
          <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
          <p:nvPr>
            <a:audioFile r:link="rId7"/>
            <p:extLst><p:ext uri="{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}"><p14:media xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" r:embed="rId8"/></p:ext></p:extLst>
          </p:nvPr>
        </p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId9"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>
        <p:spPr><a:xfrm><a:off x="7500000" y="1200000"/><a:ext cx="609600" cy="609600"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>
      </p:pic>"""
            timing_audio = """
      <p:par><p:cTn id="11"><p:childTnLst><p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="12" dur="1500" fill="hold"/><p:tgtEl><p:spTgt spid="29"/></p:tgtEl></p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>
      <p:audio><p:cMediaNode vol="80000"><p:cTn id="17" fill="hold"/><p:tgtEl><p:spTgt spid="29"/></p:tgtEl></p:cMediaNode></p:audio>"""

        return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
      <p:pic><p:nvPicPr><p:cNvPr id="5" name="Picture 4"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId11"/></p:blipFill><p:spPr><a:xfrm><a:off x="483231" y="909636"/><a:ext cx="8049229" cy="2179072"/></a:xfrm></p:spPr></p:pic>
      <p:sp>
        <p:nvSpPr><p:cNvPr id="30" name="Rounded Rectangle 33"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
        <p:spPr><a:xfrm><a:off x="3602581" y="621686"/><a:ext cx="1736998" cy="633598"/></a:xfrm></p:spPr>
        <p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>{title_text}</a:t></a:r></a:p></p:txBody>
      </p:sp>
      <p:sp>
        <p:nvSpPr><p:cNvPr id="22" name="Old Q"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>
        <p:spPr><a:xfrm><a:off x="820000" y="1460000"/><a:ext cx="7300000" cy="580000"/></a:xfrm></p:spPr>
        <p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>Old Question Text</a:t></a:r></a:p></p:txBody>
      </p:sp>
      <p:pic><p:nvPicPr><p:cNvPr id="24" name="Old Q Image"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId10"/></p:blipFill><p:spPr><a:xfrm><a:off x="2706958" y="1342062"/><a:ext cx="3096036" cy="2064024"/></a:xfrm></p:spPr></p:pic>
      <p:pic><p:nvPicPr><p:cNvPr id="7" name="Picture 6"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId1"/></p:blipFill><p:spPr><a:xfrm><a:off x="940341" y="3486495"/><a:ext cx="3096036" cy="1080318"/></a:xfrm></p:spPr></p:pic>
      <p:pic><p:nvPicPr><p:cNvPr id="8" name="Picture 7"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId2"/></p:blipFill><p:spPr><a:xfrm><a:off x="940341" y="4576750"/><a:ext cx="3096036" cy="1080318"/></a:xfrm></p:spPr></p:pic>
      <p:pic><p:nvPicPr><p:cNvPr id="9" name="Picture 8"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId3"/></p:blipFill><p:spPr><a:xfrm><a:off x="4493487" y="3486496"/><a:ext cx="3082862" cy="1080318"/></a:xfrm></p:spPr></p:pic>
      <p:pic><p:nvPicPr><p:cNvPr id="10" name="Picture 9"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId4"/></p:blipFill><p:spPr><a:xfrm><a:off x="4493487" y="4576750"/><a:ext cx="3096036" cy="1080318"/></a:xfrm></p:spPr></p:pic>
      <p:pic><p:nvPicPr><p:cNvPr id="81" name="Picture 13"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId5"/></p:blipFill><p:spPr><a:xfrm><a:off x="3200000" y="4800000"/><a:ext cx="586529" cy="596471"/></a:xfrm></p:spPr></p:pic>{speaker_xml}
    </p:spTree>
  </p:cSld>
  <p:timing><p:tnLst><p:par><p:cTn id="1"><p:childTnLst>{timing_audio}
      <p:par><p:cTn id="5"><p:childTnLst><p:set><p:cBhvr><p:cTn id="6"/><p:tgtEl><p:spTgt spid="81"/></p:tgtEl></p:cBhvr></p:set></p:childTnLst></p:cTn></p:par>
  </p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>
</p:sld>""".encode("utf-8")

    slide_rels = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image31.png"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image32.png"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image33.png"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image34.png"/>
  <Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image35.png"/>
  <Relationship Id="rId7" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/audio" Target="../media/old.mp3"/>
  <Relationship Id="rId8" Type="http://schemas.microsoft.com/office/2007/relationships/media" Target="../media/old.mp3"/>
  <Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image39.png"/>
  <Relationship Id="rId10" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image55.png"/>
  <Relationship Id="rId11" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image30.png"/>
</Relationships>"""

    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", ct_xml)
        z.writestr("ppt/presentation.xml", pres_xml)
        z.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        z.writestr("ppt/slides/slide1.xml", make_slide_xml("Câu 1", with_speaker=False))
        z.writestr("ppt/slides/_rels/slide1.xml.rels", slide_rels)
        z.writestr("ppt/slides/slide2.xml", make_slide_xml("Câu 2", with_speaker=True))
        z.writestr("ppt/slides/_rels/slide2.xml.rels", slide_rels)
        z.writestr("ppt/slides/slide3.xml", make_slide_xml("Câu hỏi phụ", with_speaker=False))
        z.writestr("ppt/slides/_rels/slide3.xml.rels", slide_rels)
        for img_name in ("image30.png", "image31.png", "image32.png", "image33.png", "image34.png", "image35.png", "image39.png", "image55.png"):
            z.writestr(f"ppt/media/{img_name}", png_bytes)
        z.writestr("ppt/media/old.mp3", b"ID3-fake")


class TestHtmlParser(unittest.TestCase):
    def test_extract_practice_id(self):
        self.assertEqual(
            extract_practice_id("https://vuihoc.vn/toan-lop-0/su-kien-bitu-phieu-luu-ki-1229/luyen-tap-84661"),
            "84661",
        )
        self.assertEqual(extract_practice_id("84661"), "84661")
        with self.assertRaises(ValueError):
            extract_practice_id("https://vuihoc.vn/tieu-hoc")

    def test_parse_rich_html_preserves_bold_entities_images_and_cleans_latex(self):
        parsed = parse_rich_html(
            '<p>Lan thích đọc. Mai cũng <strong>vậy</strong>.</p><p><img src="https://x.test/a.png"/></p>'
        )
        self.assertEqual(parsed["plain_text"], "Lan thích đọc. Mai cũng vậy.")
        self.assertEqual(parsed["images"], ["https://x.test/a.png"])
        self.assertFalse(parsed["has_latex"])
        runs = parsed["paragraphs"][0]
        self.assertTrue(any(r["text"] == "vậy" and r["bold"] for r in runs))

        latex_parsed = parse_rich_html(r"<p>Tính $\frac{1}{2} \times 4^2 \le 10$</p>")
        self.assertTrue(latex_parsed["has_latex"])
        self.assertEqual(latex_parsed["plain_text"], "Tính 1/2 × 4² ≤ 10")

        compact_latex = parse_rich_html(r"<p>$3\times2\div6$ và $50\%$, $x\le5$</p>")
        self.assertTrue(compact_latex["has_latex"])
        self.assertEqual(compact_latex["plain_text"], "3×2÷6 và 50%, x≤5")

        cmp_ans = parse_rich_html("<p>&gt;</p>", ">")
        self.assertEqual(cmp_ans["plain_text"], ">")

    def test_get_image_size_supports_webp_vp8x(self):
        # 640x480 WebP VP8X header
        vp8x = (
            b"RIFF\x1e\x00\x00\x00WEBPVP8X"
            + struct.pack("<I", 10)
            + b"\x00\x00\x00\x00"
            + (640 - 1).to_bytes(3, "little")
            + (480 - 1).to_bytes(3, "little")
        )
        self.assertEqual(get_image_size(vp8x), (640, 480))

    def test_parse_correct_answers_supports_positional_and_explicit(self):
        self.assertEqual(parse_correct_answers("B,A,c"), {1: 1, 2: 0, 3: 2})
        self.assertEqual(parse_correct_answers("1:B, 3:D"), {1: 1, 3: 3})
        self.assertEqual(parse_correct_answers(None), {})


class TestPptxUpdater(unittest.TestCase):
    def test_updates_multi_images_latex_waiting_zone_and_integrity(self):
        with tempfile.TemporaryDirectory() as td:
            tpl_path = os.path.join(td, "tpl.pptx")
            out_path = os.path.join(td, "out.pptx")
            img1 = os.path.join(td, "img1.png")
            img2 = os.path.join(td, "img2.png")
            with open(img1, "wb") as f:
                f.write(make_minimal_png(200, 200))
            with open(img2, "wb") as f:
                f.write(make_minimal_png(300, 150))
            build_synthetic_template(tpl_path)

            questions = [
                # Q1: 2 choices + 2 question images, no correct answer -> waiting zone
                {
                    "id": 1,
                    "raw_content": "<p>Look and <strong>choose</strong></p>",
                    "content_images": [img1, img2],
                    "file_audio": "",
                    "answers": [
                        {"content": "Alpha", "raw_content": "Alpha", "answer_image_url": ""},
                        {"content": "Beta", "raw_content": "Beta", "answer_image_url": ""},
                    ],
                },
                # Q2: 3 choices + LaTeX + no audio (cleans speaker & timing) -> waiting zone
                {
                    "id": 2,
                    "raw_content": r"<p>So sánh $\frac{3}{4} \times 8$:</p>",
                    "content_image": "",
                    "file_audio": "",
                    "answers": [
                        {"content": ">", "raw_content": "<p>&gt;</p>", "answer_image_url": ""},
                        {"content": "<", "raw_content": "<p>&lt;</p>", "answer_image_url": ""},
                        {"content": "=", "raw_content": "<p>=</p>", "answer_image_url": ""},
                    ],
                },
            ]

            res = build_presentation(tpl_path, questions, out_path)
            self.assertEqual(res["updatedSlides"], 2)
            self.assertTrue(res["integrity"]["ok"])
            self.assertEqual(res["slides"][0]["questionImagesCount"], 2)
            self.assertEqual(res["slides"][0]["checkmarkMode"], "keep_original")
            self.assertIn("CÓ_LATEX", res["slides"][1]["warnings"])

            with zipfile.ZipFile(out_path, "r") as zout:
                s1 = ET.fromstring(zout.read("ppt/slides/slide1.xml"))
                sp_tree1 = s1.find(f".//{{{NS_P}}}cSld/{{{NS_P}}}spTree")
                pics1 = sp_tree1.findall(f"{{{NS_P}}}pic")
                # board (1) + 2 answer boxes + 2 question images + 1 checkmark = 6 pics
                self.assertEqual(len(pics1), 6)
                for p_el in pics1:
                    nv_p = p_el.find(f"{{{NS_P}}}nvPicPr/{{{NS_P}}}cNvPr")
                    if nv_p is not None and nv_p.attrib.get("name", "").startswith("Question Image"):
                        p_off = p_el.find(f".//{{{NS_A}}}xfrm/{{{NS_A}}}off")
                        p_ext = p_el.find(f".//{{{NS_A}}}xfrm/{{{NS_A}}}ext")
                        self.assertLessEqual(int(p_off.attrib["y"]) + int(p_ext.attrib["cy"]), 909636 + 2179072)
                last_pic = sp_tree1[-1]
                self.assertEqual(last_pic.find(f".//{{{NS_P}}}cNvPr").attrib["name"], "Picture 13")
                chk_off = last_pic.find(f".//{{{NS_A}}}xfrm/{{{NS_A}}}off")
                self.assertEqual(int(chk_off.attrib["x"]), 3200000)
                self.assertEqual(int(chk_off.attrib["y"]), 4800000)

                s2_bytes = zout.read("ppt/slides/slide2.xml")
                self.assertNotIn(b'spid="29"', s2_bytes)
                self.assertIn(b'spid="81"', s2_bytes)
                self.assertIn("3/4 × 8".encode("utf-8"), s2_bytes)

    def test_places_checkmark_when_correct_answers_provided(self):
        with tempfile.TemporaryDirectory() as td:
            tpl_path = os.path.join(td, "tpl.pptx")
            out_path = os.path.join(td, "out.pptx")
            build_synthetic_template(tpl_path)

            questions = [
                {
                    "id": 1,
                    "raw_content": "<p>2 + 2 = ?</p>",
                    "answers": [
                        {"content": "3"},
                        {"content": "4"},
                    ],
                }
            ]
            res = build_presentation(tpl_path, questions, out_path, correct_answers="B")
            self.assertEqual(res["slides"][0]["checkmarkMode"], "placed:B")
            self.assertTrue(verify_pptx_integrity(out_path)["ok"])

            with zipfile.ZipFile(out_path, "r") as zout:
                s1 = ET.fromstring(zout.read("ppt/slides/slide1.xml"))
                sp_tree1 = s1.find(f".//{{{NS_P}}}cSld/{{{NS_P}}}spTree")
                chk = sp_tree1[-1]
                chk_x = int(chk.find(f".//{{{NS_A}}}xfrm/{{{NS_A}}}off").attrib["x"])
                chk_y = int(chk.find(f".//{{{NS_A}}}xfrm/{{{NS_A}}}off").attrib["y"])
                # Should be inside bottom answer box (y ~ 4950000), NOT waiting zone
                self.assertNotEqual(chk_x, CHECKMARK_WAITING_POS[0])
                self.assertGreater(chk_y, 4950000)

    def test_preview_presentation_reports_table_and_warnings(self):
        with tempfile.TemporaryDirectory() as td:
            tpl_path = os.path.join(td, "tpl.pptx")
            build_synthetic_template(tpl_path)

            questions = [
                {
                    "id": 1,
                    "raw_content": r"<p>Tính $\frac{1}{2} + 1$</p>",
                    "answers": [{"content": "1,5"}, {"content": "2"}],
                },
                {
                    "id": 2,
                    "raw_content": "<p>Audio question</p>",
                    "file_audio": "https://cdn.example/a.mp3",
                    "answers": [{"content": "A1"}, {"content": "A2"}],
                },
            ]

            prev = preview_presentation(tpl_path, questions, correct_answers="1:D, 2:A")
            self.assertEqual(prev["templateSlidesTotal"], 3)
            self.assertEqual(prev["plannedUpdates"], 2)
            self.assertEqual(prev["warningsCount"], 1)
            self.assertEqual(prev["slides"][0]["checkmarkMode"], "keep_original")
            self.assertIn("CÓ_LATEX", prev["slides"][0]["warnings"])
            self.assertIn("ANSWER_INDEX_OUT_OF_RANGE", prev["slides"][0]["warnings"])
            self.assertEqual(prev["slides"][1]["checkmarkMode"], "placed:A")
            self.assertIn("| Câu 1 | Slide 1 |", prev["previewTable"])
            self.assertIn("Giữ vị trí mẫu", prev["previewTable"])
            self.assertIn("Đánh sẵn vào A", prev["previewTable"])
            self.assertIn("Có công thức toán", prev["previewTable"])

    def test_shrinks_question_font_when_wrapped_lines_exceed_board(self):
        with tempfile.TemporaryDirectory() as td:
            tpl_path = os.path.join(td, "tpl.pptx")
            out_path = os.path.join(td, "out.pptx")
            build_synthetic_template(tpl_path)

            questions = [
                {
                    "id": 7,
                    "raw_content": (
                        "<p><strong>Đại từ in đậm trong đoạn văn sau thay thế cho từ ngữ nào?</strong></p>"
                        "<p>Lan rất thích đọc truyện cổ tích. Mai cũng <strong>vậy</strong>.</p>"
                    ),
                    "answers": [{"content": "A1"}, {"content": "A2"}],
                }
            ]
            res = build_presentation(tpl_path, questions, out_path)
            self.assertTrue(res["integrity"]["ok"])
            with zipfile.ZipFile(out_path, "r") as zout:
                s1 = ET.fromstring(zout.read("ppt/slides/slide1.xml"))
                for sp in s1.findall(f".//{{{NS_P}}}sp"):
                    nv = sp.find(f"{{{NS_P}}}nvSpPr/{{{NS_P}}}cNvPr")
                    if nv is not None and nv.attrib.get("name") == "Question Text Q1":
                        rpr = sp.find(f".//{{{NS_A}}}rPr")
                        sz = int(rpr.attrib["sz"])
                        self.assertLessEqual(sz, 2600)
                        break
                else:
                    self.fail("Question Text Q1 not found")

    def test_auto_tts_audio_for_look_and_choose_when_correct_answer_provided(self):
        with tempfile.TemporaryDirectory() as td:
            tpl_path = os.path.join(td, "tpl.pptx")
            out_path = os.path.join(td, "out.pptx")
            build_synthetic_template(tpl_path)

            questions = [
                {
                    "id": 1,
                    "raw_content": "<p>Q1 math</p>",
                    "answers": [{"content": "1"}, {"content": "2"}],
                },
                {
                    "id": 2,
                    "raw_content": "<p><strong>Look and choose</strong></p>",
                    "file_audio": "",
                    "answers": [
                        {"content": "juice"},
                        {"content": "dinosaur"},
                        {"content": "heel"},
                    ],
                },
            ]

            prev = preview_presentation(tpl_path, questions, correct_answers="1:A,2:B")
            self.assertTrue(prev["slides"][1]["hasAudio"])

            captured = []

            def fake_tts(text, _cache):
                captured.append(text)
                return (b"ID3-dinosaur", "mp3")

            res = build_presentation(
                tpl_path,
                questions,
                out_path,
                correct_answers="1:A,2:B",
                tts_fetcher=fake_tts,
            )
            self.assertEqual(captured, ["dinosaur"])
            self.assertTrue(res["slides"][1]["hasAudio"])
            self.assertTrue(verify_pptx_integrity(out_path)["ok"])

            with zipfile.ZipFile(out_path, "r") as zout:
                s2_xml = zout.read("ppt/slides/slide2.xml").decode("utf-8")
                self.assertIn('spid="29"', s2_xml)
                self.assertIn('dur="indefinite"', s2_xml)
                self.assertNotIn('dur="1500"', s2_xml)
                mp3_files = [n for n in zout.namelist() if n.endswith(".mp3") and "q2_audio" in n]
                self.assertEqual(len(mp3_files), 1)
                self.assertEqual(zout.read(mp3_files[0]), b"ID3-dinosaur")

    def test_preserves_timer_start_button_and_question_board_when_media_names_shift(self):
        with tempfile.TemporaryDirectory() as td:
            tpl_path = os.path.join(td, "tpl_shifted.pptx")
            out_path = os.path.join(td, "out_shifted.pptx")
            build_synthetic_template(tpl_path)

            # Shift media numbers like Week 3: board=image29, box1=image30, chk=image34, start=image35
            with zipfile.ZipFile(tpl_path, "r") as zin:
                entries = {n: zin.read(n) for n in zin.namelist()}
            entries["ppt/media/image29.png"] = entries["ppt/media/image30.png"]
            s1_xml = entries["ppt/slides/slide1.xml"].decode("utf-8").replace(
                "</p:spTree>",
                """
      <p:pic>
        <p:nvPicPr><p:cNvPr id="90" name="Hình ảnh 40"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId12"/></p:blipFill>
        <p:spPr><a:xfrm><a:off x="9346222" y="3296161"/><a:ext cx="2072388" cy="749717"/></a:xfrm></p:spPr>
      </p:pic>
    </p:spTree>""",
            )
            entries["ppt/slides/slide1.xml"] = s1_xml.encode("utf-8")
            rels_xml = (
                entries["ppt/slides/_rels/slide1.xml.rels"]
                .decode("utf-8")
                .replace("../media/image31.png", "../media/image30.png")
                .replace("../media/image35.png", "../media/image34.png")
                .replace("../media/image30.png\"/><", "../media/image29.png\"/><")
            )
            # Rebuild slide1.xml.rels cleanly with shifted targets: rId1->image30, rId5->image34, rId11->image29, rId12->image35
            entries["ppt/slides/_rels/slide1.xml.rels"] = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image30.png"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image31.png"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image32.png"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image33.png"/>
  <Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image34.png"/>
  <Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image39.png"/>
  <Relationship Id="rId10" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image55.png"/>
  <Relationship Id="rId11" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image29.png"/>
  <Relationship Id="rId12" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image35.png"/>
</Relationships>"""
            with zipfile.ZipFile(tpl_path, "w") as zout:
                for k, v in entries.items():
                    zout.writestr(k, v)

            questions = [
                {
                    "id": 1,
                    "raw_content": "<p>Tính: 10 - 9 = ?</p>",
                    "answers": [{"content": "1"}, {"content": "2"}],
                }
            ]
            res = build_presentation(tpl_path, questions, out_path, correct_answers="A")
            self.assertEqual(res["slides"][0]["checkmarkMode"], "placed:A")
            self.assertTrue(verify_pptx_integrity(out_path)["ok"])

            with zipfile.ZipFile(out_path, "r") as zout:
                s1 = ET.fromstring(zout.read("ppt/slides/slide1.xml"))
                sp_tree = s1.find(f".//{{{NS_P}}}cSld/{{{NS_P}}}spTree")
                by_name = {}
                for el in sp_tree:
                    nv = el.find(f".//{{{NS_P}}}cNvPr")
                    if nv is not None:
                        off = el.find(f".//{{{NS_A}}}xfrm/{{{NS_A}}}off")
                        ext = el.find(f".//{{{NS_A}}}xfrm/{{{NS_A}}}ext")
                        if off is not None and ext is not None:
                            by_name[nv.attrib.get("name", "")] = (
                                int(off.attrib["x"]),
                                int(off.attrib["y"]),
                                int(ext.attrib["cx"]),
                                int(ext.attrib["cy"]),
                            )
                # Start button must stay inside timer at x=9346222, y=3296161
                self.assertEqual(by_name["Hình ảnh 40"][:2], (9346222, 3296161))
                # Question Text Q1 must stay strictly inside question board (909636..3088708)
                qt = by_name["Question Text Q1"]
                self.assertGreaterEqual(qt[1], 909636)
                self.assertLessEqual(qt[1] + qt[3], 909636 + 2179072)
                # Real checkmark (Picture 13) must move into Answer A (x < 8500000, y >= 3600000)
                chk = by_name["Picture 13"]
                self.assertLess(chk[0], 8500000)
                self.assertGreater(chk[1], 3600000)


if __name__ == "__main__":
    unittest.main()
