"""CLI entrypoint for apps/pptx-builder."""

import argparse
import json
import sys

from html_parser import extract_practice_id, extract_questions_list
from pptx_updater import build_presentation


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Lắp câu hỏi từ vuihoc.vn vào file PowerPoint mẫu (.pptx)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_url = sub.add_parser("parse-url", help="Tách practiceId từ URL bài luyện tập vuihoc.vn")
    p_url.add_argument("url", help="URL dạng https://vuihoc.vn/.../luyen-tap-<id>")

    p_build = sub.add_parser("build", help="Cập nhật file .pptx mẫu từ JSON câu hỏi")
    p_build.add_argument("--template", required=True, help="Đường dẫn file .pptx mẫu")
    p_build.add_argument("--questions", required=True, help="Đường dẫn file JSON từ list-question API")
    p_build.add_argument("--out", required=True, help="Đường dẫn file .pptx kết quả")
    p_build.add_argument(
        "--include-q10",
        action="store_true",
        help="Cập nhật luôn Câu 10 / Câu hỏi phụ (mặc định giữ nguyên trong mẫu)",
    )

    args = parser.parse_args(argv)

    if args.command == "parse-url":
        pid = extract_practice_id(args.url)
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

    if args.command == "build":
        with open(args.questions, "r", encoding="utf-8") as f:
            payload = json.load(f)
        raw_questions = extract_questions_list(payload)
        result = build_presentation(
            template_path=args.template,
            raw_questions=raw_questions,
            output_path=args.out,
            include_q10=args.include_q10,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
