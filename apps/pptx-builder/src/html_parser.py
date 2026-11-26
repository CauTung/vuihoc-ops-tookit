"""HTML, LaTeX, answer-key & question payload normalization for vuihoc.vn practice items."""

from html import unescape
from html.parser import HTMLParser
import os
import re

LATEX_TOKEN_RE = re.compile(
    r"(\$\$?|\\\[|\\\]|\\\(|\\\)|\\(?:frac|times|div|cdot|pm|le|leq|ge|geq|ne|neq|approx|sqrt|left|right|text|mathrm|circ|degree)(?![A-Za-z])|\\%|\^\{?\d+\}?)"
)

SUPERSCRIPT_DIGITS = str.maketrans("0123456789+-()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁽⁾")


def _clean_latex_in_text(text: str) -> tuple[str, bool]:
    """Convert common inline math LaTeX tokens to readable Unicode while flagging presence."""
    if not text:
        return text, False

    has_latex = bool(LATEX_TOKEN_RE.search(text))
    if not has_latex:
        return text, False

    s = text
    # Strip math delimiters
    s = re.sub(r"\$\$|\$|\\\[|\\\]|\\\(|\\\)", "", s)
    # Remove \left and \right sizing prefixes
    s = re.sub(r"\\(?:left|right)(?![A-Za-z])", "", s)
    # Unwrap \text{...} / \mathrm{...}
    s = re.sub(r"\\(?:text|mathrm)\{([^{}]*)\}", r"\1", s)
    # Convert simple fractions \frac{a}{b} -> a/b (iteratively for nested simple cases)
    for _ in range(3):
        next_s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1/\2", s)
        if next_s == s:
            break
        s = next_s
    # Convert \sqrt{x} -> √(x)
    s = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", s)

    replacements = [
        (r"\\times(?![A-Za-z])", "×"),
        (r"\\div(?![A-Za-z])", "÷"),
        (r"\\cdot(?![A-Za-z])", "·"),
        (r"\\pm(?![A-Za-z])", "±"),
        (r"\\leq?(?![A-Za-z])", "≤"),
        (r"\\geq?(?![A-Za-z])", "≥"),
        (r"\\neq?(?![A-Za-z])", "≠"),
        (r"\\approx(?![A-Za-z])", "≈"),
        (r"\\degree(?![A-Za-z])", "°"),
        (r"\^\{\\circ\}|\^\\circ", "°"),
        (r"\\%", "%"),
    ]
    for pattern, repl in replacements:
        s = re.sub(pattern, repl, s)

    # Convert simple exponents ^2, ^{10} -> superscripts
    s = re.sub(
        r"\^\{?([0-9+\-()]+)\}?",
        lambda m: m.group(1).translate(SUPERSCRIPT_DIGITS),
        s,
    )
    # Collapse excess spaces introduced by stripped tokens
    s = re.sub(r" {2,}", " ", s)
    return s, True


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
        parts = data.split("\n")
        for idx, part in enumerate(parts):
            if idx > 0 and self.paragraphs and self.paragraphs[-1]:
                self._new_paragraph()
            stripped = part if part.strip() else (" " if self.paragraphs and self.paragraphs[-1] else "")
            if stripped:
                self._push_text(stripped)

    def handle_entityref(self, name: str) -> None:
        self._push_text(unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        self._push_text(unescape(f"&#{name};"))


def parse_rich_html(
    raw_html: str | None,
    fallback_text: str | None = "",
    clean_latex: bool = True,
) -> dict:
    """Parse HTML string into styled paragraphs, extracted image URLs, and LaTeX flag."""
    source = (raw_html or "").strip()
    if not source:
        source = (fallback_text or "").strip()
    if not source:
        return {"paragraphs": [], "images": [], "plain_text": "", "has_latex": False}

    if "<" not in source and "&" not in source:
        lines = [ln.strip() for ln in source.splitlines() if ln.strip()]
        has_latex = False
        paragraphs = []
        for ln in lines:
            text_val, found = _clean_latex_in_text(ln) if clean_latex else (ln, False)
            has_latex = has_latex or found
            paragraphs.append([{"text": text_val, "bold": False, "italic": False, "underline": False}])
        return {
            "paragraphs": paragraphs,
            "images": [],
            "plain_text": "\n".join("".join(r["text"] for r in p) for p in paragraphs),
            "has_latex": has_latex,
        }

    parser = _RichTextParser()
    parser.feed(source)
    parser.close()

    has_latex = False
    paragraphs = []
    for p in parser.paragraphs:
        joined = "".join(r["text"] for r in p).strip()
        if not joined:
            continue
        runs = []
        for r in p:
            run_copy = dict(r)
            if clean_latex:
                cleaned_t, found = _clean_latex_in_text(run_copy["text"])
                run_copy["text"] = cleaned_t
                has_latex = has_latex or found
            runs.append(run_copy)
        runs[0]["text"] = runs[0]["text"].lstrip()
        runs[-1]["text"] = runs[-1]["text"].rstrip()
        runs = [r for r in runs if r["text"]]
        if runs:
            paragraphs.append(runs)

    plain_text = "\n".join("".join(r["text"] for r in p) for p in paragraphs)
    return {
        "paragraphs": paragraphs,
        "images": parser.images,
        "plain_text": plain_text,
        "has_latex": has_latex,
    }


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


def _letter_to_index(tok: str) -> int:
    t = tok.strip().upper()
    mapping = {"A": 0, "B": 1, "C": 2, "D": 3, "1": 0, "2": 1, "3": 2, "4": 3}
    if t not in mapping:
        raise ValueError(f"Đáp án không hợp lệ: {tok!r} (chỉ hỗ trợ A/B/C/D hoặc 1/2/3/4)")
    return mapping[t]


def parse_correct_answers(spec: str | None) -> dict[int, int]:
    """Parse '--correct-answers' string or file path into {questionNumber: 0-based answerIndex}."""
    if not spec or not str(spec).strip():
        return {}

    raw = str(spec).strip()
    if os.path.isfile(raw):
        with open(raw, "r", encoding="utf-8") as f:
            raw = f.read().strip()

    if not raw:
        return {}

    if raw.startswith("{") or raw.startswith("["):
        import json

        data = json.loads(raw)
        if isinstance(data, list):
            return {idx + 1: _letter_to_index(str(v)) for idx, v in enumerate(data) if str(v).strip()}
        if isinstance(data, dict):
            return {int(k): _letter_to_index(str(v)) for k, v in data.items() if str(v).strip()}

    tokens = [t.strip() for t in re.split(r"[,;\n]+", raw) if t.strip()]
    result: dict[int, int] = {}
    positional_idx = 1
    for tok in tokens:
        m = re.fullmatch(r"(\d+)\s*[:=]\s*([A-Da-d1-4])", tok)
        if m:
            result[int(m.group(1))] = _letter_to_index(m.group(2))
        else:
            # Also support whitespace-separated tokens like "B A C"
            sub_tokens = [s for s in tok.split() if s]
            for st in sub_tokens:
                m_sub = re.fullmatch(r"(\d+)\s*[:=]\s*([A-Da-d1-4])", st)
                if m_sub:
                    result[int(m_sub.group(1))] = _letter_to_index(m_sub.group(2))
                else:
                    result[positional_idx] = _letter_to_index(st)
                    positional_idx += 1
    return result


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

    has_latex = bool(raw_q.get("is_latex")) or parsed_q["has_latex"]

    answers = []
    for raw_a in raw_q.get("answers") or []:
        parsed_a = parse_rich_html(raw_a.get("raw_content"), raw_a.get("content"))
        has_latex = has_latex or parsed_a["has_latex"]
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
        "has_latex": has_latex,
        "answers": answers,
    }
