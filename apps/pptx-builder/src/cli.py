"""CLI entrypoint for apps/pptx-builder."""

import argparse
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import sys

from html_parser import extract_practice_id, extract_questions_list
from pptx_updater import build_presentation, preview_presentation


def _setup_logger() -> logging.Logger:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    log_dir = os.path.join(repo_root, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "pptx-builder.log")

    logger = logging.getLogger("pptx-builder")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    return logger


def main(argv=None) -> int:
    logger = _setup_logger()
    parser = argparse.ArgumentParser(
        description="Lắp câu hỏi từ vuihoc.vn vào file PowerPoint mẫu (.pptx)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_url = sub.add_parser("parse-url", help="Tách practiceId từ URL bài luyện tập vuihoc.vn")
    p_url.add_argument("url", help="URL dạng https://vuihoc.vn/.../luyen-tap-<id>")

    p_preview = sub.add_parser("preview", help="Xem trước bảng đối chiếu slide trước khi xuất .pptx")
    p_preview.add_argument("--template", required=True, help="Đường dẫn file .pptx mẫu")
    p_preview.add_argument("--questions", required=True, help="Đường dẫn file JSON từ list-question API")
    p_preview.add_argument(
        "--correct-answers",
        default=None,
        help='Đáp án đúng (vd "B,A,C,B,A,B,A,C,D" hoặc "1:B,2:A" hoặc đường dẫn file)',
    )
    p_preview.add_argument(
        "--include-q10",
        action="store_true",
        help="Bao gồm cả Câu 10 / Câu hỏi phụ trong bảng xem trước",
    )

    p_build = sub.add_parser("build", help="Cập nhật file .pptx mẫu từ JSON câu hỏi")
    p_build.add_argument("--template", required=True, help="Đường dẫn file .pptx mẫu")
    p_build.add_argument("--questions", required=True, help="Đường dẫn file JSON từ list-question API")
    p_build.add_argument("--out", required=True, help="Đường dẫn file .pptx kết quả")
    p_build.add_argument(
        "--correct-answers",
        default=None,
        help='Đáp án đúng (vd "B,A,C,B,A,B,A,C,D" hoặc "1:B,2:A" hoặc đường dẫn file)',
    )
    p_build.add_argument(
        "--include-q10",
        action="store_true",
        help="Cập nhật luôn Câu 10 / Câu hỏi phụ (mặc định giữ nguyên trong mẫu)",
    )

    args = parser.parse_args(argv)

    try:
        if args.command == "parse-url":
            pid = extract_practice_id(args.url)
            logger.info("parse-url url=%s practiceId=%s", args.url, pid)
            print(
                json.dumps(
                    {
                        "practiceId": pid,
                        "apiUrl": f"https://api.vuihoc.vn/api/v5/practice/list-question?practiceId={pid}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0

        if args.command == "preview":
            logger.info(
                "preview start template=%s questions=%s include_q10=%s has_correct_answers=%s",
                args.template,
                args.questions,
                args.include_q10,
                bool(args.correct_answers),
            )
            with open(args.questions, "r", encoding="utf-8") as f:
                payload = json.load(f)
            raw_questions = extract_questions_list(payload)
            result = preview_presentation(
                template_path=args.template,
                raw_questions=raw_questions,
                include_q10=args.include_q10,
                correct_answers=args.correct_answers,
            )
            logger.info(
                "preview done plannedUpdates=%s missingSlides=%s warningsCount=%s",
                result["plannedUpdates"],
                result["missingQuestionSlides"],
                result["warningsCount"],
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0

        if args.command == "build":
            logger.info(
                "build start template=%s questions=%s out=%s include_q10=%s has_correct_answers=%s",
                args.template,
                args.questions,
                args.out,
                args.include_q10,
                bool(args.correct_answers),
            )
            with open(args.questions, "r", encoding="utf-8") as f:
                payload = json.load(f)
            raw_questions = extract_questions_list(payload)
            result = build_presentation(
                template_path=args.template,
                raw_questions=raw_questions,
                output_path=args.out,
                include_q10=args.include_q10,
                correct_answers=args.correct_answers,
            )
            logger.info(
                "build done updatedSlides=%s missingSlides=%s integrity=%s slides=%s",
                result["updatedSlides"],
                result["missingQuestionSlides"],
                result["integrity"],
                json.dumps(result["slides"], ensure_ascii=False),
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
    except Exception:
        logger.exception("Command %s failed", args.command)
        raise

    return 1


if __name__ == "__main__":
    sys.exit(main())
