"""HTML & question payload normalization utilities for vuihoc.vn practice items."""

from html import unescape
from html.parser import HTMLParser
import re


class _RichTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.paragraphs = [[]]
        self.images = []
        self._bold_depth = 0
        self._italic_depth = 0
        self._underline_depth = 0

    def _push_text(self, text: str) -> None:
        cleaned = text.replace("\xa0", " ")
        if not cleaned:
            return
        if not self.paragraphs:
            self.paragraphs.append([])
        cur = self.paragraphs[-1]
        style = {
            "bold": self._bold_depth > 0,
            "italic": self._italic_depth > 0,
            "underline": self._underline_depth > 0,
        }
        if cur and (
            cur[-1]["bold"] == style["bold"]
            and cur[-1]["italic"] == style["italic"]
            and cur[-1]["underline"] == style["underline"]
        ):
            cur[-1]["text"] += cleaned
        else:
            cur.append({"text": cleaned, **style})

    def _new_paragraph(self) -> None:
        if self.paragraphs and self.paragraphs[-1]:
            self.paragraphs.append([])

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        attr_map = dict(attrs)
        if t in ("strong", "b"):
            self._bold_depth += 1
        elif t in ("em", "i"):
            self._italic_depth += 1
        elif t == "u":
            self._underline_depth += 1
        elif t == "br":
            self._new_paragraph()
        elif t in ("p", "div", "li"):
            self._new_paragraph()
        elif t == "img":
            src = (attr_map.get("src") or "").strip()
            if src:
                self.images.append(src)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("strong", "b") and self._bold_depth > 0:
            self._bold_depth -= 1
        elif t in ("em", "i") and self._italic_depth > 0:
            self._italic_depth -= 1
        elif t == "u" and self._underline_depth > 0:
            self._underline_depth -= 1
        elif t in ("p", "div", "li"):
            self._new_paragraph()

    def handle_data(self, data: str) -> None:
        # Ignore raw indentation newlines between HTML block tags when paragraph is empty
        parts = data.split("\n")
        for idx, part in enumerate(parts):
            if idx > 0:
                if self.paragraphs and self.paragraphs[-1]:
                    self._new_paragraph()
            stripped = part if part.strip() else (" " if self.paragraphs and self.paragraphs[-1] else "")
            if stripped:
                self._push_text(stripped)

    def handle_entityref(self, name: str) -> None:
        self._push_text(unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        self._push_text(unescape(f"&#{name};"))


def parse_rich_html(raw_html: str | None, fallback_text: str | None = "") -> dict:
    """Parse HTML string into styled paragraphs and extracted image URLs."""
    source = (raw_html or "").strip()
    if not source:
        source = (fallback_text or "").strip()
    if not source:
        return {"paragraphs": [], "images": [], "plain_text": ""}

    # Plain multiline text without tags
    if "<" not in source and "&" not in source:
        lines = [ln.strip() for ln in source.splitlines() if ln.strip()]
        paragraphs = [[{"text": ln, "bold": False, "italic": False, "underline": False}] for ln in lines]
        return {
            "paragraphs": paragraphs,
            "images": [],
            "plain_text": "\n".join(lines),
        }

    parser = _RichTextParser()
    parser.feed(source)
    parser.close()

    paragraphs = []
    for p in parser.paragraphs:
        joined = "".join(r["text"] for r in p).strip()
        if not joined:
            continue
        # Trim outer whitespace on first/last run of paragraph
        runs = [dict(r) for r in p]
        runs[0]["text"] = runs[0]["text"].lstrip()
        runs[-1]["text"] = runs[-1]["text"].rstrip()
        runs = [r for r in runs if r["text"]]
        if runs:
            paragraphs.append(runs)

    plain_text = "\n".join("".join(r["text"] for r in p) for p in paragraphs)
    return {"paragraphs": paragraphs, "images": parser.images, "plain_text": plain_text}


def extract_practice_id(url_or_id: str) -> str:
    """Extract numeric practiceId from a vuihoc.vn practice URL or plain ID."""
    val = str(url_or_id or "").strip()
    if re.fullmatch(r"\d+", val):
        return val
    m = re.search(r"luyen-tap-(\d+)", val)
    if m:
        return m.group(1)
    raise ValueError(f"Không tìm thấy practiceId trong: {url_or_id!r}")


def extract_questions_list(payload) -> list[dict]:
    """Extract `list_question` array from either raw API JSON or a plain list."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        if isinstance(payload.get("list_question"), list):
            return payload["list_question"]
        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("list_question"), list):
            return data["list_question"]
    raise ValueError("JSON câu hỏi không đúng định dạng (cần list_question).")


def normalize_question(raw_q: dict) -> dict:
    """Normalize a single question object from `api.vuihoc.vn`."""
    parsed_q = parse_rich_html(raw_q.get("raw_content"), raw_q.get("content_text"))

    images = []
    seen = set()
    candidates = []
    if raw_q.get("content_image"):
        candidates.append(str(raw_q["content_image"]).strip())
    if isinstance(raw_q.get("content_images"), list):
        candidates.extend(str(u).strip() for u in raw_q["content_images"] if u)
    candidates.extend(parsed_q["images"])

    for url in candidates:
        if url and url not in seen:
            seen.add(url)
            images.append(url)

    answers = []
    for raw_a in raw_q.get("answers") or []:
        parsed_a = parse_rich_html(raw_a.get("raw_content"), raw_a.get("content"))
        ans_img = (raw_a.get("answer_image_url") or "").strip()
        if not ans_img and parsed_a["images"]:
            ans_img = parsed_a["images"][0]
        answers.append(
            {
                "paragraphs": parsed_a["paragraphs"],
                "plain_text": parsed_a["plain_text"],
                "image_url": ans_img,
                "audio_url": (raw_a.get("answer_audio_url") or "").strip(),
            }
        )

    return {
        "id": raw_q.get("id"),
        "paragraphs": parsed_q["paragraphs"],
        "plain_text": parsed_q["plain_text"],
        "images": images,
        "file_audio": (raw_q.get("file_audio") or "").strip(),
        "answers": answers,
    }
