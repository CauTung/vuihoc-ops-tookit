"""CLI entrypoint for apps/pptx-builder."""

import argparse
from datetime import datetime
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import subprocess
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


def _default_daily_output_path() -> str:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    date_str = datetime.now().strftime("%Y-%m-%d")
    return os.path.join(repo_root, "output", date_str, "ket-qua.pptx")


def _reveal_in_file_manager(file_path: str) -> bool:
    """Open OS file manager selecting `file_path` without failing the build."""
    abs_path = os.path.abspath(file_path)
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer.exe", f"/select,{abs_path}"])
            return True
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R", abs_path])
            return True
        subprocess.Popen(["xdg-open", os.path.dirname(abs_path)])
        return True
    except Exception:
        return False


def main(argv=None) -> int:
    logger = _setup_logger()
    parser = argparse.ArgumentParser(
        description="Lắp câu hỏi từ vuihoc.vn vào file PowerPoint mẫu (.pptx)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_url = sub.add_parser("parse-url", help="Tách practiceId từ URL bài luyện tập vuihoc.vn")
    p_url.add_argument("url", help="URL dạng https://vuihoc.vn/.../luyen-tap-<id>")

    p_key = sub.add_parser("answer-key", help="Bảng đáp án đúng + dữ liệu kiểm chứng từ JSON câu hỏi (chỉ đọc)")
    p_key.add_argument("--questions", required=True, help="Đường dẫn file JSON từ list-question API")
    p_key.add_argument("--json", action="store_true", help="In JSON đầy đủ (gồm phương án và media) thay vì bảng")
    p_key.add_argument(
        "--download-media",
        default=None,
        help="Thư mục tải sẵn ảnh/audio câu hỏi và đáp án để AI kiểm chứng trực tiếp (vd: tmp/media)",
    )

    p_preview = sub.add_parser("preview", help="Xem trước bảng đối chiếu slide trước khi xuất .pptx")
    p_preview.add_argument("--template", required=True, help="Đường dẫn file .pptx mẫu")
    p_preview.add_argument("--questions", required=True, help="Đường dẫn file JSON từ list-question API")
    p_preview.add_argument(
        "--correct-answers",
        default=None,
        help='Đáp án đúng (vd "B,A,C,B,A,B,A,C,D" hoặc "1:B,2:A" hoặc đường dẫn file)',
    )
    p_preview.add_argument(
        "--use-system-answers",
        action="store_true",
        help="Tự động lấy đáp án is_true từ JSON câu hỏi nếu không truyền --correct-answers",
    )
    p_preview.add_argument(
        "--include-q10",
        action="store_true",
        help="Bao gồm cả Câu 10 / Câu hỏi phụ trong bảng xem trước",
    )

    p_build = sub.add_parser("build", help="Cập nhật file .pptx mẫu từ JSON câu hỏi")
    p_build.add_argument("--template", required=True, help="Đường dẫn file .pptx mẫu")
    p_build.add_argument("--questions", required=True, help="Đường dẫn file JSON từ list-question API")
    p_build.add_argument(
        "--out",
        default=None,
        help="Đường dẫn file .pptx kết quả (mặc định: output/<YYYY-MM-DD>/ket-qua.pptx)",
    )
    p_build.add_argument(
        "--correct-answers",
        default=None,
        help='Đáp án đúng (vd "B,A,C,B,A,B,A,C,D" hoặc "1:B,2:A" hoặc đường dẫn file)',
    )
    p_build.add_argument(
        "--use-system-answers",
        action="store_true",
        help="Tự động lấy đáp án is_true từ JSON câu hỏi nếu không truyền --correct-answers",
    )
    p_build.add_argument(
        "--include-q10",
        action="store_true",
        help="Cập nhật luôn Câu 10 / Câu hỏi phụ (mặc định giữ nguyên trong mẫu)",
    )
    p_build.add_argument(
        "--open-folder",
        action="store_true",
        help="Mở thư mục chứa file kết quả sau khi tạo xong",
    )

    args = parser.parse_args(argv)

    try:
        if args.command == "answer-key":
            from answer_key import build_answer_key, format_table

            rows = build_answer_key(args.questions, download_media_dir=args.download_media)
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8")
            print(json.dumps(rows, ensure_ascii=False, indent=2) if args.json else format_table(rows))
            return 0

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
            from answer_key import extract_positional_answer_string

            with open(args.questions, "r", encoding="utf-8") as f:
                payload = json.load(f)
            raw_questions = extract_questions_list(payload)
            max_q = 10 if args.include_q10 else 9
            system_answers = extract_positional_answer_string(raw_questions, max_q=max_q)
            effective_answers = args.correct_answers or (system_answers if args.use_system_answers else None)
            logger.info(
                "preview start template=%s questions=%s include_q10=%s has_correct_answers=%s",
                args.template,
                args.questions,
                args.include_q10,
                bool(effective_answers),
            )
            result = preview_presentation(
                template_path=args.template,
                raw_questions=raw_questions,
                include_q10=args.include_q10,
                correct_answers=effective_answers,
            )
            result["systemCorrectAnswers"] = system_answers
            logger.info(
                "preview done plannedUpdates=%s missingSlides=%s warningsCount=%s",
                result["plannedUpdates"],
                result["missingQuestionSlides"],
                result["warningsCount"],
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0

        if args.command == "build":
            from answer_key import extract_positional_answer_string

            out_path = args.out or _default_daily_output_path()
            with open(args.questions, "r", encoding="utf-8") as f:
                payload = json.load(f)
            raw_questions = extract_questions_list(payload)
            max_q = 10 if args.include_q10 else 9
            effective_answers = args.correct_answers or (
                extract_positional_answer_string(raw_questions, max_q=max_q)
                if args.use_system_answers
                else None
            )
            logger.info(
                "build start template=%s questions=%s out=%s include_q10=%s has_correct_answers=%s",
                args.template,
                args.questions,
                out_path,
                args.include_q10,
                bool(effective_answers),
            )
            result = build_presentation(
                template_path=args.template,
                raw_questions=raw_questions,
                output_path=out_path,
                include_q10=args.include_q10,
                correct_answers=effective_answers,
            )
            result["outputDir"] = os.path.dirname(result["outputPath"])
            if args.open_folder:
                result["folderOpened"] = _reveal_in_file_manager(result["outputPath"])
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
