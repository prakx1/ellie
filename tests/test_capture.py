from copy import deepcopy
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
from unittest.mock import patch

from ellie.capture import captured, match_session, plan_jobs, process_job, start_background, uncaptured_status
from ellie.extract import SCHEMA
from ellie.service import MemoryService
from tests.fake_agents import empty_extraction, install_fakes, write_codex_branch, write_session
from tests.support import IsolatedTest


class CaptureTests(IsolatedTest):
    def test_capture_wait_drains_an_oversized_pending_record(self):
        session = write_session(self)
        with session.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "agent_message",
                "message": "x" * 1_200_000 + " END_WAIT_RECORD"}}) + "\n")
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(session.path)}))
        self.assertEqual(process_job(self.store, run)["capture"], "done")
        def legacy_failure(records):
            record = records[session.id]
            record.pop("source_fragment", None)
            record["source_checkpoints"][session.history_id].pop("fragment", None)
            record["source_checkpoints"][session.history_id].pop("archive", None)
            record.update({"capture": "failed", "error": "one transcript record exceeds the automatic checkpoint limit"})
        self.store.update_sessions(self.project, legacy_failure)
        self.store.update_pending(run, lambda job: job.update({"capture": "failed"}))
        self.cli("capture", "--wait", "--session", session.id)
        self.assertFalse(self.store.read_pending(run), "--wait returned with unfinished transcript pieces")
        self.assertTrue(captured(session, self.store.read_sessions(self.project)))
        self.assertIn("END_WAIT_RECORD", self.calls()[-1]["prompt"])

    def test_failed_fragment_retries_from_the_last_committed_piece_in_a_new_worker(self):
        session = write_session(self)
        with session.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "agent_message",
                "message": "BEGIN_RETRY_RECORD " + "x" * 1_200_000 + " END_RETRY_RECORD"}}) + "\n")
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(session.path)}))
        self.assertEqual(process_job(self.store, run)["capture"], "done")
        self.assertEqual(process_job(self.store, run)["capture"], "done")
        saved = deepcopy(self.store.read_sessions(self.project)[session.id]["source_checkpoints"][session.history_id])
        self.assertIsNotNone(saved["fragment"])
        self.assertNotIn("BEGIN_RETRY_RECORD", json.dumps(saved))
        with patch.dict(os.environ, {"FAKE_MODE": "invalid"}):
            failed = process_job(self.store, run)
        self.assertEqual(failed["capture"], "failed", failed)
        self.assertEqual(self.store.read_sessions(self.project)[session.id]["source_checkpoints"][session.history_id], saved)
        expected_start = saved["fragment"]["text_offset"]
        with session.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "agent_message", "message": "APPENDED_DURING_RETRY"}}) + "\n")
        worker = subprocess.run([sys.executable, "-m", "ellie", "_capture", run], cwd=self.root,
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(worker.returncode, 0, worker.stderr)
        self.assertFalse(self.store.read_pending(run))
        record = self.store.read_sessions(self.project)[session.id]
        self.assertIsNone(record["source_checkpoints"][session.history_id]["fragment"])
        self.assertEqual(record["source_version"], session.version)
        from ellie.extract import TRANSCRIPT_INTRO
        resumed = [call for call in self.calls() if '"type": "ellie_record_fragment"' in call["prompt"]][-1]
        transcript = resumed["prompt"].split(TRANSCRIPT_INTRO)[1].split("\n", 1)[1]
        self.assertEqual(json.loads(transcript)["text_start"], expected_start)
        self.assertIn("APPENDED_DURING_RETRY", self.calls()[-1]["prompt"])

    def test_partial_record_progress_is_separate_for_physical_codex_branches(self):
        parent = write_session(self)
        with parent.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "agent_message", "message": "A" * 1_200_000}}) + "\n")
        child = write_codex_branch(parent)
        child.path.write_bytes(child.path.read_bytes().replace(b"A" * 100, b"B" * 100))
        self.save_payload()
        jobs = []
        saved = []
        for session in (parent, child):
            run = self.job(session)
            jobs.append(run)
            self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(session.path)}))
            for _ in range(2):
                result = process_job(self.store, run)
                self.assertEqual(result["capture"], "done", result)
            checkpoint = self.store.read_sessions(self.project)[session.id]["source_checkpoints"][session.history_id]
            self.assertIsNotNone(checkpoint["fragment"])
            saved.append(deepcopy(checkpoint))
        self.assertNotEqual(saved[0]["fragment"]["source_sha256"], saved[1]["fragment"]["source_sha256"])
        for i, (session, run) in enumerate(zip((parent, child), jobs)):
            result = process_job(self.store, run)
            self.assertEqual(result["capture"], "done", result)
            self.assertFalse(self.store.read_pending(run))
            from ellie.extract import TRANSCRIPT_INTRO
            piece = json.loads(self.calls()[-1]["prompt"].split(TRANSCRIPT_INTRO)[1].split("\n", 1)[1])
            self.assertEqual(piece["text_start"], saved[i]["fragment"]["text_offset"])
            self.assertEqual(piece["record_sha256"], saved[i]["fragment"]["source_sha256"])
        self.assertTrue(captured(parent, self.store.read_sessions(self.project)))
        self.assertTrue(captured(child, self.store.read_sessions(self.project)))

    def test_pausing_or_excluding_between_fragments_keeps_progress_and_stops_model_calls(self):
        from ellie.privacy import control
        from ellie.capture import drain_job
        session = write_session(self)
        with session.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "agent_message", "message": "x" * 1_200_000}}) + "\n")
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(session.path)}))
        for _ in range(2):
            self.assertEqual(process_job(self.store, run)["capture"], "done")
        saved = deepcopy(self.store.read_sessions(self.project)[session.id]["source_checkpoints"][session.history_id])
        calls = len(self.calls())
        for stop, resume in (("pause", "resume"), ("exclude", "include")):
            control(self.store, self.project, stop, session.id)
            self.assertEqual(process_job(self.store, run)["capture"], "paused")
            self.assertEqual(len(self.calls()), calls)
            self.assertEqual(self.store.read_sessions(self.project)[session.id]["source_checkpoints"][session.history_id], saved)
            control(self.store, self.project, resume, session.id)
        self.assertEqual(drain_job(self.store, run)["capture"], "done")
        self.assertFalse(self.store.read_pending(run))

    def test_record_changed_during_extraction_does_not_commit_the_final_fragment(self):
        session = write_session(self)
        with session.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "agent_message", "message": "x" * 1_200_000}}) + "\n")
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(session.path)}))
        for _ in range(2):
            self.assertEqual(process_job(self.store, run)["capture"], "done")
        saved = deepcopy(self.store.read_sessions(self.project)[session.id]["source_checkpoints"][session.history_id])
        self.payload["notes"] = [{"text": "Must not merge changed source", "memory": None}]
        self.save_payload()
        started, release = self.root / "started", self.root / "release"
        env = {**os.environ, "FAKE_STARTED": str(started), "FAKE_RELEASE": str(release)}
        code = "import json,sys;from ellie.capture import process_job;from ellie.store import FileStore;print(json.dumps(process_job(FileStore(),sys.argv[1])))"
        worker = subprocess.Popen([sys.executable, "-c", code, run], cwd=self.root, env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 10
            while not started.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(started.exists())
            session.path.write_bytes(session.path.read_bytes().replace(b"x" * 100, b"y" * 100))
            release.touch()
            out, err = worker.communicate(timeout=15)
            self.assertEqual(worker.returncode, 0, err)
            self.assertIn("changed during extraction", json.loads(out)["error"])
            self.assertEqual(self.store.read_sessions(self.project)[session.id]["source_checkpoints"][session.history_id], saved)
            self.assertNotIn("Must not merge changed source", self.store.read_memory(self.project, "work").render())
        finally:
            if worker.poll() is None:
                worker.kill()
                worker.communicate()

    def test_oversized_text_record_does_not_stall_automatic_capture(self):
        for agent in ("codex", "claude"):
            with self.subTest(agent=agent):
                session = write_session(self, agent)
                large = "BEGIN_LARGE_RECORD " + "ordinary text 🐘 " * 70_000 + " END_LARGE_RECORD"
                def row(text):
                    if agent == "codex":
                        return {"type": "event_msg", "payload": {"type": "agent_message", "message": text}}
                    return {"type": "assistant", "sessionId": session.id, "message": {"role": "assistant", "content": text}}
                with session.path.open("a") as stream:
                    stream.write(json.dumps(row(large), ensure_ascii=False) + "\n")
                    stream.write(json.dumps(row("AFTER_LARGE_RECORD")) + "\n")
                original = session.path.read_bytes()
                self.save_payload()
                run = self.job(session)
                self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(session.path)}))
                start = len(self.calls())
                with patch.dict(os.environ, {"FAKE_MAX_INPUT": "1048576"}):
                    for _ in range(10):
                        result = process_job(self.store, run)
                        self.assertEqual(result["capture"], "done", result)
                        if not self.store.read_pending(run):
                            break
                self.assertFalse(self.store.read_pending(run), "Oversized record never finished")
                record = self.store.read_sessions(self.project)[session.id]
                self.assertEqual(record["source_checkpoints"][session.history_id]["version"], session.version)
                calls = self.calls()[start:]
                self.assertGreater(len(calls), 2)
                self.assertTrue(all(len(call["prompt"].encode()) <= 1_048_576 for call in calls))
                combined = "\n".join(call["prompt"] for call in calls)
                for marker in ("BEGIN_LARGE_RECORD", "END_LARGE_RECORD", "AFTER_LARGE_RECORD"):
                    self.assertIn(marker, combined)
                parts = sorted(record["archive_parts"], key=lambda part: part["start"])
                archived = b"".join(gzip.decompress(self.store.path("projects", self.project, "sessions", part["archive"]).read_bytes()) for part in parts)
                self.assertEqual(archived, original)
                self.assertEqual(session.path.read_bytes(), original)

    def test_capture_cannot_resolve_an_unselected_question_in_a_bound_memory(self):
        for agent in ("codex", "claude"):
            with self.subTest(agent=agent):
                session = write_session(self, agent)
                question = self.store.add_item(self.project, "work", "Q", "Unselected historical question", {"status": "open"}, session="past-chat")
                self.payload = empty_extraction()
                self.payload["notes"] = [{"text": "A valid new note before the forbidden reference", "memory": None}]
                self.payload["resolved_questions"] = [{"id": question, "answer": "Unauthorized answer"}]
                self.save_payload()
                run = self.job(session)
                self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": []}))
                before = {self.store.memory_path(self.project, memory.name): memory.to_bytes() for memory in self.store.iter_memories(self.project)}
                count = len(self.calls())
                result = process_job(self.store, run)
                self.assertEqual(result["capture"], "failed", result)
                self.assertIn("selected", result["error"])
                self.assertEqual(len(self.calls()) - count, 2)
                self.assertTrue(self.store.read_pending(run))
                self.assertEqual(self.store.get_item(self.project, question)[1].fields["status"], "open")
                self.assertTrue(all(path.read_bytes() == content for path, content in before.items()))
                self.assertTrue(all("Unselected historical question" not in call["prompt"] for call in self.calls()[count:]))

    def test_capture_cannot_supersede_an_unselected_shared_decision(self):
        session = write_session(self)
        old = self.store.add_item(self.project, "project", "D", "Unselected shared choice", {"status": "active", "chosen": "Old", "why": "Keep"}, session="other-chat")
        self.full_payload()
        self.payload["decisions"][0]["supersedes"] = [old]
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": []}))
        before = {self.store.memory_path(self.project, m.name): m.to_bytes() for m in self.store.iter_memories(self.project)}
        result = process_job(self.store, run)
        self.assertEqual(result["capture"], "failed", result)
        self.assertIn("selected", result["error"])
        self.assertTrue(all(path.read_bytes() == content for path, content in before.items()))

    def test_selected_and_current_conversation_references_can_be_updated(self):
        for historical in (True, False):
            with self.subTest(historical=historical):
                session = write_session(self)
                source = "chosen-chat" if historical else session.id
                old = self.store.add_item(self.project, "work", "D", "Original " + session.id, {"status": "active", "chosen": "Old", "why": "Earlier"}, session=source)
                question = self.store.add_item(self.project, "work", "Q", "Question " + session.id, {"status": "open"}, session=source)
                self.payload = empty_extraction()
                self.payload["decisions"] = [{"title": "Replacement " + session.id, "options": ["Old", "New"], "chosen": "New", "tradeoff": "Change", "why": "Current evidence", "supersedes": [old], "refs": [], "memory": None}]
                self.payload["resolved_questions"] = [{"id": question, "answer": "Verified"}]
                self.save_payload()
                run = self.job(session)
                self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": [source] if historical else []}))
                result = process_job(self.store, run)
                self.assertEqual(result["capture"], "done", result)
                self.assertTrue(self.store.get_item(self.project, old)[1].fields["status"].startswith("superseded by D"))
                self.assertEqual(self.store.get_item(self.project, question)[1].fields["answer"], "Verified")

    def test_selected_references_in_readonly_workstreams_cannot_be_mutated(self):
        self.store.create_memory(self.project, "other-work")
        for kind in ("D", "Q"):
            with self.subTest(kind=kind):
                session = write_session(self)
                fields = {"status": "active", "chosen": "Original", "why": "Earlier evidence"} if kind == "D" else {"status": "open"}
                old = self.store.add_item(self.project, "other-work", kind, "Read-only " + kind, fields, session="chosen-chat")
                self.payload = empty_extraction()
                self.payload["notes"] = [{"text": "Otherwise valid", "memory": None}]
                if kind == "D":
                    self.payload["decisions"] = [{"title": "Replacement choice", "options": [], "chosen": "New", "tradeoff": "Change", "why": "New evidence", "supersedes": [old], "refs": [], "memory": None}]
                else:
                    self.payload["resolved_questions"] = [{"id": old, "answer": "Unauthorized"}]
                self.save_payload()
                run = self.job(session)
                self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": ["chosen-chat"]}))
                before = {self.store.memory_path(self.project, m.name): m.to_bytes() for m in self.store.iter_memories(self.project)}
                result = process_job(self.store, run)
                self.assertEqual(result["capture"], "failed", result)
                self.assertIn("bound workstreams", result["error"])
                self.assertTrue(all(path.read_bytes() == content for path, content in before.items()))

    def test_direct_merge_preflights_all_references_before_creating_a_memory(self):
        from ellie.capture import merge
        session = write_session(self)
        old = self.store.add_item(self.project, "work", "Q", "Other chat question", {"status": "open"}, session="other-chat")
        self.payload = empty_extraction()
        self.payload["target_memory"] = {"existing": None, "new_name": "fresh", "new_description": "New work"}
        self.payload["notes"] = [{"text": "Valid note", "memory": None}]
        self.payload["resolved_questions"] = [{"id": old, "answer": "Forbidden"}]
        before = {p: p.read_bytes() for p in self.store.root.rglob("*") if p.is_file()}
        with self.assertRaisesRegex(ValueError, "selected"):
            merge(self.store, self.project, session, {"memories": [], "bound_memories": ["fresh"], "context_conversations": []}, self.payload)
        self.assertEqual(before, {p: p.read_bytes() for p in self.store.root.rglob("*") if p.is_file()})

    def test_stale_job_selection_is_narrowed_before_building_model_context(self):
        session = write_session(self)
        self.store.add_item(self.project, "work", "Q", "Excluded old context must not be sent", {"status": "open"}, session="old-chat")
        self.store.update_sessions(self.project, lambda records: records.update({session.id: {
            "bound_memories": ["work"], "context_conversations": []}}))
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": ["old-chat"]}))
        result = process_job(self.store, run)
        self.assertEqual(result["capture"], "done", result)
        self.assertNotIn("Excluded old context must not be sent", self.calls()[0]["prompt"])

    def test_scope_error_retry_accepts_corrected_output_without_partial_writes(self):
        session = write_session(self)
        old = self.store.add_item(self.project, "work", "Q", "Unselected private history", {"status": "open"}, session="other-chat")
        bad = empty_extraction()
        bad["notes"] = [{"text": "Forbidden batch note", "memory": None}]
        bad["resolved_questions"] = [{"id": old, "answer": "Unauthorized"}]
        corrected = empty_extraction()
        corrected["notes"] = [{"text": "Corrected allowed note", "memory": None}]
        sequence = self.root / "responses.json"
        sequence.write_text(json.dumps([bad, corrected]))
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": []}))
        with patch.dict(os.environ, {"FAKE_RESPONSE_SEQUENCE": str(sequence)}):
            result = process_job(self.store, run)
        self.assertEqual(result["capture"], "done", result)
        self.assertEqual(len(self.calls()), 2)
        work = self.store.read_memory(self.project, "work").render()
        self.assertIn("Corrected allowed note", work)
        self.assertNotIn("Forbidden batch note", work)
        self.assertEqual(self.store.get_item(self.project, old)[1].fields["status"], "open")
        self.assertTrue(all("Unselected private history" not in call["prompt"] for call in self.calls()))

    def test_merge_does_not_widen_the_model_authorization_when_the_job_changes(self):
        from ellie.capture import merge
        session = write_session(self)
        old = self.store.add_item(self.project, "work", "Q", "Newly selected question", {"status": "open"}, session="other-chat")
        self.payload["resolved_questions"] = [{"id": old, "answer": "Was not authorized for this extraction"}]
        original = {"bound_memories": ["work"], "context_conversations": []}
        job = {"memories": ["work"], "bound_memories": ["work"], "context_conversations": ["other-chat"]}
        before = {p: p.read_bytes() for p in self.store.root.rglob("*") if p.is_file()}
        with self.assertRaisesRegex(ValueError, "selected"):
            merge(self.store, self.project, session, job, self.payload, authorization=original)
        self.assertEqual(before, {p: p.read_bytes() for p in self.store.root.rglob("*") if p.is_file()})

    def test_binding_narrowed_while_model_runs_aborts_without_retrying_stale_context(self):
        self.store.create_memory(self.project, "other-work")
        for agent, restriction in (("codex", "context_conversations"), ("claude", "bound_memories")):
            with self.subTest(agent=agent, restriction=restriction):
                session = write_session(self, agent)
                old = self.store.add_item(self.project, "work", "Q", "Selected question " + session.id, {"status": "open"}, session="chosen-chat")
                self.store.update_sessions(self.project, lambda records: records.update({session.id: {
                    "bound_memories": ["work"], "context_conversations": ["chosen-chat"]}}))
                self.payload = empty_extraction()
                self.payload["resolved_questions"] = [{"id": old, "answer": "Must not apply after narrowing"}]
                self.save_payload()
                run = self.job(session)
                self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": ["chosen-chat"]}))
                started, release = self.root / (agent + "-started"), self.root / (agent + "-release")
                environment = {**os.environ, "FAKE_STARTED": str(started), "FAKE_RELEASE": str(release)}
                command = "import json,sys; from ellie.store import FileStore; from ellie.capture import process_job; print(json.dumps(process_job(FileStore(),sys.argv[1])))"
                count = len(self.calls())
                before = {self.store.memory_path(self.project, m.name): m.to_bytes() for m in self.store.iter_memories(self.project)}
                worker = subprocess.Popen([sys.executable, "-c", command, run], cwd=self.root, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                try:
                    deadline = time.monotonic() + 10
                    while not started.exists() and time.monotonic() < deadline:
                        time.sleep(0.02)
                    self.assertTrue(started.exists(), "Fake model never reached its response gate")
                    self.store.update_sessions(self.project, lambda records: records[session.id].update({restriction: []}))
                finally:
                    release.touch()
                    out, err = worker.communicate(timeout=20)
                self.assertEqual(worker.returncode, 0, err)
                result = json.loads(out)
                self.assertEqual(result["capture"], "failed", result)
                self.assertIn("binding changed", result["error"])
                self.assertEqual(len(self.calls()) - count, 1)
                self.assertTrue(self.store.read_pending(run))
                self.assertTrue(all(path.read_bytes() == content for path, content in before.items()))

    def test_merge_rechecks_live_binding_after_output_was_validated(self):
        from ellie.capture import merge
        from ellie.extract import validate_capture
        session = write_session(self)
        old = self.store.add_item(self.project, "work", "Q", "Originally allowed question", {"status": "open"}, session="chosen-chat")
        job = {"memories": ["work"], "bound_memories": ["work"], "context_conversations": ["chosen-chat"]}
        self.store.update_sessions(self.project, lambda records: records.update({session.id: dict(job)}))
        self.payload["resolved_questions"] = [{"id": old, "answer": "No longer allowed"}]
        authorization = {**job, "current_session": session.id}
        validate_capture(self.payload, self.store, self.project, ["work"], config=authorization)
        self.store.update_sessions(self.project, lambda records: records[session.id].update({"context_conversations": []}))
        before = {p: p.read_bytes() for p in self.store.root.rglob("*") if p.is_file()}
        with self.assertRaisesRegex(ValueError, "selected"):
            merge(self.store, self.project, session, job, self.payload, authorization=authorization)
        self.assertEqual(before, {p: p.read_bytes() for p in self.store.root.rglob("*") if p.is_file()})

    def test_duplicate_title_cannot_adopt_an_unselected_item_into_current_context(self):
        session = write_session(self)
        old = self.store.add_item(self.project, "work", "Q", "Common question title", {"status": "open"},
                                  session="other-chat", body="Unselected historical details")
        original = self.store.get_item(self.project, old)[1].raw
        self.payload["questions"] = [{"text": "Common question title", "memory": None}]
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": []}))
        result = process_job(self.store, run)
        self.assertEqual(result["capture"], "done", result)
        self.assertNotIn(old, result["items"])
        self.assertEqual(self.store.get_item(self.project, old)[1].raw, original)
        service = MemoryService(self.store)
        self.addCleanup(service.close)
        context = service.get(self.project, result["items"], conversations=[session.id])
        self.assertNotIn("Unselected historical details", json.dumps(context))

    def test_scoped_duplicate_items_remain_idempotent_within_a_batch_and_on_resume(self):
        session = write_session(self)
        old = self.store.add_item(self.project, "work", "Q", "Repeated question", {"status": "open"}, session="other-chat")
        self.payload["questions"] = [{"text": "Repeated question", "memory": None}] * 2
        self.save_payload()
        for resumed in (False, True):
            if resumed:
                with session.path.open("a") as stream:
                    stream.write(json.dumps({"type": "event_msg", "payload": {"type": "user_message", "message": "Resume work"}}) + "\n")
            run = self.job(session)
            self.store.update_pending(run, lambda job: job.update({"bound_memories": ["work"], "context_conversations": []}))
            result = process_job(self.store, run)
            self.assertEqual(result["capture"], "done", result)
            self.assertEqual(len(result["items"]), 1)
            self.assertNotIn(old, result["items"])
            self.assertEqual(len(self.store.read_memory(self.project, "work").items), 2)

    def test_checkpoint_reserves_space_for_context_instructions_and_schema_retry(self):
        session = write_session(self)
        self.store.update_memory(self.project, "work", lambda memory: memory.set_section("Current state", "context 🐘 " * 8000))
        with session.path.open("a") as stream:
            for label in ("First record ", "Second record "):
                stream.write(json.dumps({"type": "event_msg", "payload": {"type": "agent_message", "message": label + "z" * 500_000}}) + "\n")
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(session.path)}))
        with patch.dict(os.environ, {"FAKE_MAX_INPUT": "1048576", "FAKE_MODE": "invalid-then-valid"}):
            first = process_job(self.store, run)
            self.assertEqual(first["capture"], "done", first)
            self.assertTrue(first["more"])
            second = process_job(self.store, run)
            self.assertEqual(second["capture"], "done", second)
            self.assertFalse(second["more"])
        self.assertEqual(len(self.calls()), 3)
        self.assertTrue(all(len(call["prompt"].encode("utf-8")) <= 1_048_576 for call in self.calls()))
        self.assertIn("First record", self.calls()[0]["prompt"])
        self.assertIn("Second record", self.calls()[-1]["prompt"])
        record = self.store.read_sessions(self.project)[session.id]
        self.assertEqual(record["source_version"], session.version)

    def test_explicit_transcript_selects_one_branch_of_a_logical_session(self):
        parent = write_session(self)
        child = write_codex_branch(parent)
        job = {"agent": "codex", "session_id": parent.id, "transcript_path": str(child.path)}
        self.assertEqual(match_session(job, [parent, child]).path, child.path)

    def test_backfill_and_checkpoints_track_each_physical_branch(self):
        parent = write_session(self)
        child = write_codex_branch(parent)
        self.save_payload()
        jobs, errors = plan_jobs(self.store, self.project, session_id=parent.id)
        self.assertEqual(errors, [])
        self.assertEqual({job["transcript_path"] for job in jobs}, {str(parent.path), str(child.path)})
        for session in (parent, child):
            run = self.job(session)
            self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(session.path)}))
            self.assertEqual(process_job(self.store, run)["capture"], "done")
        registry = self.store.read_sessions(self.project)
        self.assertTrue(captured(parent, registry))
        self.assertTrue(captured(child, registry))
        with parent.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "user_message", "message": "New parent activity"}}) + "\n")
        run = self.job(parent)
        self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(parent.path)}))
        self.assertEqual(process_job(self.store, run)["capture"], "done")
        self.assertIn("New parent activity", self.calls()[-1]["prompt"])
        self.assertNotIn("User prompt 0", self.calls()[-1]["prompt"])

    def test_incremental_cursor_does_not_follow_a_different_branch_or_unknown_source(self):
        parent = write_session(self)
        child = write_codex_branch(parent, padding=3000)
        self.save_payload()
        for identity, offset in ((parent.history_id, parent.version[1]), (None, 123), (child.history_id, 123)):
            with self.subTest(identity=identity):
                self.store.update_sessions(self.project, lambda data: data.update({child.id: {
                    "capture": "done", "source_version": [child.version[0], offset], "source_history_id": identity}}))
                run = self.job(child)
                self.store.update_pending(run, lambda job: job.update({"incremental": True, "transcript_path": str(child.path)}))
                result = process_job(self.store, run)
                self.assertEqual(result["capture"], "done", result)
                self.assertIn("new activity from source byte 0.", self.calls()[-1]["prompt"])
                record = self.store.read_sessions(self.project)[child.id]
                self.assertEqual(record["source_history_id"], child.history_id)
                self.assertEqual(record["source_version"], child.version)
        self.assertFalse(captured(child, {child.id: {"capture": "done", "source_version": child.version,
                                                   "source_history_id": parent.history_id}}))

    def test_branches_sharing_a_logical_session_have_distinct_valid_ancestry(self):
        parent = write_session(self)
        middle = write_codex_branch(parent)
        child = write_codex_branch(middle)
        original = {session.path: session.path.read_bytes() for session in (parent, middle, child)}
        self.save_payload()
        run = self.job(child)
        self.store.update_pending(run, lambda job: job.update({"transcript_path": str(child.path)}))
        result = process_job(self.store, run)
        self.assertEqual(result["capture"], "done", result)
        record = self.store.read_sessions(self.project)[child.id]
        self.assertEqual(len(record["ancestry"]), 2)
        archives = [record["archive"], *(entry["archive"] for entry in record["ancestry"])]
        self.assertEqual(len(set(archives)), 3)
        for session, archive in zip((child, middle, parent), archives):
            stored = self.store.path("projects", self.project, "sessions", archive)
            self.assertEqual(gzip.decompress(stored.read_bytes()), original[session.path])
        self.assertEqual(self.calls()[0]["args"][-2], child.path.stem[-36:])
        self.assertTrue(all(path.read_bytes() == value for path, value in original.items()))

    def test_capture_preserves_live_version_when_another_conversation_changed_item(self):
        session = write_session(self)
        id = self.store.add_item(self.project, "work", "Q", "Which provider?", {"status": "open"}, session=session.id)
        self.store.resolve(self.project, id, "Other conversation answer", session="chat-b")
        self.payload = empty_extraction(worthwhile=False)
        self.save_payload()
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.update({"live_items": [id]}))
        self.assertEqual(process_job(self.store, run)["capture"], "done")
        service = MemoryService(self.store)
        self.addCleanup(service.close)
        original = service.get(self.project, [id], conversations=[session.id])["items"][0]
        self.assertEqual(original["fields"]["status"], "open")
        self.assertNotIn("Other conversation answer", original["text"])

    def setUp(self):
        super().setUp()
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        self.git(self.checkout, "init")
        self.git(self.checkout, "remote", "add", "origin", "https://" + self.project + ".git")
        self.memory()
        self.fake_env = install_fakes(self)
        self.payload = empty_extraction()

    def save_payload(self):
        Path(os.environ["FAKE_PAYLOAD"]).write_text(json.dumps(self.payload))

    def job(self, session, *, memories=None, source="auto"):
        run = str(uuid.uuid4())
        self.store.write_pending(run, {"run_id": run, "project": self.project, "agent": session.agent,
                                      "session_id": session.id, "cwd": session.cwd, "started": session.started.isoformat(),
                                      "ended": session.ended.isoformat(), "memories": ["work"] if memories is None else memories,
                                      "capture": "pending", "source": source})
        return run

    def calls(self):
        path = Path(os.environ["FAKE_CALLS"])
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def full_payload(self):
        self.payload.update({
            "decisions": [{"title": "Use authlib", "options": ["authlib", "custom"], "chosen": "authlib", "tradeoff": "Dependency", "why": "Less security code", "supersedes": [], "refs": ["src/auth.py"], "memory": None}],
            "results": [{"title": "Iframe refresh", "outcome": "failed", "what": "Silent refresh", "evidence": "Safari ITP", "refs": [], "memory": None}],
            "findings": [{"title": "Gateway IP header", "detail": "X-Real-IP", "evidence": "Request dump", "scope": "project", "memory": None}],
            "questions": [{"text": "Do services bypass limits?", "memory": None}],
            "notes": [{"text": "A durable note", "memory": None}],
            "goal": {"text": "Migrate auth", "done_when": "PKCE everywhere"},
            "state": {"current_state": "Refresh endpoint works", "next_steps": "Migrate clients"},
            "session_summary": "Auth endpoint done"})

    def test_merge_archive_source_and_readonly_codex_flags(self):
        session = write_session(self, paginated=True)
        self.full_payload()
        self.save_payload()
        source = session.path.read_bytes()
        run = self.job(session)
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-only-sentinel"}):
            result = process_job(self.store, run)
        self.assertEqual(result["capture"], "done", result)
        self.assertIn("1 failed result", result["summary"])
        self.assertEqual(set(result["items"]), {"D1", "R1", "F1", "Q1", "N1"})
        self.assertEqual(self.store.get_item(self.project, "F1")[0], "project")
        self.assertEqual(self.store.get_item(self.project, "D1")[1].fields["source"], "codex · auto · session " + session.id)
        self.assertIn("Migrate clients", self.store.read_memory(self.project, "work").get_section("Next steps"))
        registry = self.store.read_sessions(self.project)[session.id]
        self.assertEqual(gzip.decompress(self.store.path("projects", self.project, "sessions", registry["archive"]).read_bytes()), source)
        self.assertEqual(session.path.read_bytes(), source)
        self.assertEqual(self.store.read_pending(run), {})
        call = self.calls()[0]
        self.assertFalse(call["has_api_key"])
        self.assertIn('sandbox_mode="read-only"', call["args"])
        self.assertIn('approval_policy="never"', call["args"])
        self.assertTrue(any(value.startswith("mcp_servers=") and '"external-server"' in value
                            and "enabled=false" in value for value in call["args"]))
        self.assertEqual(call["args"][-3:], ["fork", session.id, "-"])
        self.assertNotEqual(call["cwd"], str(self.checkout))
        for feature in ("hooks", "plugins", "apps", "shell_tool"):
            self.assertIn(feature, call["args"])

    def test_claude_envelope_and_no_tools(self):
        session = write_session(self, "claude")
        self.full_payload(); self.save_payload()
        result = process_job(self.store, self.job(session))
        self.assertEqual(result["capture"], "done", result)
        args = self.calls()[0]["args"]
        self.assertIn("--fork-session", args)
        self.assertIn("--no-session-persistence", args)
        self.assertIn("--safe-mode", args)
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertEqual(args[args.index("--mcp-config") + 1], '{"mcpServers":{}}')
        self.assertEqual(self.store.get_item(self.project, "R1")[1].fields["source"], "claude-code · auto · session " + session.id)

    def test_invalid_then_valid_retry(self):
        session = write_session(self)
        self.save_payload()
        with patch.dict(os.environ, {"FAKE_MODE": "invalid-then-valid"}):
            result = process_job(self.store, self.job(session))
        self.assertEqual(result["capture"], "done", result)
        self.assertEqual(len(self.calls()), 2)
        self.assertIn("validation error", self.calls()[1]["prompt"])

    def test_invalid_twice_keeps_pending_and_retries_later(self):
        session = write_session(self)
        self.full_payload(); self.save_payload()
        run = self.job(session)
        with patch.dict(os.environ, {"FAKE_MODE": "invalid"}):
            result = process_job(self.store, run)
        self.assertEqual(result["capture"], "failed")
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(self.store.read_pending(run)["capture"], "failed")
        self.assertEqual(self.store.read_memory(self.project, "work").items, [])
        self.assertEqual(process_job(self.store, run)["capture"], "done")
        self.assertEqual(len(self.store.read_memory(self.project, "work").items), 4)

    def test_timeout_and_unsupported_flags_fail_closed(self):
        for mode in ("timeout", "old-version", "missing-output"):
            session = write_session(self)
            self.save_payload()
            self.store.update_local("config", lambda data: data.update({"extract_timeout_sec": 0.1}))
            run = self.job(session)
            with patch.dict(os.environ, {"FAKE_MODE": mode}):
                result = process_job(self.store, run)
            self.assertEqual(result["capture"], "failed", result)
            self.assertTrue(self.store.read_pending(run))
            self.assertEqual(self.store.read_memory(self.project, "work").items, [])

    def test_live_handoff_supersede_resolve_and_dedupe(self):
        session = write_session(self)
        self.store.add_item(self.project, "work", "D", "Old choice", {"status": "active", "chosen": "custom", "why": "Old"})
        self.store.add_item(self.project, "work", "Q", "Known question", {"status": "open"})
        self.full_payload()
        self.payload["decisions"][0]["supersedes"] = ["D1"]
        self.payload["resolved_questions"] = [{"id": "Q1", "answer": "No bypass"}]
        self.save_payload()
        run = self.job(session)
        service = MemoryService(self.store, agent="codex")
        try:
            with patch.dict(os.environ, {"ELLIE_RUN_ID": run}):
                service.handoff(self.project, "work", "Live state wins", "Live next step", "Live handoff")
        finally:
            service.close()
        result = process_job(self.store, run)
        self.assertEqual(result["capture"], "done", result)
        self.assertEqual(self.store.get_item(self.project, "D1")[1].fields["status"], "superseded by D2")
        self.assertEqual(self.store.get_item(self.project, "Q1")[1].fields["answer"], "No bypass")
        self.assertIn("Live state wins", self.store.read_memory(self.project, "work").get_section("Current state"))
        before = len([item for memory in self.store.iter_memories(self.project) for item in memory.items])
        # Simulate failure after writes but before registry completion.
        self.store.update_sessions(self.project, lambda data: data[session.id].update({"capture": "failed"}))
        self.assertEqual(process_job(self.store, self.job(session))["capture"], "done")
        self.assertEqual(len([item for memory in self.store.iter_memories(self.project) for item in memory.items]), before)

    def test_new_target_loaded_override_and_project_fallback(self):
        self.payload["target_memory"] = {"existing": None, "new_name": "fresh", "new_description": "New stream"}
        self.payload["state"] = {"current_state": "New state", "next_steps": "Continue"}
        self.save_payload()
        result = process_job(self.store, self.job(write_session(self), memories=["work"]))
        self.assertEqual(result["capture"], "done", result)
        self.assertNotIn("fresh", [m.name for m in self.store.list_memories(self.project)])
        result = process_job(self.store, self.job(write_session(self), memories=[]))
        self.assertEqual(result["capture"], "done", result)
        self.assertIn("fresh", [m.name for m in self.store.list_memories(self.project)])
        self.full_payload()
        self.payload["target_memory"] = {"existing": None, "new_name": None, "new_description": None}
        self.save_payload()
        result = process_job(self.store, self.job(write_session(self), memories=[]))
        self.assertEqual(result["capture"], "done", result)
        self.assertTrue(all(self.store.get_item(self.project, id)[1].type in {"D", "F"} for id in result["items"]))

    def test_skip_trivial_and_archive_parent_prefix(self):
        self.save_payload()
        trivial = write_session(self, count=1)
        self.assertEqual(process_job(self.store, self.job(trivial))["capture"], "skipped")
        self.assertEqual(self.calls(), [])
        parent = write_session(self, paginated=True)
        prefix = parent.path.read_bytes()
        base = {"thread_id": parent.id, "end_byte_offset": len(prefix), "end_ordinal_exclusive": 3}
        with parent.path.open("a") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": {"type": "user_message", "message": "LATER_PARENT_TURN"}}) + "\n")
        child = write_session(self, count=1, paginated=True, history_base=base)
        result = process_job(self.store, self.job(child))
        self.assertEqual(result["capture"], "done", result)
        record = self.store.read_sessions(self.project)[child.id]
        self.assertEqual(len(record["ancestry"]), 1)
        raw = self.store.path("projects", self.project, "sessions", record["ancestry"][0]["archive"]).read_bytes()
        self.assertEqual(gzip.decompress(raw), prefix)

    def test_cross_agent_uses_transcript_not_foreign_resume_id(self):
        session = write_session(self)
        self.save_payload()
        self.store.update_local("config", lambda data: data.update({"extract_with": "claude"}))
        result = process_job(self.store, self.job(session))
        self.assertEqual(result["capture"], "done", result)
        call = self.calls()[0]
        self.assertEqual(call["agent"], "claude")
        self.assertNotIn("--resume", call["args"])
        self.assertIn("User prompt 0", call["prompt"])

    def test_background_worker_and_uncaptured_external_planning(self):
        session = write_session(self)
        self.save_payload()
        self.assertEqual(uncaptured_status(self.store, self.project)["uncaptured_sessions"], 1)
        jobs, errors = plan_jobs(self.store, self.project)
        self.assertEqual(errors, [])
        self.assertEqual(jobs[0]["launched_by"], "external")
        self.assertEqual(self.store.list_pending(), [])
        self.store.write_pending(jobs[0]["run_id"], jobs[0])
        process = start_background(self.store, jobs[0]["run_id"])
        deadline = time.monotonic() + 15
        while self.store.read_pending(jobs[0]["run_id"]) and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(process.wait(timeout=15), 0)
        self.assertEqual(self.store.read_sessions(self.project)[session.id]["capture"], "done")
        self.assertEqual(uncaptured_status(self.store, self.project)["uncaptured_sessions"], 0)

    def test_schema_objects_are_strict_and_all_properties_required(self):
        def check(schema):
            if "object" in ([schema.get("type")] if isinstance(schema.get("type"), str) else schema.get("type", [])):
                self.assertFalse(schema["additionalProperties"])
                self.assertEqual(set(schema["properties"]), set(schema["required"]))
            for child in schema.get("properties", {}).values():
                check(child)
            if "items" in schema:
                check(schema["items"])
        check(SCHEMA)

    def cli(self, *args):
        result = subprocess.run([sys.executable, "-m", "ellie", *args], cwd=self.checkout,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_capture_cli_dry_run_then_wait_and_resumed_session(self):
        session = write_session(self)
        self.full_payload(); self.save_payload()
        self.assertIn("Would capture", self.cli("capture", "--dry-run"))
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.store.list_pending(), [])
        self.assertIn("1 failed result", self.cli("capture", "--wait"))
        self.assertEqual(self.store.read_sessions(self.project)[session.id]["launched_by"], "external")
        with session.path.open("a") as stream:
            stream.write(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "type": "event_msg", "payload": {"type": "user_message", "message": "Continue"}}) + "\n")
        self.assertEqual(uncaptured_status(self.store, self.project)["uncaptured_sessions"], 1)
        self.payload["state"]["current_state"] = "New resumed state"
        self.save_payload()
        self.cli("capture", "--wait", "--session", session.id)
        self.assertIn("New resumed state", self.store.read_memory(self.project, "work").get_section("Current state"))
        self.assertEqual(len(self.calls()), 2)

    def test_automatic_launcher_capture_and_cross_agent_startup(self):
        session = write_session(self, start=datetime.now(timezone.utc))
        template = self.root / "session-template.jsonl"
        template.write_bytes(session.path.read_bytes())
        session.path.unlink()
        self.full_payload(); self.save_payload()
        record = self.root / "interactive.json"
        with patch.dict(os.environ, {"FAKE_SESSION_TARGET": str(session.path), "FAKE_SESSION_TEMPLATE": str(template), "FAKE_INTERACTIVE_RECORD": str(record)}):
            self.assertIn("capturing session in background", self.cli("start", "codex", "-m", "work"))
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                registry = self.store.read_sessions(self.project)
                if registry.get(session.id, {}).get("capture") in {"done", "failed"}:
                    break
                time.sleep(0.05)
            self.assertEqual(self.store.read_sessions(self.project)[session.id]["capture"], "done", self.store.list_pending())
            self.assertIn("1 failed result", self.cli("status"))
            self.cli("start", "claude", "-m", "work", "--no-capture")
        args = json.loads(record.read_text())
        self.assertIn("Refresh endpoint works", args[-1])
        self.assertIn("Migrate clients", args[-1])
        self.assertEqual(session.path.read_bytes(), template.read_bytes())

    def test_concurrent_workers_do_not_extract_same_session_twice(self):
        session = write_session(self)
        self.full_payload(); self.save_payload()
        run = self.job(session)
        workers = [subprocess.Popen([sys.executable, "-m", "ellie", "_capture", run], cwd=self.root,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
        for worker in workers:
            out, err = worker.communicate(timeout=30)
            self.assertEqual(worker.returncode, 0, err)
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(self.store.read_sessions(self.project)[session.id]["capture"], "done")

    def test_missing_parent_and_semantic_errors_leave_job_for_retry(self):
        parent = write_session(self, paginated=True)
        base = {"thread_id": parent.id, "end_byte_offset": parent.path.stat().st_size, "end_ordinal_exclusive": 3}
        child = write_session(self, history_base=base)
        parent.path.unlink()
        self.save_payload()
        result = process_job(self.store, self.job(child))
        self.assertEqual(result["capture"], "failed")
        self.assertIn("missing Codex parent history", result["error"])
        self.assertEqual(self.calls(), [])
        self.payload["questions"] = [{"text": "   ", "memory": None}]
        self.save_payload()
        result = process_job(self.store, self.job(write_session(self)))
        self.assertEqual(result["capture"], "failed")
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(self.store.read_memory(self.project, "work").items, [])

    def test_live_items_are_linked_even_when_extractor_has_nothing_new(self):
        session = write_session(self)
        run = self.job(session)
        self.store.update_pending(run, lambda job: job.pop("session_id"))
        service = MemoryService(self.store, agent="codex")
        try:
            with patch.dict(os.environ, {"ELLIE_RUN_ID": run}):
                service.decide(self.project, "work", "Live decision", ["files", "database"], "files", "Manual sync", "Readable")
        finally:
            service.close()
        self.payload = empty_extraction(worthwhile=False)
        self.save_payload()
        result = process_job(self.store, run)
        self.assertEqual(result["capture"], "done", result)
        self.assertEqual(result["items"], ["D1"])
        self.assertIn("1 decision", result["summary"])
