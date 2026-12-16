"""OOXML (.pptx) question-slide updater preserving template themes, timers, and animations."""

from copy import deepcopy
import io
import mimetypes
import os
import posixpath
import re
import struct
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

from html_parser import normalize_question, parse_correct_answers

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
NS_A14 = "http://schemas.microsoft.com/office/drawing/2010/main"
NS_A16 = "http://schemas.microsoft.com/office/drawing/2014/main"
NS_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"

REL_TYPE_IMAGE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
REL_TYPE_AUDIO = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/audio"
REL_TYPE_MEDIA = "http://schemas.microsoft.com/office/2007/relationships/media"

STANDARD_NAMESPACES = {
    "a": NS_A,
    "r": NS_R,
    "p": NS_P,
    "p14": NS_P14,
    "a14": NS_A14,
    "a16": NS_A16,
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}

DEFAULT_QUESTION_BOARD = (483231, 909636, 8049229, 2179072)
CHECKMARK_WAITING_POS = (8750000, 4120000)


def _is_checkmark_pic(pos: tuple[int, int, int, int] | None) -> bool:
    return (
        pos is not None
        and pos[0] < 8500000
        and pos[1] >= 2800000
        and 400000 <= pos[2] <= 900000
        and 400000 <= pos[3] <= 900000
    )


def _is_answer_box_pic(pos: tuple[int, int, int, int] | None) -> bool:
    return (
        pos is not None
        and pos[0] < 8500000
        and pos[1] >= 2800000
        and 2400000 <= pos[2] <= 4500000
        and 750000 <= pos[3] <= 2200000
    )

LAYOUT_4_COMPACT = [
    (940341, 3486495, 3096036, 1080318),
    (940341, 4576750, 3096036, 1080318),
    (4493487, 3486496, 3082862, 1080318),
    (4493487, 4576750, 3096036, 1080318),
]

LAYOUT_4_WIDE = [
    (606568, 3150000, 3695700, 1650000),
    (606568, 4880000, 3695700, 1650000),
    (4547378, 3150000, 3680460, 1650000),
    (4546743, 4880000, 3695700, 1650000),
]

LAYOUT_3_VERTICAL = [
    (3056013, 3289275, 3096036, 1080318),
    (3056013, 4379530, 3096036, 1080318),
    (3059137, 5512521, 3082862, 1080318),
]

LAYOUT_2_VERTICAL = [
    (3056013, 3600000, 3096036, 1180000),
    (3056013, 4950000, 3096036, 1180000),
]


def _q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def _parse_xml_preserving_ns(xml_bytes: bytes) -> ET.Element:
    for prefix, uri in STANDARD_NAMESPACES.items():
        ET.register_namespace(prefix, uri)
    for _, elem in ET.iterparse(io.BytesIO(xml_bytes), events=("start-ns",)):
        prefix, uri = elem
        if prefix:
            ET.register_namespace(prefix, uri)
    return ET.fromstring(xml_bytes)


