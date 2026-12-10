"""Build an answer key (correct answer + explanation) from list-question JSON."""

import json
import re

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


def build_answer_key(path: str) -> list[dict]:
    rows = []
    for i, raw in enumerate(_load_questions(path), start=1):
        q = normalize_question(raw)
        correct = [
            idx for idx, a in enumerate(raw.get("answers") or []) if a.get("is_true")
        ]
        explain = parse_rich_html(raw.get("comment"), None)["plain_text"] if raw.get("comment") else ""
        rows.append(
            {
                "number": i,
                "question": q["plain_text"],
                "has_audio": bool(q["file_audio"]),
                "has_image": bool(q["images"]),
                "correct_letters": [LETTERS[c] for c in correct],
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
