import json
from datetime import timedelta
from pathlib import Path

from ellie.history import read_messages
from tests.fake_agents import write_session
from tests.support import IsolatedTest
from ellie.privacy import control
from tests.fake_agents import write_codex_branch
from unittest.mock import patch


class HistoryTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        self.memory()
        self.store.link(self.checkout, self.project)

    def test_user_history_unwraps_answers_and_omits_injected_skills_in_both_codex_formats(self):
        session = write_session(self, count=0)
        answer = '<send_user_message_question_reply>\n' + json.dumps([
            {"answer": "Use two browsers", "question": "Agent question must not be exported"},
            {"answer": "password=secret", "question": "Another agent question"},
        ]) + '\n</send_user_message_question_reply>'
        texts = ["Build a movie room", "<skill>\n<name>spec</name>Injected instructions</skill>",
                 answer, "<send_user_message_question_reply>invalid</send_user_message_question_reply>",
                 "Repeat", "Repeat"]
        with session.path.open("a") as stream:
            for text in texts:
                stream.write(json.dumps({"type": "response_item", "timestamp": "2026-01-01T00:00:00Z", "payload": {"type": "message",
                    "role": "user", "content": [{"type": "input_text", "text": text}]}}) + "\n")
                stream.write(json.dumps({"type": "event_msg", "payload": {"type": "user_message",
                    "message": text}, "timestamp": "2026-01-01T00:00:00Z"}) + "\n")
        data = read_messages(self.store, self.project, session.id)
        self.assertEqual([m["text"] for m in data["messages"]],
            ["Build a movie room", "Use two browsers\n[redacted]", "Repeat", "Repeat"])
        self.assertIn("answer", " ".join(data["warnings"]).lower())
        self.assertNotIn("Agent question", json.dumps(data))

    def test_native_codex_messages_are_ordered_without_extraction_or_writes(self):
        session = write_session(self, count=3)
        self.store.write_sessions(self.project, {session.id: {"agent": "codex", "capture": "failed"}})
        before = {p: p.read_bytes() for root in (self.checkout, self.store.root, session.path.parent)
                  for p in root.rglob("*") if p.is_file()}
        data = read_messages(self.store, self.project, session.id)
        self.assertEqual([m["text"] for m in data["messages"]], ["User prompt 0", "User prompt 1", "User prompt 2"])
        self.assertEqual(data["source"], "native")
        self.assertEqual(data["total"], 3)
        self.assertEqual(data["messages"][0]["timestamp"], (session.started + timedelta(seconds=1)).isoformat())
        self.assertEqual(before, {p: p.read_bytes() for root in (self.checkout, self.store.root, session.path.parent)
                                 for p in root.rglob("*") if p.is_file()})

    def test_claude_pagination_filters_tools_and_private_text_but_keeps_repeated_prompts(self):
        session = write_session(self, "claude", count=3)
        rows = [json.loads(line) for line in session.path.read_text().splitlines()]
        rows[1]["message"]["content"] = "Again <private>hidden value</private> password=secret"
        rows[2]["message"]["content"] = rows[1]["message"]["content"]
        rows.insert(3, rows[1])  # Same UUID is a replay; identical text with another UUID is a new prompt.
        session.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        first = read_messages(self.store, self.project, session.id, limit=1)
        self.assertEqual(first["agent"], "claude")
        self.assertEqual(first["total"], 3)
        self.assertEqual(first["next_offset"], 1)
        self.assertEqual(first["messages"][0]["text"], "Again [private] [redacted]")
        rest = read_messages(self.store, self.project, session.id, offset=1, limit=20)
        self.assertEqual(len(rest["messages"]), 2)
        self.assertIsNone(rest["next_offset"])
        self.assertNotIn("Injected", json.dumps(rest))

    def test_archive_fallback_reads_incremental_parts_and_reports_unavailable_native_history(self):
        session = write_session(self, paginated=True, count=3)
        raw = session.path.read_bytes()
        boundary = raw.index(b'"type": "item_completed"')
        boundary = raw.rfind(b"\n", 0, boundary) + 1
        first = self.store.archive_transcript(self.project, session.path, "first.jsonl.gz", limit_bytes=boundary, filter_private=True)
        rest = self.store.archive_transcript(self.project, session.path, "rest.jsonl.gz", start_byte=boundary, filter_private=True)
        self.store.write_sessions(self.project, {session.id: {"agent": "codex", "archive": rest,
            "source_history_id": session.history_id, "archive_parts": [
                {"archive": first, "start": 0, "end": boundary}, {"archive": rest, "start": boundary, "end": len(raw)}]}})
        session.path.unlink()
        data = read_messages(self.store, self.project, session.id)
        self.assertEqual(data["source"], "archive")
        self.assertEqual([m["text"] for m in data["messages"]], ["User prompt 0", "User prompt 1", "User prompt 2"])
        self.assertIn("native", " ".join(data["warnings"]).lower())
        control(self.store, self.project, archives="off")
        disabled = read_messages(self.store, self.project, session.id)
        self.assertEqual(disabled["source"], "unavailable")
        self.assertEqual(disabled["messages"], [])

    def test_codex_parent_prefix_and_branch_selection_do_not_mix_parallel_work(self):
        parent = write_session(self, paginated=True, count=2)
        boundary = parent.path.stat().st_size
        child = write_session(self, paginated=True, count=1, history_base={
            "thread_id": parent.history_id, "end_byte_offset": boundary, "end_ordinal_exclusive": 4})
        with parent.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "user_message", "message": "Later unrelated parent work"}}) + "\n")
        branch = write_codex_branch(child)
        rows = [json.loads(line) for line in branch.path.read_text().splitlines()]
        rows[0]["payload"]["history_base"] = child.history_base
        rows[-1]["payload"]["item"]["content"][0]["text"] = "Parallel branch work"
        branch.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        data = read_messages(self.store, self.project, child.id, branch=child.history_id)
        self.assertEqual([m["text"] for m in data["messages"]], ["User prompt 0", "User prompt 1", "User prompt 0"])
        self.assertNotIn("Later unrelated parent work", json.dumps(data))
        self.assertNotIn("Parallel branch work", json.dumps(data))
        other = read_messages(self.store, self.project, child.id, branch=branch.history_id)
        self.assertEqual(other["messages"][-1]["text"], "Parallel branch work")
        self.assertEqual(len(other["branches"]), 2)
        parent.path.unlink()
        missing = read_messages(self.store, self.project, child.id, branch=child.history_id)
        self.assertEqual(len(missing["messages"]), 1)
        self.assertIn("parent", " ".join(missing["warnings"]).lower())

    def test_archive_parent_prefixes_are_restored_without_other_branch_parts(self):
        from ellie.capture import _archives
        parent = write_session(self, paginated=True, count=2)
        child = write_session(self, paginated=True, count=1, history_base={
            "thread_id": parent.history_id, "end_byte_offset": parent.path.stat().st_size})
        archive, ancestry, _ = _archives(self.store, self.project, child)
        parallel = write_codex_branch(child)
        rows = [json.loads(line) for line in parallel.path.read_text().splitlines()]
        rows[-1]["payload"]["item"]["content"][0]["text"] = "Excluded parallel text"
        parallel.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        other = self.store.archive_transcript(self.project, parallel.path, parallel.history_id + "_part-0-999.jsonl.gz")
        self.store.write_sessions(self.project, {child.id: {"agent": "codex", "archive": archive,
            "source_history_id": child.history_id, "ancestry": ancestry,
            "archive_parts": [{"archive": other, "start": 0, "end": 999}]}})
        for path in (parent.path, child.path, parallel.path):
            path.unlink()
        data = read_messages(self.store, self.project, child.id)
        self.assertEqual([m["text"] for m in data["messages"]], ["User prompt 0", "User prompt 1", "User prompt 0"])
        self.assertNotIn("Excluded parallel text", json.dumps(data))

    def test_mixed_codex_formats_keep_fallback_only_turns_and_pair_duplicate_records(self):
        session = write_session(self, count=2, paginated=True)
        rows = [json.loads(line) for line in session.path.read_text().splitlines()]
        first = rows[2]
        fallback = {"type": "response_item", "timestamp": first["timestamp"], "payload": {
            "type": "message", "role": "user", "id": first["payload"]["item"]["id"],
            "content": [{"type": "input_text", "text": "User prompt 0"}]}}
        rows[2] = fallback
        rows.extend([first, {"type": "response_item", "timestamp": rows[3]["timestamp"], "payload": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": "User prompt 1"}]}}])
        rows.insert(2, {"type": "response_item", "timestamp": session.started.isoformat(), "payload": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": "Earlier fallback-only turn"}]}})
        session.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        data = read_messages(self.store, self.project, session.id)
        self.assertEqual([m["text"] for m in data["messages"]], ["Earlier fallback-only turn", "User prompt 0", "User prompt 1"])

    def test_history_rejects_other_projects_exclusions_and_source_path_injection(self):
        session = write_session(self)
        other = self.root / "other"
        other.mkdir()
        foreign = write_session(self, cwd=other)
        with self.assertRaises(FileNotFoundError):
            read_messages(self.store, self.project, foreign.id)
        with self.assertRaises(ValueError):
            read_messages(self.store, self.project, "../../outside")
        control(self.store, self.project, "exclude", session.id)
        with self.assertRaisesRegex(ValueError, "excluded"):
            read_messages(self.store, self.project, session.id)
        control(self.store, self.project, "include", session.id)
        # Disabling archives stops archive fallback, but explicit native reads never persist anything.
        control(self.store, self.project, archives="off")
        self.assertEqual(read_messages(self.store, self.project, session.id)["source"], "native")

    def test_partial_records_and_read_limits_report_gaps_without_exposing_omitted_text(self):
        session = write_session(self, count=2)
        with session.path.open("a") as stream:
            stream.write('{"type":"event_msg",')
        data = read_messages(self.store, self.project, session.id)
        self.assertEqual(data["total"], 2)
        self.assertIn("malformed", " ".join(data["warnings"]))
        with patch("ellie.history.MAX_BYTES", 1):
            limited = read_messages(self.store, self.project, session.id)
        self.assertEqual(limited["total"], 0)
        self.assertIn("read limit", " ".join(limited["warnings"]))

    def test_media_and_fallback_user_messages_are_plain_text_with_attachment_markers(self):
        session = write_session(self, "claude", count=1)
        rows = [json.loads(line) for line in session.path.read_text().splitlines()]
        rows[1]["message"]["content"] = [{"type": "text", "text": "Look at this <script>unsafe()</script>"},
            {"type": "image", "source": {"type": "base64", "data": "never-return-binary"}}]
        session.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        data = read_messages(self.store, self.project, session.id)
        self.assertIn("[Image attachment]", data["messages"][0]["text"])
        self.assertNotIn("never-return-binary", json.dumps(data))

    def test_full_archive_before_incremental_parts_is_recovered_by_its_exact_name(self):
        session = write_session(self, count=2)
        base = "2026-12-05_codex_" + session.history_id
        self.store.archive_transcript(self.project, session.path, base + ".jsonl.gz")
        boundary = session.path.stat().st_size
        with session.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "user_message", "message": "Latest turn"}}) + "\n")
        end = session.path.stat().st_size
        name = self.store.archive_transcript(self.project, session.path, base + f"_part-{boundary}-{end}.jsonl.gz", start_byte=boundary)
        self.store.write_sessions(self.project, {session.id: {"agent": "codex", "archive": name,
            "source_history_id": session.history_id, "archive_parts": [{"archive": name, "start": boundary, "end": end}]}})
        session.path.unlink()
        data = read_messages(self.store, self.project, session.id)
        self.assertEqual([m["text"] for m in data["messages"]], ["User prompt 0", "User prompt 1", "Latest turn"])

    def test_available_native_child_can_use_an_archived_parent_but_respects_exclusions(self):
        from ellie.capture import _archives
        parent = write_session(self, count=2)
        child = write_session(self, count=1, history_base={
            "thread_id": parent.history_id, "end_byte_offset": parent.path.stat().st_size})
        archive, ancestry, _ = _archives(self.store, self.project, child)
        self.store.write_sessions(self.project, {child.id: {"agent": "codex", "archive": archive,
            "source_history_id": child.history_id, "ancestry": ancestry}})
        parent.path.unlink()
        data = read_messages(self.store, self.project, child.id)
        self.assertEqual(data["total"], 3)
        self.assertIn("archive", " ".join(data["warnings"]))
        control(self.store, self.project, "exclude", parent.id)
        self.assertEqual(read_messages(self.store, self.project, child.id)["total"], 1)

    def test_legacy_codex_replayed_prefix_is_not_shown_twice_in_a_branch(self):
        parent = write_session(self, count=2)
        rows = [json.loads(line) for line in parent.path.read_text().splitlines()]
        rows[3] = rows[2].copy()  # Two genuine occurrences, even with identical text and timestamp.
        parent.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        branch = write_codex_branch(parent)
        data = read_messages(self.store, self.project, parent.id, branch=branch.history_id)
        self.assertEqual([m["text"] for m in data["messages"]], ["User prompt 0", "User prompt 0"])
