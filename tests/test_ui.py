import http.client
import json
import os
import selectors
import shutil
import signal
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
from unittest.mock import patch

from ellie.ui import make_server, snapshot
from tests.support import IsolatedTest


class UITests(IsolatedTest):
    @unittest.skipUnless(os.environ.get("ELLIE_PLAYWRIGHT_MODULE"), "Set ELLIE_PLAYWRIGHT_MODULE for optional browser checks")
    def test_browser_navigation_counts_and_prompt_copy(self):
        from tests.fake_agents import write_session
        if not shutil.which("node"):
            self.skipTest("Node is not installed")
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        self.memory()
        self.store.link(self.checkout, self.project)
        session = write_session(self, count=55)
        self.store.write_sessions(self.project, {session.id: {"agent": "codex", "capture": "done"}})
        self.store.add_item(self.project, "work", "D", "Primary route", {"status": "active", "chosen": "Simple", "why": "Test fixture"}, session=session.id)
        self.store.add_item(self.project, "work", "R", "Primary route result", {"outcome": "worked", "what": "Verified"}, session=session.id)
        self.store.add_item(self.project, "work", "Q", "Other conversation only", {"status": "open"}, session="other-chat")
        self.store.create_memory("local/other", "work")
        self.store.add_item("local/other", "work", "N", "Other project", {})
        server = self.server()
        server.project = self.project
        protected = [*self.store.root.rglob("*.md"), *self.store.root.rglob("index.json"), session.path]
        before = {path: path.read_bytes() for path in protected}
        fixture = {"url": self.url, "profile": str(self.root / "browser-profile")}
        result = subprocess.run(["node", str(Path(__file__).with_name("browser_ui.cjs")), json.dumps(fixture)],
                                cwd=self.root, env=os.environ.copy(), capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(before, {path: path.read_bytes() for path in protected})

    def test_default_project_has_saved_items_and_explicit_empty_project_stays_empty(self):
        empty = "aaa.example/empty"
        self.store.create_memory(empty, "work")
        self.memory()
        self.store.add_item(self.project, "work", "N", "Saved project observation", {})
        self.server()
        data = self.get("/api/snapshot")
        self.assertEqual(data["project"]["id"], self.project)
        self.assertEqual(sum(len(m["items"]) for m in data["project"]["memories"]), 1)
        chosen = self.get("/api/snapshot", project=empty)
        self.assertEqual(chosen["project"]["id"], empty)
        self.assertEqual(sum(len(m["items"]) for m in chosen["project"]["memories"]), 0)

    def test_messages_are_loaded_on_demand_and_exported_through_local_http(self):
        from tests.fake_agents import write_session
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        self.memory()
        self.store.link(self.checkout, self.project)
        session = write_session(self, count=55)
        self.store.write_sessions(self.project, {session.id: {"agent": "codex", "capture": "failed"}})
        self.server()
        snapshot = self.get("/api/snapshot", project=self.project)
        self.assertNotIn("User prompt 54", json.dumps(snapshot))
        page = self.get("/api/messages", project=self.project, conversation=session.id)
        self.assertEqual(len(page["messages"]), 50)
        self.assertEqual(page["next_offset"], 50)
        export = self.get("/api/messages/export", project=self.project, conversation=session.id, format="json")
        self.assertEqual(len(export["messages"]), 55)
        params = urlencode({"project": self.project, "conversation": session.id, "format": "text"})
        with urlopen(self.url + "/api/messages/export?" + params) as response:
            self.assertIn("text/plain", response.headers["Content-Type"])
            self.assertIn("User prompt 54", response.read().decode())
        params = urlencode({"project": self.project, "conversation": session.id, "format": "plain"})
        with urlopen(self.url + "/api/messages/export?" + params) as response:
            text = response.read().decode()
            self.assertTrue(text.startswith("1.\nUser prompt 0\n\n2.\n"))
            self.assertTrue(text.endswith("55.\nUser prompt 54"))
            self.assertNotIn("Timestamp", text)
            self.assertNotIn("Source:", text)
        with self.assertRaises(HTTPError) as caught:
            self.get("/api/messages", project=self.project, conversation="../../secret")
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()
        with self.assertRaises(HTTPError) as caught:
            self.get("/api/messages", project=self.project, conversation=session.id, scope="selected")
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()

    def test_refresh_reuses_documents_and_detects_external_changes(self):
        self.memory()
        self.store.add_item(self.project, "work", "N", "Initial observation", {}, session="chat-a")
        other = "local/other"
        self.store.create_memory(other, "work")
        self.store.add_item(other, "work", "N", "Other observation", {}, session="chat-b")
        self.server()
        with patch.object(self.store, "read_memory", wraps=self.store.read_memory) as reads:
            first = self.get("/api/snapshot", project=self.project)
            cold = reads.call_count
            self.assertEqual(cold, len(self.store.memory_versions()))
            self.assertEqual(self.get("/api/snapshot", project=self.project)["project"], first["project"])
            self.assertEqual(reads.call_count, cold, "Unchanged refresh reparses saved documents")
            path = self.store.memory_path(other, "work")
            path.write_text(path.read_text().replace("Other observation", "Revised observation"))
            switched = self.get("/api/snapshot", project=other)
            self.assertEqual(reads.call_count, cold + 1)
            self.assertIn("Revised observation", json.dumps(switched["project"]["memories"]))
            self.assertNotIn("Initial observation", json.dumps(switched["project"]["memories"]))
            self.store.write_sessions(other, {"chat-b": {"items": ["N1"], "summary": "New summary without a Markdown edit"}})
            fresh = self.get("/api/snapshot", project=other)
            self.assertEqual(fresh["project"]["conversations"][0]["summary"], "New summary without a Markdown edit")
            self.assertEqual(reads.call_count, cold + 1)

    def test_cached_snapshot_tracks_archive_deletion_and_new_projects(self):
        self.memory()
        self.store.add_item(self.project, "work", "N", "Keep while archived", {})
        self.server()
        self.get("/api/snapshot", project=self.project)
        self.store.move_memory(self.project, "work", True)
        archived = self.get("/api/snapshot", project=self.project)
        row = next(memory for memory in archived["project"]["memories"] if memory["name"] == "work")
        self.assertTrue(row["archived"])
        self.store.memory_path(self.project, "work").unlink()
        deleted = self.get("/api/snapshot", project=self.project)
        self.assertNotIn("Keep while archived", json.dumps(deleted["project"]["memories"]))
        self.assertEqual(deleted["projects"][0]["items"], 0)
        self.store.create_memory("local/new", "work")
        added = self.get("/api/snapshot", project="local/new")
        self.assertEqual(added["project"]["id"], "local/new")
        self.assertEqual(len(added["projects"]), 2)

    def test_conversation_catalog_exposes_content_previews_over_http(self):
        self.memory()
        self.store.add_item(self.project, "work", "N", "Configure deployment", {}, session="chat-a")
        self.store.update_sessions(self.project, lambda data: data["chat-a"].update(
            {"title": "hello", "summary": "Work completed"}))
        self.server()
        row = self.get("/api/snapshot", project=self.project)["project"]["conversations"][0]
        self.assertEqual(row["title"], "Configure deployment")
        self.assertEqual(row["description"], "Configure deployment")
        self.assertEqual(row["topics"], ["Configure deployment"])

    def test_conversation_filter_does_not_return_unselected_text_or_later_versions(self):
        self.memory()
        a = self.store.add_item(self.project, "work", "Q", "Alpha question", {"status": "open"}, session="chat-a")
        self.store.add_item(self.project, "work", "N", "Beta item", {}, body="Excluded beta body", session="chat-b")
        self.store.resolve(self.project, a, "Excluded beta answer", session="chat-b")
        self.store.update_memory(self.project, "work", lambda m: m.set_section("Current state", "Excluded global state"))
        self.server()
        data = self.get("/api/snapshot", project=self.project, conversation="chat-a")
        payload = json.dumps(data["project"]["memories"])
        self.assertIn("Alpha question", payload)
        for text in ("Excluded beta body", "Excluded beta answer", "Excluded global state"):
            self.assertNotIn(text, payload)
        self.assertEqual(self.get("/api/search", project=self.project, q="beta", conversation="chat-a")["items"], [])
        self.assertIn("capture_health", data["project"])
        self.assertEqual({record["id"] for record in data["project"]["conversations"]}, {"chat-a", "chat-b"})
        combined = self.get("/api/snapshot", project=self.project, conversation=["chat-a", "chat-b"])
        self.assertIn("Excluded beta body", json.dumps(combined["project"]["memories"]))
        self.assertEqual(self.get("/api/snapshot", project=self.project, scope="selected")["project"]["memories"], [])

    def server(self):
        server = make_server(self.store, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def close():
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
        self.addCleanup(close)
        self.url = f"http://127.0.0.1:{server.server_port}"
        return server

    def get(self, path, **params):
        with urlopen(self.url + path + ("?" + urlencode(params, doseq=True) if params else ""), timeout=10) as response:
            return json.loads(response.read())

    def test_empty_snapshot_does_not_create_files(self):
        before = list(self.store.root.rglob("*"))
        data = snapshot(self.store)
        self.assertEqual(data["projects"], [])
        self.assertIsNone(data["project"])
        self.assertEqual(list(self.store.root.rglob("*")), before)

    def test_snapshot_reads_saved_context_archives_and_capture_records(self):
        self.memory()
        self.store.update_memory(self.project, "work", lambda m: m.set_section("Current state", "Ready for review"))
        id = self.store.add_item(self.project, "work", "F", "Cookie limitation", {"detail": "Cross-site blocked", "scope": "workstream"})
        self.store.create_memory(self.project, "old")
        self.store.move_memory(self.project, "old", True)
        self.store.write_sessions(self.project, {"session-1": {"agent": "codex", "capture": "done", "memories": ["work"], "archive": "private-transcript", "cwd": "private-path"}})
        self.store.write_pending("run-1", {"project": self.project, "capture": "failed", "error": "Timeout", "agent": "claude", "prompt": "not exposed"})
        before = {m.name: m.to_bytes() for m in self.store.iter_memories(self.project)}
        self.server()
        data = self.get("/api/snapshot", project=self.project)
        self.assertEqual(data["projects"][0]["workstreams"], 1)
        self.assertEqual(data["projects"][0]["items"], 1)
        memories = {m["name"]: m for m in data["project"]["memories"]}
        self.assertIn("Ready for review", memories["work"]["sections"]["Current state"])
        self.assertEqual(memories["work"]["items"][0]["id"], id)
        self.assertTrue(memories["old"]["archived"])
        session = data["project"]["sessions"][0]
        self.assertEqual(session["id"], "session-1")
        self.assertNotIn("archive", session)
        self.assertNotIn("cwd", session)
        self.assertEqual(data["project"]["pending"][0]["error"], "Timeout")
        self.assertNotIn("prompt", data["project"]["pending"][0])
        self.assertEqual(before, {m.name: m.to_bytes() for m in self.store.iter_memories(self.project)})

    def test_project_switching_and_ranked_search_preserve_memory(self):
        self.memory()
        old = self.store.add_item(self.project, "work", "N", "Refresh attempt", {"date": "2020-01-01"})
        failed = self.store.add_item(self.project, "work", "R", "Refresh attempt", {"outcome": "failed", "what": "Refresh"})
        self.store.create_memory("local/other", "other")
        self.store.add_item("local/other", "other", "N", "Refresh unrelated", {})
        self.store.move_memory(self.project, "work", True)
        before = {m.name: m.to_bytes() for m in self.store.iter_memories(self.project)}
        self.server()
        data = self.get("/api/search", project=self.project, q="refresh")
        self.assertEqual([hit["id"] for hit in data["items"]], [failed, old])
        switched = self.get("/api/snapshot", project="local/other")
        self.assertEqual(switched["project"]["id"], "local/other")
        self.assertEqual(self.get("/api/search", project=self.project, q="")['items'], [])
        self.assertEqual(before, {m.name: m.to_bytes() for m in self.store.iter_memories(self.project)})

    def test_assets_and_untrusted_memory_are_data(self):
        self.memory()
        title = '</script><img src=x onerror="alert(1)">'
        self.store.add_item(self.project, "work", "N", title, {})
        self.server()
        for path, content_type in (("/", "text/html"), ("/assets/app.js", "text/javascript"), ("/assets/style.css", "text/css")):
            with urlopen(self.url + path, timeout=5) as response:
                text = response.read().decode()
                self.assertIn(content_type, response.headers["Content-Type"])
                self.assertIn("script-src 'self'", response.headers["Content-Security-Policy"])
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertNotIn(title, text)
                if path.endswith("app.js"):
                    self.assertNotIn("innerHTML", text)
        self.assertEqual(self.get("/api/snapshot")["project"]["memories"][1]["items"][0]["title"], title)

    def test_loopback_origin_and_method_boundaries(self):
        server = self.server()
        for headers in ({"Host": "evil.example"}, {"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "cross-site"}):
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            connection.request("GET", "/api/snapshot", headers=headers)
            response = connection.getresponse()
            self.assertEqual(response.status, 403)
            response.read()
            connection.close()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("POST", "/api/snapshot", body=b"{}")
        response = connection.getresponse()
        self.assertEqual(response.status, 405)
        response.read()
        connection.close()
        for path in ("/assets/../../store", "/api/snapshot?project=../../other", "/api/search?project=missing&q=test"):
            with self.assertRaises(HTTPError) as error:
                urlopen(self.url + path, timeout=5)
            self.assertEqual(error.exception.code, 404)
            error.exception.close()

    def test_cli_serves_in_real_process_and_stops_cleanly(self):
        self.memory()
        checkout = self.root / "checkout"
        checkout.mkdir()
        (checkout / "unchanged.txt").write_text("keep")
        process = subprocess.Popen([sys.executable, "-m", "ellie", "ui", "--port", "0", "--no-open"],
                                   cwd=checkout, env=os.environ.copy(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        def close():
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=10)
        self.addCleanup(close)
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            self.assertTrue(selector.select(10), "UI never printed its URL")
        line = process.stdout.readline().strip()
        self.assertTrue(line.startswith("Ellie dashboard: http://127.0.0.1:"), line)
        self.assertIn("Read-only", process.stdout.readline())
        with urlopen(line.split(": ", 1)[1] + "/api/snapshot", timeout=5) as response:
            self.assertEqual(json.load(response)["project"]["id"], self.project)
        process.send_signal(signal.SIGINT)
        out, err = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 0, err)
        self.assertEqual([p.name for p in checkout.iterdir()], ["unchanged.txt"])
        self.assertEqual((checkout / "unchanged.txt").read_text(), "keep")

    def test_invalid_port_has_clear_cli_error(self):
        result = subprocess.run([sys.executable, "-m", "ellie", "ui", "--port", "65536", "--no-open"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertIn("port must be between", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
