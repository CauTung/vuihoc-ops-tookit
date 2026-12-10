import json
import os
import sys
import tempfile
import unittest

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from answer_key import build_answer_key, format_table


class TestAnswerKey(unittest.TestCase):
    def test_build_answer_key_extracts_options_rich_text_and_media(self):
        payload = {
            "data": {
                "list_question": [
                    {
                        "id": 1,
                        "raw_content": "<p>Lan thích đọc sách. Mai cũng <strong>vậy</strong>.</p>",
                        "content_text": "Lan thích đọc sách. Mai cũng vậy.",
                        "file_audio": "",
                        "content_images": None,
                        "comment": "<p>Giải thích <b>ngắn</b>.</p>",
                        "answers": [
                            {"content": "thích đọc sách", "is_true": True, "raw_content": "<p>thích đọc sách</p>"},
                            {"content": "Lan", "is_true": False, "raw_content": "<p>Lan</p>"},
                        ],
                    },
                    {
                        "id": 2,
                        "raw_content": "<p>Listen and choose</p>",
                        "content_text": "Listen and choose",
                        "file_audio": "https://example.com/a.mp3",
                        "content_images": ["https://example.com/img.png"],
                        "comment": "",
                        "answers": [
                            {"content": "city", "is_true": False, "raw_content": "<p>city</p>"},
                            {"content": "countryside", "is_true": True, "raw_content": "<p>countryside</p>"},
                        ],
                    },
                ]
            }
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
            json.dump(payload, tf, ensure_ascii=False)
            tmp_path = tf.name

        try:
            rows = build_answer_key(tmp_path)
            self.assertEqual(len(rows), 2)

            q1 = rows[0]
            self.assertEqual(q1["correct_letters"], ["A"])
            self.assertIn("**vậy**", q1["question_rich"])
            self.assertEqual(len(q1["options"]), 2)
            self.assertTrue(q1["options"][0]["is_true"])
            self.assertEqual(q1["explanation"], "Giải thích ngắn.")

            q2 = rows[1]
            self.assertEqual(q2["correct_letters"], ["B"])
            self.assertTrue(q2["has_audio"])
            self.assertTrue(q2["has_image"])
            self.assertEqual(q2["question_audio"]["url"], "https://example.com/a.mp3")
            self.assertEqual(q2["question_images"][0]["url"], "https://example.com/img.png")

            table = format_table(rows)
            self.assertIn("**Tổng hợp:** 1 A, 2 B", table)
            self.assertIn("câu nghe audio, có hình", table)
        finally:
            os.unlink(tmp_path)


if __name__ == "__main__":
    unittest.main()
