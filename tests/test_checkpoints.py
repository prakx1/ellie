import json

from ellie.checkpoints import read_checkpoint
from tests.support import IsolatedTest


class CheckpointTests(IsolatedTest):
    def test_fragments_preserve_all_projected_text_and_redact_before_splitting(self):
        text = '🐘 café "quoted" \\ line\n' * 120
        original = {"text": text + "<private>hidden across pieces</private> password='secret' tail"}
        expected = {"text": text + "[private] [redacted] tail"}
        path = self.root / "large.jsonl"
        raw = (json.dumps(original, ensure_ascii=False) + "\n").encode()
        path.write_bytes(raw)
        cursor, fragment, pieces = 0, None, []
        for i in range(100):
            budget = 600 if i == 0 else 900
            chunk = read_checkpoint(path, cursor, fragment=fragment, max_bytes=budget)
            self.assertLessEqual(len(chunk.text.encode()), budget)
            value = json.loads(chunk.text)
            self.assertEqual(value["type"], "ellie_record_fragment")
            self.assertEqual(value["text_start"], sum(map(len, pieces)))
            pieces.append(value["text"])
            cursor, fragment = chunk.end, chunk.fragment
            if fragment is None:
                self.assertTrue(value["final"])
                break
            self.assertEqual(cursor, 0, "Raw cursor passed an unfinished record")
            self.assertFalse(value["final"])
        self.assertGreater(len(pieces), 1)
        self.assertIsNone(fragment)
        self.assertEqual(cursor, len(raw))
        self.assertEqual(json.loads("".join(pieces)), expected)
        self.assertNotIn("hidden", "".join(pieces))
        self.assertNotIn("secret", "".join(pieces))
        self.assertEqual(path.read_bytes(), raw)

    def test_changed_source_invalid_cursor_and_incomplete_tail_cannot_skip_content(self):
        path = self.root / "source.jsonl"
        raw = (json.dumps({"text": "Original data " * 100}) + "\n").encode()
        path.write_bytes(raw)
        first = read_checkpoint(path, max_bytes=600)
        self.assertIsNotNone(first.fragment)
        path.write_bytes(raw.replace(b"Original", b"Modified"))
        with self.assertRaisesRegex(ValueError, "changed"):
            read_checkpoint(path, first.end, fragment=first.fragment, max_bytes=600)
        path.write_bytes(raw)
        for invalid in ({**first.fragment, "text_offset": -1},
                        {**first.fragment, "projection_sha256": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "invalid"):
                read_checkpoint(path, first.end, fragment=invalid, max_bytes=600)
        with self.assertRaisesRegex(ValueError, "boundary"):
            read_checkpoint(path, 2, max_bytes=600)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            read_checkpoint(path, upto=len(raw) - 5, max_bytes=600)
        with self.assertRaisesRegex(ValueError, "too small"):
            read_checkpoint(path, max_bytes=20)