def _serialize_xml(root: ET.Element, default_ns: str | None = None) -> bytes:
    for prefix, uri in STANDARD_NAMESPACES.items():
        ET.register_namespace(prefix, uri)
    if default_ns:
        ET.register_namespace("", default_ns)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def get_image_size(data: bytes) -> tuple[int, int]:
    """Read (width, height) from PNG, JPEG, GIF, or WebP bytes without external dependencies."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return struct.unpack("<HH", data[6:10])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b"VP8X":
            w = 1 + int.from_bytes(data[24:27], "little")
            h = 1 + int.from_bytes(data[27:30], "little")
            return w, h
        if chunk == b"VP8L":
            b0, b1, b2, b3 = data[21:25]
            w = 1 + (((b1 & 0x3F) << 8) | b0)
            h = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
            return w, h
        if chunk == b"VP8 " and data[23:26] == b"\x9d\x01\x2a":
            w, h = struct.unpack("<HH", data[26:30])
            return w & 0x3FFF, h & 0x3FFF
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 4 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg_len = struct.unpack(">H", data[i + 2 : i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                return w, h
            i += 2 + seg_len
    return 800, 600


def fetch_media(url: str, cache: dict[str, tuple[bytes, str]]) -> tuple[bytes, str]:
    """Download media bytes (or read local file path) and infer file extension."""
    if url in cache:
        return cache[url]

    if os.path.isfile(url):
        with open(url, "rb") as f:
            data = f.read()
        ext = os.path.splitext(url)[1].lstrip(".").lower() or "png"
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
            ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
        ext = os.path.splitext(url.split("?")[0])[1].lstrip(".").lower()
        if not ext and ctype:
            guessed = mimetypes.guess_extension(ctype) or ""
            ext = guessed.lstrip(".").lower()
        if not ext:
            ext = "png"

    if ext == "jpg":
        ext = "jpeg"
    cache[url] = (data, ext)
    return data, ext


def _get_shape_text(elem: ET.Element) -> str:
    return "".join(t.text or "" for t in elem.findall(f".//{_q(NS_A, 't')}")).strip()


def _get_shape_id_name(elem: ET.Element) -> tuple[str | None, str]:
    nv = elem.find(f".//{_q(NS_P, 'cNvPr')}")
    if nv is None:
        return None, ""
    return nv.attrib.get("id"), nv.attrib.get("name", "")


def _get_xfrm(elem: ET.Element) -> tuple[int, int, int, int] | None:
    xfrm = elem.find(f".//{_q(NS_A, 'xfrm')}")
    if xfrm is None:
        return None
    off = xfrm.find(_q(NS_A, "off"))
    ext = xfrm.find(_q(NS_A, "ext"))
    if off is None or ext is None:
        return None
    return (
        int(off.attrib.get("x", 0)),
        int(off.attrib.get("y", 0)),
        int(ext.attrib.get("cx", 0)),
        int(ext.attrib.get("cy", 0)),
    )


def _set_xfrm(elem: ET.Element, x: int, y: int, cx: int | None = None, cy: int | None = None) -> None:
    xfrm = elem.find(f".//{_q(NS_A, 'xfrm')}")
    if xfrm is None:
        return
    off = xfrm.find(_q(NS_A, "off"))
    ext = xfrm.find(_q(NS_A, "ext"))
    if off is not None:
        off.attrib["x"] = str(int(x))
        off.attrib["y"] = str(int(y))
    if ext is not None:
        if cx is not None:
            ext.attrib["cx"] = str(int(cx))
        if cy is not None:
            ext.attrib["cy"] = str(int(cy))


def _get_pic_embed_rid(pic: ET.Element) -> str | None:
    blip = pic.find(f".//{_q(NS_A, 'blip')}")
    if blip is None:
        return None
    return blip.attrib.get(_q(NS_R, "embed"))


def _has_audio_ref(pic: ET.Element) -> bool:
    return (
        pic.find(f".//{_q(NS_A, 'audioFile')}") is not None
        or pic.find(f".//{_q(NS_P14, 'media')}") is not None
    )


def _next_shape_id(sp_tree: ET.Element, slide_root: ET.Element | None = None) -> int:
    max_id = 1
    for nv in sp_tree.findall(f".//{_q(NS_P, 'cNvPr')}"):
        try:
            max_id = max(max_id, int(nv.attrib.get("id", 0)))
        except ValueError:
            pass
    if slide_root is not None:
        for sp_tgt in slide_root.findall(f".//{_q(NS_P, 'timing')}//{_q(NS_P, 'spTgt')}"):
            try:
                max_id = max(max_id, int(sp_tgt.attrib.get("spid", 0)))
            except ValueError:
                pass
    return max_id + 1


def _next_rid(rels_root: ET.Element) -> str:
    max_n = 0
    for rel in rels_root:
        rid = rel.attrib.get("Id", "")
        m = re.fullmatch(r"rId(\d+)", rid)
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f"rId{max_n + 1}"


def _add_relationship(rels_root: ET.Element, rel_type: str, target: str) -> str:
    for rel in rels_root:
        if rel.attrib.get("Type") == rel_type and rel.attrib.get("Target") == target:
            return rel.attrib["Id"]
    rid = _next_rid(rels_root)
    rel_el = ET.SubElement(rels_root, _q(NS_RELS, "Relationship"))
    rel_el.attrib["Id"] = rid
    rel_el.attrib["Type"] = rel_type
    rel_el.attrib["Target"] = target
    return rid


def _ensure_content_type(ct_root: ET.Element, ext: str) -> None:
    mime_map = {
        "png": "image/png",
        "jpeg": "image/jpeg",
        "gif": "image/gif",
        "webp": "image/webp",
        "mp3": "audio/mpeg",
        "wav": "audio/x-wav",
    }
    ext_low = ext.lower()
    for el in ct_root:
        if el.tag.endswith("}Default") and el.attrib.get("Extension", "").lower() == ext_low:
            return
    if ext_low in mime_map:
        d = ET.SubElement(ct_root, _q(NS_CT, "Default"))
        d.attrib["Extension"] = ext_low
        d.attrib["ContentType"] = mime_map[ext_low]


def _make_textbox(
    shape_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
    paragraphs: list[list[dict]],
    font_size_pt: int,
    align: str = "ctr",
) -> ET.Element:
    sp = ET.Element(_q(NS_P, "sp"))
    nvSpPr = ET.SubElement(sp, _q(NS_P, "nvSpPr"))
    cNvPr = ET.SubElement(nvSpPr, _q(NS_P, "cNvPr"))
    cNvPr.attrib["id"] = str(shape_id)
    cNvPr.attrib["name"] = name
    cNvSpPr = ET.SubElement(nvSpPr, _q(NS_P, "cNvSpPr"))
    cNvSpPr.attrib["txBox"] = "1"
    ET.SubElement(nvSpPr, _q(NS_P, "nvPr"))

    spPr = ET.SubElement(sp, _q(NS_P, "spPr"))
    xfrm = ET.SubElement(spPr, _q(NS_A, "xfrm"))
    off = ET.SubElement(xfrm, _q(NS_A, "off"))
    off.attrib["x"] = str(int(x))
    off.attrib["y"] = str(int(y))
    ext = ET.SubElement(xfrm, _q(NS_A, "ext"))
    ext.attrib["cx"] = str(int(cx))
    ext.attrib["cy"] = str(int(cy))
    prstGeom = ET.SubElement(spPr, _q(NS_A, "prstGeom"))
    prstGeom.attrib["prst"] = "rect"
    ET.SubElement(prstGeom, _q(NS_A, "avLst"))
    ET.SubElement(spPr, _q(NS_A, "noFill"))

    txBody = ET.SubElement(sp, _q(NS_P, "txBody"))
    bodyPr = ET.SubElement(txBody, _q(NS_A, "bodyPr"))
    bodyPr.attrib["wrap"] = "square"
    bodyPr.attrib["rtlCol"] = "0"
    bodyPr.attrib["anchor"] = "ctr"
    ET.SubElement(bodyPr, _q(NS_A, "normAutofit"))
    ET.SubElement(txBody, _q(NS_A, "lstStyle"))

    sz_hundredths = str(int(font_size_pt * 100))
    if not paragraphs:
        paragraphs = [[{"text": "", "bold": False, "italic": False, "underline": False}]]

    for runs in paragraphs:
        p = ET.SubElement(txBody, _q(NS_A, "p"))
        pPr = ET.SubElement(p, _q(NS_A, "pPr"))
        pPr.attrib["algn"] = align
        for run in runs:
            r = ET.SubElement(p, _q(NS_A, "r"))
            rPr = ET.SubElement(r, _q(NS_A, "rPr"))
            rPr.attrib["lang"] = "vi-VN"
            rPr.attrib["sz"] = sz_hundredths
            rPr.attrib["b"] = "1" if run.get("bold") else "0"
            if run.get("italic"):
                rPr.attrib["i"] = "1"
            if run.get("underline"):
                rPr.attrib["u"] = "sng"
            rPr.attrib["dirty"] = "0"
            solidFill = ET.SubElement(rPr, _q(NS_A, "solidFill"))
            prstClr = ET.SubElement(solidFill, _q(NS_A, "prstClr"))
            prstClr.attrib["val"] = "black"
            for font_tag in ("latin", "ea", "cs"):
                f_el = ET.SubElement(rPr, _q(NS_A, font_tag))
                f_el.attrib["typeface"] = "Calibri"
            t = ET.SubElement(r, _q(NS_A, "t"))
            t.text = run.get("text", "")

    return sp


def _make_picture(
    shape_id: int,
    name: str,
    embed_rid: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
) -> ET.Element:
    pic = ET.Element(_q(NS_P, "pic"))
    nvPicPr = ET.SubElement(pic, _q(NS_P, "nvPicPr"))
    cNvPr = ET.SubElement(nvPicPr, _q(NS_P, "cNvPr"))
    cNvPr.attrib["id"] = str(shape_id)
    cNvPr.attrib["name"] = name
    cNvPicPr = ET.SubElement(nvPicPr, _q(NS_P, "cNvPicPr"))
    picLocks = ET.SubElement(cNvPicPr, _q(NS_A, "picLocks"))
    picLocks.attrib["noChangeAspect"] = "1"
    ET.SubElement(nvPicPr, _q(NS_P, "nvPr"))

    blipFill = ET.SubElement(pic, _q(NS_P, "blipFill"))
    blip = ET.SubElement(blipFill, _q(NS_A, "blip"))
    blip.attrib[_q(NS_R, "embed")] = embed_rid
    blip.attrib["cstate"] = "print"
    stretch = ET.SubElement(blipFill, _q(NS_A, "stretch"))
    ET.SubElement(stretch, _q(NS_A, "fillRect"))

    spPr = ET.SubElement(pic, _q(NS_P, "spPr"))
    xfrm = ET.SubElement(spPr, _q(NS_A, "xfrm"))
    off = ET.SubElement(xfrm, _q(NS_A, "off"))
    off.attrib["x"] = str(int(x))
    off.attrib["y"] = str(int(y))
    ext = ET.SubElement(xfrm, _q(NS_A, "ext"))
    ext.attrib["cx"] = str(int(cx))
    ext.attrib["cy"] = str(int(cy))
    prstGeom = ET.SubElement(spPr, _q(NS_A, "prstGeom"))
    prstGeom.attrib["prst"] = "rect"
    ET.SubElement(prstGeom, _q(NS_A, "avLst"))

    return pic


def _fit_box(img_w: int, img_h: int, box_x: int, box_y: int, box_cx: int, box_cy: int) -> tuple[int, int, int, int]:
    if img_w <= 0 or img_h <= 0:
        return box_x, box_y, box_cx, box_cy
    scale = min(box_cx / img_w, box_cy / img_h)
    w = int(img_w * scale)
    h = int(img_h * scale)
    x = box_x + (box_cx - w) // 2
    y = box_y + (box_cy - h) // 2
    return x, y, w, h


def _estimate_wrapped_lines(
    plain_text: str, box_cx: int, font_pt: int, has_bold: bool = False
) -> int:
    """Estimate wrapped line count inside a textbox using word boundaries."""
    width_pt = max(60.0, box_cx / 12700.0)
    avg_char_pt = font_pt * (0.53 if has_bold else 0.48)
    chars_per_line = max(8, int(width_pt / avg_char_pt))
    paras = (plain_text or "").splitlines() or [""]
    total_lines = 0
    for para in paras:
        words = para.split()
        if not words:
            total_lines += 1
            continue
        lines_in_para = 1
        cur_len = 0
        for w in words:
            wlen = len(w)
            if cur_len == 0:
                cur_len = wlen
            elif cur_len + 1 + wlen <= chars_per_line:
                cur_len += 1 + wlen
            else:
                lines_in_para += 1
                cur_len = wlen
                while cur_len > chars_per_line:
                    lines_in_para += 1
                    cur_len -= chars_per_line
        total_lines += lines_in_para
    return max(1, total_lines)


def _choose_fitting_font_size(
    plain_text: str,
    box_cx: int,
    box_cy: int,
    candidates: tuple[int, ...],
    has_bold: bool = False,
) -> int:
    """Pick the largest font size from `candidates` whose wrapped lines fit inside `(box_cx, box_cy)`."""
    height_pt = max(20.0, box_cy / 12700.0)
    for pt in candidates:
        lines = _estimate_wrapped_lines(plain_text, box_cx, pt, has_bold=has_bold)
        needed_pt = lines * pt * 1.22
        if needed_pt <= height_pt:
            return pt
    return candidates[-1]


def _has_bold_runs(paragraphs: list[list[dict]] | None) -> bool:
    if not paragraphs:
        return False
    return any(r.get("bold") for p in paragraphs for r in p)


def _choose_question_font_size(
    plain_text: str,
    has_image: bool,
    box_cx: int = 7400000,
    box_cy: int = 1660000,
    has_bold: bool = False,
) -> int:
    candidates = (28, 24, 22, 18, 16, 14) if has_image else (32, 28, 26, 22, 18, 16, 14)
    return _choose_fitting_font_size(plain_text, box_cx, box_cy, candidates, has_bold=has_bold)


def _choose_answer_font_size(
    plain_text: str,
    box_cx: int = 2200000,
    box_cy: int = 770000,
    has_bold: bool = False,
) -> int:
    return _choose_fitting_font_size(
        plain_text, box_cx, box_cy, (32, 26, 22, 18, 16, 14), has_bold=has_bold
    )


def _remove_timing_spid(slide_root: ET.Element, spid: str) -> None:
    timing = slide_root.find(_q(NS_P, "timing"))
    if timing is None or not spid:
        return

    def prune(parent: ET.Element) -> None:
        for child in list(parent):
            tag_local = child.tag.split("}")[-1]
            if tag_local in ("audio", "video", "par", "set", "animEffect", "cmd"):
                tgts = {
                    el.attrib.get("spid")
                    for el in child.findall(f".//{_q(NS_P, 'spTgt')}")
                    if el.attrib.get("spid")
                }
                if tgts == {spid}:
                    parent.remove(child)
                    continue
            prune(child)
            if tag_local == "par":
                ctn = child.find(_q(NS_P, "cTn"))
                if ctn is not None:
                    lst = ctn.find(_q(NS_P, "childTnLst"))
                    if lst is not None and len(list(lst)) == 0:
                        parent.remove(child)

    prune(timing)


def _update_timing_audio_duration(slide_root: ET.Element, spid: str, dur: str = "indefinite") -> None:
    """Update playFrom command duration for `spid` so replacement audio is not clipped."""
    timing = slide_root.find(_q(NS_P, "timing"))
    if timing is None or not spid:
        return
    for cmd in timing.findall(f".//{_q(NS_P, 'cmd')}"):
        if not (cmd.attrib.get("cmd") or "").startswith("playFrom"):
            continue
        tgt = cmd.find(f".//{_q(NS_P, 'spTgt')}")
        if tgt is None or tgt.attrib.get("spid") != spid:
            continue
        ctn = cmd.find(f"./{_q(NS_P, 'cBhvr')}/{_q(NS_P, 'cTn')}")
        if ctn is not None:
            ctn.attrib["dur"] = dur


def build_tts_audio_url(text: str) -> str:
    """Build TTS MP3 URL matching text language (Vietnamese or English)."""
    has_vi = any("\u0100" <= ch <= "\u1ef9" for ch in text)
    lang = "vi" if has_vi else "en"
    return (
        f"https://translate.google.com/translate_tts?ie=UTF-8&tl={lang}"
        f"&client=tw-ob&q={urllib.parse.quote(text)}"
    )


def _has_template_speaker(slide_root: ET.Element) -> bool:
    sp_tree = slide_root.find(f".//{_q(NS_P, 'cSld')}/{_q(NS_P, 'spTree')}")
    if sp_tree is None:
        return False
    for child in list(sp_tree):
        if not child.tag.endswith("}pic"):
            continue
        pos = _get_xfrm(child)
        if _has_audio_ref(child) and pos and pos[0] < 8500000 and pos[1] < 3200000:
            return True
    return False


def _resolve_auto_tts_answer_text(
    qnum: int,
    question: dict,
    placed_idx: int | None,
    has_template_speaker: bool,
) -> str | None:
    """Return correct-answer text for Câu 5 / Look-and-choose when template has speaker audio."""
    if question.get("file_audio") or not has_template_speaker or placed_idx is None:
        return None
    answers = question.get("answers") or []
    if not (0 <= placed_idx < len(answers)):
        return None
    is_q5_or_look = qnum == 5 or "look and choose" in (question.get("plain_text") or "").lower()
    if not is_q5_or_look:
        return None
    text = (answers[placed_idx].get("plain_text") or "").strip()
    return text or None


def _find_question_number(slide_root: ET.Element, include_q10: bool) -> int | None:
    for sp in slide_root.findall(f".//{_q(NS_P, 'cSld')}/{_q(NS_P, 'spTree')}/{_q(NS_P, 'sp')}"):
        _, sname = _get_shape_id_name(sp)
        if sname.startswith("Flowchart: Connector"):
            continue
        txt = _get_shape_text(sp)
        m = re.fullmatch(r"Câu\s*(\d+)", txt)
        if m:
            num = int(m.group(1))
            if 1 <= num <= 9 or (include_q10 and num == 10):
                return num
        if include_q10 and re.fullmatch(r"Câu\s*hỏi\s*phụ", txt, re.IGNORECASE):
            return 10
    return None


def _is_question_board_shape(tag: str, rel_basename: str, pos: tuple[int, int, int, int] | None, has_audio: bool) -> bool:
    if pos is None:
        return False
    x, y, cx, cy = pos
    if x >= 8500000 or cx >= 9000000:
        return False
    if tag in ("pic", "grpSp") and y < 1100000 and cx > 3000000 and cy > 1800000 and not has_audio:
        return True
    return False


def _detect_question_board_bounds(sp_tree: ET.Element, rmap: dict[str, str]) -> tuple[int, int, int, int]:
    boxes = []
    for child in list(sp_tree):
        tag = child.tag.split("}")[-1]
        if tag not in ("pic", "grpSp"):
            continue
        pos = _get_xfrm(child)
        er = _get_pic_embed_rid(child) if tag == "pic" else None
        base = posixpath.basename(rmap.get(er, "")) if er else ""
        has_aud = _has_audio_ref(child) if tag == "pic" else False
        if _is_question_board_shape(tag, base, pos, has_aud):
            boxes.append(pos)

    if not boxes:
        return DEFAULT_QUESTION_BOARD

    min_x = min(b[0] for b in boxes)
    min_y = min(b[1] for b in boxes)
    max_x = max(b[0] + b[2] for b in boxes)
    max_y = max(b[1] + b[3] for b in boxes)
    return min_x, min_y, max_x - min_x, max_y - min_y


def _is_preserved_static_pic(name: str, rel_basename: str, pos: tuple[int, int, int, int] | None, has_audio: bool) -> bool:
    if pos is None:
        return True
    x, y, cx, cy = pos
    if x >= 8500000 or cx >= 9000000:
        return True
    if "logo" in name.lower() or (y < 700000 and cx < 2500000 and x < 2500000):
        return True
    if _is_question_board_shape("pic", rel_basename, pos, has_audio):
        return True
    return False


def _choose_answer_layout(answers: list[dict]) -> list[tuple[int, int, int, int]]:
    count = len(answers)
    if count <= 2:
        return LAYOUT_2_VERTICAL[:count]
    if count == 3:
        max_len = max((len(a["plain_text"]) for a in answers), default=0)
        has_img = any(a["image_url"] for a in answers)
        if has_img:
            return [
                (2750000, 3100000, 3700000, 1150000),
                (2750000, 4320000, 3700000, 1150000),
                (2750000, 5540000, 3700000, 1150000),
            ]
        if max_len > 26:
            return [
                (2500000, 3289275, 4200000, 1080318),
                (2500000, 4379530, 4200000, 1080318),
                (2500000, 5512521, 4200000, 1080318),
            ]
        return LAYOUT_3_VERTICAL
    max_len = max((len(a["plain_text"]) for a in answers), default=0)
    has_img = any(a["image_url"] for a in answers)
    if max_len > 22 or has_img:
        return LAYOUT_4_WIDE[:count]
    return LAYOUT_4_COMPACT[:count]


def verify_pptx_integrity(pptx_path: str) -> dict:
    """Validate OOXML integrity of every slide in `pptx_path` (no duplicate IDs, broken rels, or orphan timing spids)."""
    with zipfile.ZipFile(pptx_path, "r") as z:
        names = set(z.namelist())
        slide_paths = sorted(n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n))
        for s_path in slide_paths:
            sroot = ET.fromstring(z.read(s_path))
            ids = [
                nv.attrib["id"]
                for nv in sroot.findall(f".//{_q(NS_P, 'cSld')}/{_q(NS_P, 'spTree')}//{_q(NS_P, 'cNvPr')}")
                if "id" in nv.attrib
            ]
            dups = [i for i in set(ids) if ids.count(i) > 1]
            if dups:
                raise ValueError(f"Trùng shape ID {dups} trong {s_path}")

            rels_path = s_path.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
            rels = (
                {
                    el.attrib["Id"]: (el.attrib.get("Target", ""), el.attrib.get("TargetMode", ""))
                    for el in ET.fromstring(z.read(rels_path))
                }
                if rels_path in names
                else {}
            )
            for el in sroot.iter():
                for attr in (_q(NS_R, "embed"), _q(NS_R, "link")):
                    rid = el.attrib.get(attr)
                    if rid:
                        entry = rels.get(rid)
                        if not entry:
                            raise ValueError(f"Liên kết {rid} bị thiếu trong {s_path}")
                        tgt, mode = entry
                        if mode.lower() == "external":
                            if not tgt:
                                raise ValueError(f"Liên kết ngoài {rid} rỗng trong {s_path}")
                            continue
                        if not tgt or posixpath.normpath(posixpath.join("ppt/slides", tgt)) not in names:
                            raise ValueError(f"Liên kết {rid} -> {tgt!r} bị hỏng trong {s_path}")

            spid_set = set(ids)
            for sp_tgt in sroot.findall(f".//{_q(NS_P, 'timing')}//{_q(NS_P, 'spTgt')}"):
                spid = sp_tgt.attrib.get("spid")
                if spid and spid not in spid_set:
                    raise ValueError(f"Timing spTgt spid={spid!r} không tồn tại trong {s_path}")

    return {"slidesChecked": len(slide_paths), "ok": True}


def _truncate_preview(text: str, limit: int = 70) -> str:
    compact = " / ".join(ln.strip() for ln in (text or "").splitlines() if ln.strip())
    if len(compact) <= limit:
        return compact
    return compact[: max(0, limit - 1)].rstrip() + "…"


def _escape_md_cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def _get_slide_targets(entries: dict[str, bytes]) -> list[str]:
    pres_root = _parse_xml_preserving_ns(entries["ppt/presentation.xml"])
    pres_rels = _parse_xml_preserving_ns(entries["ppt/_rels/presentation.xml.rels"])

    rid_to_slide_target = {}
    for rel in pres_rels:
        raw_t = rel.attrib["Target"].lstrip("/")
        norm_t = raw_t if raw_t.startswith("ppt/") else f"ppt/{raw_t}"
        rid_to_slide_target[rel.attrib["Id"]] = posixpath.normpath(norm_t)

    slide_targets = []
    for sld in pres_root.findall(f".//{_q(NS_P, 'sldIdLst')}/{_q(NS_P, 'sldId')}"):
        rid = sld.attrib.get(_q(NS_R, "id"))
        if rid in rid_to_slide_target:
            slide_targets.append(rid_to_slide_target[rid])
    return slide_targets


def _resolve_checkmark_mode(ans_idx: int | None, answers_count: int) -> tuple[str, int | None, str | None]:
    if ans_idx is None:
        return "keep_original", None, None
    if 0 <= ans_idx < answers_count:
        return f"placed:{'ABCD'[ans_idx]}", ans_idx, None
    return "keep_original", None, "ANSWER_INDEX_OUT_OF_RANGE"


def _friendly_slide_label(slide_path: str | None) -> str:
    if not slide_path:
        return "Chưa có"
    base = posixpath.basename(slide_path)
    m = re.fullmatch(r"slide(\d+)\.xml", base)
    return f"Slide {m.group(1)}" if m else base


def _friendly_pptx_warning(code: str) -> str:
    mapping = {
        "CÓ_LATEX": "Có công thức toán (nên xem lại)",
        "MISSING_SLIDE": "Thiếu slide trong mẫu",
        "TRUNCATED_ANSWERS": "Hơn 4 đáp án (chỉ lấy A–D)",
        "ANSWER_INDEX_OUT_OF_RANGE": "Đáp án vượt quá số ô (giữ vị trí mẫu)",
        "KHÔNG_CÓ_ĐÁP_ÁN": "Chưa có phương án trả lời",
        "TTS_AUDIO_FAILED": "Không tạo được âm thanh đáp án",
    }
    return mapping.get(code, code)


def format_pptx_preview_table(slides: list[dict]) -> str:
    """Format dry-run question mapping summary as a friendly Markdown review table for non-tech users."""
    if not slides:
        return "(Không tìm thấy câu hỏi nào khớp với file mẫu)"
    lines = [
        "| Câu | Vị trí | Nội dung câu hỏi | Các đáp án | Ảnh / Âm thanh | Dấu tích xanh | Lưu ý |",
        "|---:|---|---|---|---|---|---|",
    ]
    for s in slides:
        qnum = s["questionNumber"]
        slide_name = _friendly_slide_label(s.get("slide"))
        q_prev = _escape_md_cell(s.get("questionPreview") or "")
        ans_prev = _escape_md_cell(s.get("answersPreview") or "-")
        media_parts = []
        if s.get("questionImagesCount", 0) > 0:
            media_parts.append(f"{s['questionImagesCount']} ảnh đề")
        if s.get("answerImagesCount", 0) > 0:
            media_parts.append(f"{s['answerImagesCount']} ảnh đáp án")
        if s.get("hasAudio"):
            media_parts.append("Có âm thanh")
        media_txt = ", ".join(media_parts) if media_parts else "Không"
        chk_mode = s.get("checkmarkMode", "-")
        if chk_mode in ("keep_original", "waiting_zone"):
            chk_txt = "Giữ vị trí mẫu"
        elif chk_mode.startswith("placed:"):
            chk_txt = f"Đánh sẵn vào {chk_mode.split(':', 1)[1]}"
        else:
            chk_txt = chk_mode
        raw_warnings = s.get("warnings") or []
        warn_txt = ", ".join(_friendly_pptx_warning(w) for w in raw_warnings) if raw_warnings else "Sẵn sàng"
        lines.append(
            f"| Câu {qnum} | {slide_name} | {q_prev} | {ans_prev} | {media_txt} | {chk_txt} | {warn_txt} |"
        )
    return "\n".join(lines)


def preview_presentation(
    template_path: str,
    raw_questions: list[dict],
    include_q10: bool = False,
    correct_answers: dict[int, int] | str | None = None,
) -> dict:
    """Inspect template + normalized questions without writing `.pptx` so client can review first."""
    questions = [normalize_question(q) for q in raw_questions]
    max_q = 10 if include_q10 else 9
    answer_key = correct_answers if isinstance(correct_answers, dict) else parse_correct_answers(correct_answers)

    with zipfile.ZipFile(template_path, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}

    slide_targets = _get_slide_targets(entries)
    qnum_to_slide: dict[int, str] = {}
    speaker_qnums: set[int] = set()
    for target in slide_targets:
        sroot = _parse_xml_preserving_ns(entries[target])
        qnum = _find_question_number(sroot, include_q10=include_q10)
        if qnum is not None and qnum <= max_q and qnum not in qnum_to_slide:
            qnum_to_slide[qnum] = target
            if _has_template_speaker(sroot):
                speaker_qnums.add(qnum)

    slides_preview = []
    missing_slides = []
    target_count = min(max_q, len(questions))

    for qnum in range(1, target_count + 1):
        question = questions[qnum - 1]
        slide_path = qnum_to_slide.get(qnum)
        raw_answers = question["answers"]
        answers = raw_answers[:4]

        warnings = []
        if slide_path is None:
            warnings.append("MISSING_SLIDE")
            missing_slides.append(qnum)
        if question.get("has_latex"):
            warnings.append("CÓ_LATEX")
        if len(raw_answers) > 4:
            warnings.append("TRUNCATED_ANSWERS")
        if len(answers) == 0:
            warnings.append("KHÔNG_CÓ_ĐÁP_ÁN")

        chk_mode, placed_idx, chk_warn = _resolve_checkmark_mode(answer_key.get(qnum), len(answers))
        if chk_warn:
            warnings.append(chk_warn)
        has_auto_audio = (
            _resolve_auto_tts_answer_text(qnum, question, placed_idx, qnum in speaker_qnums) is not None
        )

        ans_labels = []
        for idx, ans in enumerate(answers):
            lbl = "ABCD"[idx]
            val = _truncate_preview(ans["plain_text"], 22) if ans["plain_text"] else ("[ảnh]" if ans["image_url"] else "-")
            ans_labels.append(f"{lbl}: {val}")

        slides_preview.append(
            {
                "questionNumber": qnum,
                "slide": slide_path,
                "questionPreview": _truncate_preview(question["plain_text"], 70),
                "answersCount": len(answers),
                "answersPreview": " ; ".join(ans_labels),
                "questionImagesCount": len(question["images"][:4]),
                "answerImagesCount": sum(1 for a in answers if a["image_url"]),
                "hasAudio": bool(question["file_audio"]) or has_auto_audio,
                "hasLatex": question.get("has_latex", False),
                "checkmarkMode": chk_mode,
                "warnings": warnings,
            }
        )

    return {
        "templateSlidesTotal": len(slide_targets),
        "questionsInApi": len(questions),
        "plannedUpdates": len(slides_preview) - len(missing_slides),
        "includeQ10": include_q10,
        "missingQuestionSlides": missing_slides,
        "warningsCount": sum(1 for s in slides_preview if s["warnings"]),
        "previewTable": format_pptx_preview_table(slides_preview),
        "slides": slides_preview,
    }


def build_presentation(
    template_path: str,
    raw_questions: list[dict],
    output_path: str,
    include_q10: bool = False,
    correct_answers: dict[int, int] | str | None = None,
    tts_fetcher=None,
) -> dict:
    """Update question slides 1..9 (optionally 10) in `template_path` and write `output_path`."""
    questions = [normalize_question(q) for q in raw_questions]
    max_q = 10 if include_q10 else 9

    if isinstance(correct_answers, dict):
        answer_key = correct_answers
    else:
        answer_key = parse_correct_answers(correct_answers)

    with zipfile.ZipFile(template_path, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}

    ct_root = _parse_xml_preserving_ns(entries["[Content_Types].xml"])
    slide_targets = _get_slide_targets(entries)

    template_speaker = None
    answer_box_slots: dict[int, tuple[ET.Element, str]] = {}
    for target in slide_targets:
        rels_path = target.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
        srels = _parse_xml_preserving_ns(entries[rels_path]) if rels_path in entries else None
        rmap = {r.attrib["Id"]: r.attrib["Target"] for r in srels} if srels is not None else {}
        sroot = _parse_xml_preserving_ns(entries[target])
        sp_tree = sroot.find(f".//{_q(NS_P, 'cSld')}/{_q(NS_P, 'spTree')}")
        if sp_tree is None:
            continue
        slide_boxes = []
        for child in list(sp_tree):
            if not child.tag.endswith("}pic"):
                continue
            pos = _get_xfrm(child)
            er = _get_pic_embed_rid(child)
            rel_t = rmap.get(er, "")
            if _is_answer_box_pic(pos):
                slide_boxes.append((pos[0], pos[1], child, rel_t))
            if template_speaker is None and _has_audio_ref(child) and pos and pos[0] < 8500000 and pos[1] < 3200000:
                audio_el = child.find(f".//{_q(NS_A, 'audioFile')}")
                media_el = child.find(f".//{_q(NS_P14, 'media')}")
                icon_t = rmap.get(er, "../media/image39.png")
                template_speaker = (deepcopy(child), icon_t, audio_el is not None, media_el is not None)
        slide_boxes.sort(key=lambda item: (0 if item[0] < 4000000 else 1, item[1]))
        for slot_idx, (_, _, box_el, rel_t) in enumerate(slide_boxes[:4]):
            if slot_idx not in answer_box_slots and rel_t:
                answer_box_slots[slot_idx] = (deepcopy(box_el), rel_t)

    media_cache: dict[str, tuple[bytes, str]] = {}
    media_counter = 1
    existing_media = set(entries.keys())
    report = []
    updated_q_nums = set()

    def alloc_media_path(prefix: str, ext: str) -> str:
        nonlocal media_counter
        while True:
            cand = f"ppt/media/{prefix}_{media_counter}.{ext}"
            media_counter += 1
            if cand not in existing_media:
                existing_media.add(cand)
                return cand

    for target in slide_targets:
        sroot = _parse_xml_preserving_ns(entries[target])
        qnum = _find_question_number(sroot, include_q10=include_q10)
        if qnum is None or qnum > max_q or qnum > len(questions):
            continue

        question = questions[qnum - 1]
        updated_q_nums.add(qnum)
        slide_warnings = []
        if question.get("has_latex"):
            slide_warnings.append("CÓ_LATEX")

        rels_path = target.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
        if rels_path in entries:
            srels = _parse_xml_preserving_ns(entries[rels_path])
        else:
            srels = ET.Element(_q(NS_RELS, "Relationships"))

        rmap = {r.attrib["Id"]: r.attrib["Target"] for r in srels}
        sp_tree = sroot.find(f".//{_q(NS_P, 'cSld')}/{_q(NS_P, 'spTree')}")
        board_x, board_y, board_cx, board_cy = _detect_question_board_bounds(sp_tree, rmap)

        answer_pics = []
        checkmark_pic = None
        speaker_pic = None
        badge_bottom = None
        to_remove = []

        for child in list(sp_tree):
            tag = child.tag.split("}")[-1]
            if tag in ("nvGrpSpPr", "grpSpPr"):
                continue
            sid, sname = _get_shape_id_name(child)
            pos = _get_xfrm(child)

            if tag == "sp":
                if sname.startswith("Flowchart: Connector"):
                    continue
                if pos and pos[0] >= 8500000:
                    continue
                txt = _get_shape_text(child)
                if re.fullmatch(r"Câu\s*(\d+|hỏi\s*phụ)", txt, re.IGNORECASE):
                    if pos and pos[0] < 8500000 and pos[1] < 1500000:
                        badge_bottom = pos[1] + pos[3]
                    continue
                to_remove.append(child)
            elif tag == "pic":
                er = _get_pic_embed_rid(child)
                rel_t = rmap.get(er, "")
                base = posixpath.basename(rel_t)
                has_aud = _has_audio_ref(child)

                if _is_preserved_static_pic(sname, base, pos, has_aud):
                    continue

                if has_aud and pos and pos[0] < 8500000 and pos[1] < 3200000:
                    speaker_pic = (child, sid)
                    continue

                if _is_checkmark_pic(pos):
                    checkmark_pic = child
                    continue

                if _is_answer_box_pic(pos):
                    answer_pics.append((pos[0], pos[1], child, base))
                    continue

                to_remove.append(child)

        for el in to_remove:
            sp_tree.remove(el)

        # Compute next_id BEFORE removing checkmark_pic so its id is never reused
        next_id = _next_shape_id(sp_tree, sroot)

        if checkmark_pic is not None and checkmark_pic in list(sp_tree):
            sp_tree.remove(checkmark_pic)

        # 1. Question text + optional 1 or more question images inside detected question board
        answers = question["answers"][:4]
        layout = _choose_answer_layout(answers)
        min_answer_y = min((b[1] for b in layout), default=3200000)

        q_imgs = question["images"]
        has_q_img = len(q_imgs) > 0
        q_has_bold = _has_bold_runs(question["paragraphs"])
        pad_x = max(250000, int(board_cx * 0.04))
        text_x = board_x + pad_x
        text_cx = max(2000000, board_cx - 2 * pad_x)
        board_bottom = board_y + board_cy
        safe_badge_top = (badge_bottom + 25000) if badge_bottom else 0

        if has_q_img:
            text_top = max(board_y + 260000, safe_badge_top)
            img_bottom = min(board_bottom - 220000, min_answer_y - 120000)
            avail_h = max(900000, img_bottom - text_top)
            max_text_cy = max(480000, int(avail_h * 0.42))
            q_font = _choose_question_font_size(
                question["plain_text"], True, box_cx=text_cx, box_cy=max_text_cy, has_bold=q_has_bold
            )
            q_lines = _estimate_wrapped_lines(question["plain_text"], text_cx, q_font, has_bold=q_has_bold)
            needed_text_cy = int(q_lines * q_font * 1.22 * 12700) + 120000
            text_cy = min(max_text_cy, max(450000, needed_text_cy))
            q_tb = _make_textbox(
                next_id,
                f"Question Text Q{qnum}",
                text_x,
                text_top,
                text_cx,
                text_cy,
                question["paragraphs"],
                q_font,
            )
            next_id += 1
            sp_tree.append(q_tb)

            img_area_y = text_top + text_cy + 40000
            img_area_cy = max(500000, img_bottom - img_area_y)
            imgs_to_embed = q_imgs[:4]
            slot_gap = 120000
            slot_cx = (text_cx - slot_gap * (len(imgs_to_embed) - 1)) // len(imgs_to_embed)

            for img_idx, img_url in enumerate(imgs_to_embed):
                img_bytes, img_ext = fetch_media(img_url, media_cache)
                _ensure_content_type(ct_root, img_ext)
                media_zip_path = alloc_media_path(f"q{qnum}_img", img_ext)
                entries[media_zip_path] = img_bytes
                img_rid = _add_relationship(
                    srels, REL_TYPE_IMAGE, f"../media/{posixpath.basename(media_zip_path)}"
                )
                iw, ih = get_image_size(img_bytes)
                slot_x = text_x + img_idx * (slot_cx + slot_gap)
                ix, iy, icx, icy = _fit_box(iw, ih, slot_x, img_area_y, slot_cx, img_area_cy)
                q_pic = _make_picture(
                    next_id, f"Question Image Q{qnum}_{img_idx + 1}", img_rid, ix, iy, icx, icy
                )
                next_id += 1
                sp_tree.append(q_pic)
        else:
            text_top = max(board_y + 350000, (badge_bottom + 40000) if badge_bottom else 0)
            text_bottom = min(board_bottom - 180000, min_answer_y - 100000)
            text_cy = max(600000, text_bottom - text_top)
            q_font = _choose_question_font_size(
                question["plain_text"], False, box_cx=text_cx, box_cy=text_cy, has_bold=q_has_bold
            )
            q_tb = _make_textbox(
                next_id,
                f"Question Text Q{qnum}",
                text_x,
                text_top,
                text_cx,
                text_cy,
                question["paragraphs"],
                q_font,
            )
            next_id += 1
            sp_tree.append(q_tb)

        resolved_chk_mode, placed_idx, chk_warn = _resolve_checkmark_mode(
            answer_key.get(qnum), len(layout)
        )
        if chk_warn:
            slide_warnings.append(chk_warn)

        # 2. Audio handling (explicit file_audio, or auto-TTS correct answer for Câu 5)
        audio_embedded = False
        aud_payload: tuple[bytes, str] | None = None
        if question["file_audio"]:
            aud_payload = fetch_media(question["file_audio"], media_cache)
        else:
            tts_text = _resolve_auto_tts_answer_text(
                qnum, question, placed_idx, speaker_pic is not None
            )
            if tts_text:
                try:
                    if tts_fetcher is not None:
                        aud_payload = tts_fetcher(tts_text, media_cache)
                    else:
                        aud_payload = fetch_media(build_tts_audio_url(tts_text), media_cache)
                except Exception:
                    slide_warnings.append("TTS_AUDIO_FAILED")

        if aud_payload is not None:
            aud_bytes, aud_ext = aud_payload
            _ensure_content_type(ct_root, aud_ext)
            aud_zip_path = alloc_media_path(f"q{qnum}_audio", aud_ext)
            entries[aud_zip_path] = aud_bytes
            rel_aud_target = f"../media/{posixpath.basename(aud_zip_path)}"
            aud_rid = _add_relationship(srels, REL_TYPE_AUDIO, rel_aud_target)
            med_rid = _add_relationship(srels, REL_TYPE_MEDIA, rel_aud_target)

            if speaker_pic is None and template_speaker is not None:
                cloned_spk, icon_t, _, _ = template_speaker
                spk_copy = deepcopy(cloned_spk)
                nv = spk_copy.find(f".//{_q(NS_P, 'cNvPr')}")
                nv.attrib["id"] = str(next_id)
                nv.attrib["name"] = f"Audio Q{qnum}"
                next_id += 1
                icon_rid = _add_relationship(srels, REL_TYPE_IMAGE, icon_t)
                spk_copy.find(f".//{_q(NS_A, 'blip')}").attrib[_q(NS_R, "embed")] = icon_rid
                sp_tree.append(spk_copy)
                speaker_pic = (spk_copy, nv.attrib["id"])

            if speaker_pic is not None:
                spk_el, spk_id = speaker_pic
                audio_el = spk_el.find(f".//{_q(NS_A, 'audioFile')}")
                if audio_el is not None:
                    audio_el.attrib[_q(NS_R, "link")] = aud_rid
                media_el = spk_el.find(f".//{_q(NS_P14, 'media')}")
                if media_el is not None:
                    media_el.attrib[_q(NS_R, "embed")] = med_rid
                _update_timing_audio_duration(sroot, spk_id, "indefinite")
                audio_embedded = True
        elif speaker_pic is not None:
            spk_el, spk_id = speaker_pic
            if spk_el in list(sp_tree):
                sp_tree.remove(spk_el)
            _remove_timing_spid(sroot, spk_id)

        # 3. Answer boxes (2, 3, or 4 choices; column-first order)
        answer_pics.sort(key=lambda item: (0 if item[0] < 4000000 else 1, item[1]))

        for _, _, pic_el, _ in answer_pics:
            if pic_el in list(sp_tree):
                sp_tree.remove(pic_el)

        for idx, ans in enumerate(answers):
            bx, by, bcx, bcy = layout[idx]

            box_pic = None
            if idx < len(answer_pics):
                box_pic = answer_pics[idx][2]
            elif idx in answer_box_slots:
                tmpl_pic, tmpl_rel = answer_box_slots[idx]
                box_pic = deepcopy(tmpl_pic)
                new_rid = _add_relationship(srels, REL_TYPE_IMAGE, tmpl_rel)
                box_pic.find(f".//{_q(NS_A, 'blip')}").attrib[_q(NS_R, "embed")] = new_rid
                nv = box_pic.find(f".//{_q(NS_P, 'cNvPr')}")
                if nv is not None:
                    nv.attrib["id"] = str(next_id)
                    next_id += 1
            elif answer_pics:
                box_pic = deepcopy(answer_pics[0][2])
                nv = box_pic.find(f".//{_q(NS_P, 'cNvPr')}")
                if nv is not None:
                    nv.attrib["id"] = str(next_id)
                    next_id += 1

            if box_pic is not None:
                _set_xfrm(box_pic, bx, by, bcx, bcy)
                sp_tree.append(box_pic)

            if ans["image_url"]:
                a_bytes, a_ext = fetch_media(ans["image_url"], media_cache)
                _ensure_content_type(ct_root, a_ext)
                a_zip_path = alloc_media_path(f"q{qnum}_a{idx+1}", a_ext)
                entries[a_zip_path] = a_bytes
                a_rid = _add_relationship(
                    srels, REL_TYPE_IMAGE, f"../media/{posixpath.basename(a_zip_path)}"
                )
                aw, ah = get_image_size(a_bytes)
                a_pad_x = int(bcx * 0.14)
                a_pad_y = int(bcy * 0.12)
                ax, ay, acx, acy = _fit_box(aw, ah, bx + a_pad_x, by + a_pad_y, bcx - 2 * a_pad_x, bcy - 2 * a_pad_y)
                a_pic = _make_picture(next_id, f"Answer Image Q{qnum}_{idx+1}", a_rid, ax, ay, acx, acy)
                next_id += 1
                sp_tree.append(a_pic)

            if ans["plain_text"]:
                a_pad_x = int(bcx * 0.14)
                a_pad_y = int(bcy * 0.14)
                a_box_cx = bcx - 2 * a_pad_x
                a_box_cy = bcy - 2 * a_pad_y
                a_font = _choose_answer_font_size(
                    ans["plain_text"],
                    box_cx=a_box_cx,
                    box_cy=a_box_cy,
                    has_bold=_has_bold_runs(ans["paragraphs"]),
                )
                a_tb = _make_textbox(
                    next_id,
                    f"Answer Text Q{qnum}_{idx+1}",
                    bx + a_pad_x,
                    by + a_pad_y,
                    a_box_cx,
                    a_box_cy,
                    ans["paragraphs"],
                    a_font,
                )
                next_id += 1
                sp_tree.append(a_tb)

        # 4. Checkmark positioning: move to explicit answer box, or keep original template position
        checkmark_mode = "none"
        if checkmark_pic is not None:
            chk_pos = _get_xfrm(checkmark_pic)
            cw = chk_pos[2] if chk_pos else 586529
            ch = chk_pos[3] if chk_pos else 596471
            checkmark_mode = resolved_chk_mode
            if placed_idx is not None:
                bx, by, bcx, bcy = layout[placed_idx]
                _set_xfrm(
                    checkmark_pic,
                    bx + bcx - cw - 80000,
                    by + bcy - ch - 80000,
                )
            sp_tree.append(checkmark_pic)

        entries[target] = _serialize_xml(sroot)
        entries[rels_path] = _serialize_xml(srels, default_ns=NS_RELS)

        report.append(
            {
                "questionNumber": qnum,
                "slide": target,
                "answersCount": len(answers),
                "questionImagesCount": len(q_imgs[:4]),
                "hasQuestionImage": has_q_img,
                "answerImagesCount": sum(1 for a in answers if a["image_url"]),
                "hasAudio": audio_embedded,
                "hasLatex": question.get("has_latex", False),
                "checkmarkMode": checkmark_mode,
                "warnings": slide_warnings,
            }
        )

    entries["[Content_Types].xml"] = _serialize_xml(ct_root, default_ns=NS_CT)

    out_dir = os.path.dirname(os.path.abspath(output_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, content in entries.items():
            zout.writestr(name, content)

    integrity = verify_pptx_integrity(output_path)

    expected_nums = set(range(1, min(max_q, len(questions)) + 1))
    missing_slides = sorted(expected_nums - updated_q_nums)

    return {
        "outputPath": os.path.abspath(output_path),
        "updatedSlides": len(report),
        "missingQuestionSlides": missing_slides,
        "integrity": integrity,
        "slides": report,
    }
