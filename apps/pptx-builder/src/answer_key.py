"""Build an answer key & verification payload from list-question JSON."""

import json
import os
import re
import urllib.parse
import urllib.request

from html_parser import normalize_question, parse_rich_html

LETTERS = "ABCDEFGH"


def _load_questions(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("data", data)
        if isinstance(data, dict):
            data = data.get("list_question", [])
    return data or []


def _paragraphs_to_rich_text(paragraphs: list[list[dict]]) -> str:
    lines = []
    for p in paragraphs:
        parts = []
        for r in p:
            t = r.get("text", "")
            if not t:
                continue
            if r.get("bold"):
                t = f"**{t}**"
            if r.get("underline"):
                t = f"<u>{t}</u>"
            if r.get("italic"):
                t = f"*{t}*"
            parts.append(t)
        line = "".join(parts).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _guess_ext(url: str, default_ext: str) -> str:
    parsed = urllib.parse.urlparse(url)
    _, ext = os.path.splitext(parsed.path)
    if ext and len(ext) <= 6:
        return ext.lower()
    return default_ext


def _download_file(url: str, dest_dir: str, stem: str, default_ext: str) -> str:
    os.makedirs(dest_dir, exist_ok=True)
    ext = _guess_ext(url, default_ext)
    dest_path = os.path.abspath(os.path.join(dest_dir, f"{stem}{ext}"))
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp, open(dest_path, "wb") as out:
        out.write(resp.read())
    return dest_path


def _coerce_questions(source: str | list[dict]) -> list[dict]:
    if isinstance(source, list):
        return source
    return _load_questions(source)


def extract_positional_answer_string(source: str | list[dict], max_q: int = 9) -> str | None:
    """Return positional ('B,A,...') or explicit ('1:B,3:A') correct-answer string from `is_true` flags."""
    questions = _coerce_questions(source)[:max_q]
    pairs: list[tuple[int, str]] = []
    for idx, raw in enumerate(questions, start=1):
        raw_answers = raw.get("answers") or []
        true_indices = [i for i, a in enumerate(raw_answers) if a.get("is_true")]
        if len(true_indices) == 1 and true_indices[0] < len(LETTERS):
            pairs.append((idx, LETTERS[true_indices[0]]))
    if not pairs:
        return None
    if len(pairs) == len(questions) and [p[0] for p in pairs] == list(range(1, len(questions) + 1)):
        return ",".join(letter for _, letter in pairs)
    return ",".join(f"{qnum}:{letter}" for qnum, letter in pairs)


def build_answer_key(path: str, download_media_dir: str | None = None) -> list[dict]:
    rows = []
    for i, raw in enumerate(_load_questions(path), start=1):
        q = normalize_question(raw)
        raw_answers = raw.get("answers") or []
        correct = [idx for idx, a in enumerate(raw_answers) if a.get("is_true")]

        question_images = []
        for img_idx, img_url in enumerate(q["images"], start=1):
            item = {"url": img_url}
            if download_media_dir:
                try:
                    item["local_path"] = _download_file(img_url, download_media_dir, f"q{i}_img{img_idx}", ".png")
                except Exception as exc:
                    item["download_error"] = str(exc)
            question_images.append(item)

        question_audio = None
        if q["file_audio"]:
            question_audio = {"url": q["file_audio"]}
            if download_media_dir:
                try:
                    question_audio["local_path"] = _download_file(
                        q["file_audio"], download_media_dir, f"q{i}_audio", ".mp3"
                    )
                except Exception as exc:
                    question_audio["download_error"] = str(exc)

        options = []
        for opt_idx, (norm_a, raw_a) in enumerate(zip(q["answers"], raw_answers)):
            letter = LETTERS[opt_idx] if opt_idx < len(LETTERS) else str(opt_idx + 1)
            opt = {
                "letter": letter,
                "text": norm_a["plain_text"],
                "rich_text": _paragraphs_to_rich_text(norm_a["paragraphs"]),
                "is_true": bool(raw_a.get("is_true")),
            }
            if norm_a["image_url"]:
                opt["image_url"] = norm_a["image_url"]
                if download_media_dir:
                    try:
                        opt["image_local_path"] = _download_file(
                            norm_a["image_url"], download_media_dir, f"q{i}_opt{letter}", ".png"
                        )
                    except Exception as exc:
                        opt["image_download_error"] = str(exc)
            if norm_a["audio_url"]:
                opt["audio_url"] = norm_a["audio_url"]
                if download_media_dir:
                    try:
                        opt["audio_local_path"] = _download_file(
                            norm_a["audio_url"], download_media_dir, f"q{i}_opt{letter}_audio", ".mp3"
                        )
                    except Exception as exc:
                        opt["audio_download_error"] = str(exc)
            options.append(opt)

        explain = parse_rich_html(raw.get("comment"), None)["plain_text"] if raw.get("comment") else ""
        rows.append(
            {
                "number": i,
                "question": q["plain_text"],
                "question_rich": _paragraphs_to_rich_text(q["paragraphs"]),
                "has_audio": bool(q["file_audio"]),
                "has_image": bool(q["images"]),
                "question_images": question_images,
                "question_audio": question_audio,
                "options": options,
                "correct_letters": [LETTERS[c] for c in correct if c < len(LETTERS)],
                "correct_texts": [q["answers"][c]["plain_text"] for c in correct],
                "explanation": re.sub(r"\s+", " ", explain).strip(),
            }
        )
    return rows


def format_table(rows: list[dict]) -> str:
    lines = ["| Câu | Đáp án đúng | Giải thích |", "|---|---|---|"]
    for r in rows:
        ans = ", ".join(
            f"{l}. {t}" if t else l for l, t in zip(r["correct_letters"], r["correct_texts"])
        ) or "(chưa có)"
        note = []
        if r["has_audio"]:
            note.append("câu nghe audio")
        if r["has_image"]:
            note.append("có hình")
        exp = r["explanation"] or "—"
        if note:
            exp += f" ({', '.join(note)})"
        lines.append(f"| {r['number']} | {ans} | {exp} |")
    summary = ", ".join(
        f"{r['number']} {'/'.join(r['correct_letters']) or '?'}" for r in rows
    )
    return "\n".join(lines) + f"\n\n**Tổng hợp:** {summary}"
