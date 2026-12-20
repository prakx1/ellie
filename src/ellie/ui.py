"""Loopback-only dashboard; native message history is read only on explicit request."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
from pathlib import Path
import sqlite3
from threading import Lock
from urllib.parse import parse_qs, urlsplit
import webbrowser

from .index import Index
from .conversations import list_conversations, memberships, selected_items
from .model import ITEM_SECTIONS, MemoryMeta
from .privacy import health
from .store import Store


@dataclass(frozen=True)
class _Document:
    """Parsed, read-only viewer data, rebuilt when its Store version changes."""

    name: str
    meta: dict
    sections: dict
    items: tuple
    text: str

    @classmethod
    def read(cls, store, project, name):
        memory = store.read_memory(project, name)
        return cls(name, memory.meta, memory.sections, tuple(memory.items), memory.render())

    def render(self):
        return self.text


class _SnapshotView:
    """Reuse documents and read mutable metadata once within one HTTP request."""

    def __init__(self, store, projects, documents, versions):
        self.store = store
        self.projects = projects
        self.versions = versions
        self.documents = {project: [] for project in projects}
        for (project, _), document in documents.items():
            self.documents.setdefault(project, []).append(document)
        for project, memories in self.documents.items():
            memories.sort(key=lambda memory: (memory.name != "project", versions[project, memory.name][2], memory.name))
        self.sessions = {}
        self.local = {}
        self.pending = None

    @property
    def pending_problems(self):
        return self.store.pending_problems

    def list_projects(self):
        return self.projects

    def iter_memories(self, project):
        return iter(self.documents.get(project, ()))

    def list_memories(self, project, archived=False):
        return [MemoryMeta(document.name, archived=archived)
                for document in self.iter_memories(project)
                if document.name != "project" and self.versions[project, document.name][2] == archived]

    def read_sessions(self, project):
        if project not in self.sessions:
            self.sessions[project] = self.store.read_sessions(project)
        return self.sessions[project]

    def read_local(self, name):
        if name not in self.local:
            self.local[name] = self.store.read_local(name)
        return self.local[name]

    def list_pending(self):
        if self.pending is None:
            self.pending = self.store.list_pending()
        return self.pending


class SnapshotCache:
    """Cache parsed documents, never conversation filters or final responses."""

    def __init__(self, store: Store):
        self.store = store
        self.documents = {}
        self.lock = Lock()

    def snapshot(self, selected=None, conversations=None):
        with self.lock:
            versions = self.store.memory_versions()
            for key in self.documents.keys() - versions.keys():
                del self.documents[key]
            for key, version in versions.items():
                if key not in self.documents or self.documents[key][0] != version:
                    self.documents[key] = (version, _Document.read(self.store, *key))
            view = _SnapshotView(self.store, self.store.list_projects(),
                                 {key: value[1] for key, value in self.documents.items()}, versions)
            return _snapshot(view, selected, conversations)


def item_payload(item, name, archived, belonging):
    return {"id": item.id, "type": item.type, "title": item.title, "fields": item.fields,
            "body": item.body, "raw": item.raw, "memory": name, "archived": archived,
            "conversations": belonging.get(item.id, [])}


def scoped_memories(store, project, conversations, current):
    pairs = selected_items(store, project, conversations)
    sections, grouped = {}, {}
    records = store.read_sessions(project)
    for id in conversations:
        for name, values in records.get(id, {}).get("context", {}).items():
            sections.setdefault(name, {}).update(values)
    belonging = memberships(store, project)
    for name, item in pairs:
        grouped.setdefault(name, []).append(item)
    versions = {memory["name"]: memory for memory in current}
    rows = []
    for name in sorted(set(grouped) | set(sections)):
        content = dict(sections.get(name, {}))
        for item in grouped.get(name, []):
            title = ITEM_SECTIONS[item.type]
            content[title] = content.get(title, "") + "\n" + item.raw
        rows.append({"name": name, "meta": {"name": name}, "sections": content,
                     "archived": versions.get(name, {}).get("archived", True),
                     "raw": "# Memory: " + name + "\n\n" + "\n\n".join("## " + title + "\n" + value for title, value in content.items()),
                     "items": [item_payload(item, name, versions.get(name, {}).get("archived", True), belonging) for item in grouped.get(name, [])]})
    return rows


def snapshot(store: Store, selected: str | None = None, conversations: list[str] | None = None) -> dict:
    """Read saved documents and capture records without loading a memory in an agent."""
    return SnapshotCache(store).snapshot(selected, conversations)


def _snapshot(store, selected, conversations):
    projects = []
    documents = {}
    for project in store.list_projects():
        memories = list(store.iter_memories(project))
        archived = {meta.name for meta in store.list_memories(project, True)}
        documents[project] = (memories, archived)
        shared = next((memory.meta for memory in memories if memory.name == "project"), {})
        projects.append({
            "id": project, "name": project.rsplit("/", 1)[-1],
            "description": shared.get("description", ""),
            "workstreams": sum(memory.name != "project" and memory.name not in archived for memory in memories),
            "items": sum(len(memory.items) for memory in memories),
            "active_items": sum(len(memory.items) for memory in memories if memory.name not in archived),
            "updated": max((memory.meta.get("updated", "") for memory in memories), default=""),
        })
    if selected is None:
        populated = ([project for project in projects if project["active_items"]]
                     or [project for project in projects if project["items"]])
        selected = (max(populated, key=lambda project: (project["updated"], project["id"]))["id"]
                    if populated else projects[0]["id"] if projects else None)
    if selected is not None and selected not in documents:
        raise FileNotFoundError("Project not found")
    detail = None
    if selected:
        memories, archived = documents[selected]
        if conversations is None:
            belonging = memberships(store, selected)
            current = [{"name": memory.name, "meta": memory.meta, "sections": memory.sections,
                        "archived": memory.name in archived, "raw": memory.render(),
                        "items": [item_payload(item, memory.name, memory.name in archived, belonging)
                                  for item in memory.items]} for memory in memories]
        else:
            current = scoped_memories(store, selected, conversations,
                                      [{"name": memory.name, "archived": memory.name in archived}
                                       for memory in memories])
        sessions = store.read_sessions(selected)
        pending = [job for job in store.list_pending() if job.get("project") == selected]
        if conversations is not None:
            sessions = {id: record for id, record in sessions.items() if id in conversations}
            pending = [job for job in pending if job.get("session_id") in conversations]
        # Do not expose archives/transcripts, source paths, prompts or arbitrary job data.
        keys = ("agent", "started", "ended", "capture", "memories", "items", "error")
        detail = {
            "id": selected, "memories": current,
            "sessions": [{"id": id, **{k: record[k] for k in keys if k in record}}
                         for id, record in sessions.items() if isinstance(record, dict)],
            "pending": [{"id": job.get("run_id", ""),
                         **{k: job[k] for k in keys if k in job}} for job in pending],
            "warnings": list(store.pending_problems),
            "conversations": list_conversations(store, selected),
            "selected_conversations": conversations, "capture_health": health(store, selected),
        }
    return {"projects": projects, "project": detail,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, store: Store, port: int, project: str | None = None):
        self.store = store
        self.snapshots = SnapshotCache(store)
        self.project = project
        super().__init__(("127.0.0.1", port), DashboardHandler)
        self.timeout = 1


class DashboardHandler(BaseHTTPRequestHandler):
    # A client which opens a socket and sends nothing must not block the viewer forever.
    timeout = 5

    def log_message(self, format, *args):
        pass

    def _send(self, code, content, kind="application/json; charset=utf-8"):
        body = content if isinstance(content, bytes) else json.dumps(content, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _allowed(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host") not in hosts:
            self._send(403, {"error": "Loopback host required"})
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {"http://" + host for host in hosts}:
            self._send(403, {"error": "Same-origin requests only"})
            return False
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            self._send(403, {"error": "Same-origin requests only"})
            return False
        return True

    def do_GET(self):
        if not self._allowed():
            return
        route = urlsplit(self.path)
        query = parse_qs(route.query)
        conversations = query.get("conversation", [] if query.get("scope") == ["selected"] else None)
        try:
            assets = {"/assets/ellie.svg": ("ellie.svg", "image/svg+xml"),
                      "/": ("index.html", "text/html"),
                      "/assets/style.css": ("style.css", "text/css"),
                      "/assets/history.js": ("history.js", "text/javascript"),
                      "/assets/app.js": ("app.js", "text/javascript")}
            if route.path in assets:
                name, kind = assets[route.path]
                data = files("ellie").joinpath("resources", "ui", name).read_bytes()
                self._send(200, data, kind + "; charset=utf-8")
            elif route.path == "/api/snapshot":
                project = query.get("project", [self.server.project])[0]
                self._send(200, self.server.snapshots.snapshot(project, conversations))
            elif route.path == "/api/search":
                project = query.get("project", [self.server.project])[0]
                if project not in self.server.store.list_projects():
                    raise FileNotFoundError("Project not found")
                term = query.get("q", [""])[0].strip()
                if len(term) > 1000:
                    raise ValueError("Search is limited to 1000 characters")
                # A fresh connection per request stays on the serving thread.
                with Index(self.server.store) as index:
                    hits = index.recall(term, project=project, limit=500, include_superseded=True, conversations=conversations) if term else []
                self._send(200, {"items": [hit.as_dict() for hit in hits]})
            elif route.path in {"/api/messages", "/api/messages/export"}:
                from .history import format_messages, read_messages
                project = query.get("project", [self.server.project])[0]
                if project not in self.server.store.list_projects():
                    raise FileNotFoundError("Project not found")
                if len(query.get("conversation", [])) != 1:
                    raise ValueError("Choose exactly one conversation")
                conversation = query["conversation"][0]
                if query.get("scope") == ["selected"] and conversation not in query.get("allowed_conversation", []):
                    raise ValueError("This conversation is outside the selected context")
                exporting = route.path.endswith("/export")
                format = query.get("format", ["json"])[0]
                if format not in {"text", "plain", "json"}:
                    raise ValueError("Export format must be text, plain or json")
                data = read_messages(self.server.store, project, conversation,
                    branch=query.get("branch", [None])[0], offset=0 if exporting else int(query.get("offset", ["0"])[0]),
                    limit=None if exporting else int(query.get("limit", ["50"])[0]))
                if exporting and format in {"text", "plain"}:
                    self._send(200, format_messages(data, plain=format == "plain").encode("utf-8"), "text/plain; charset=utf-8")
                else:
                    self._send(200, data)
            else:
                self._send(404, {"error": "Not found"})
        except FileNotFoundError as exc:
            self._send(404, {"error": str(exc)})
        except (ValueError, UnicodeError) as exc:
            self._send(400, {"error": str(exc)})
        except (OSError, sqlite3.Error) as exc:
            self._send(503, {"error": "Could not read saved memory: " + str(exc)})

    def do_POST(self):
        if self._allowed():
            self._send(405, {"error": "This dashboard is read-only"})

    do_PUT = do_POST
    do_PATCH = do_POST
    do_DELETE = do_POST


def make_server(store: Store, *, port: int = 8767, project: str | None = None) -> DashboardServer:
    if not 0 <= port <= 65535:
        raise ValueError("port must be between 0 and 65535")
    return DashboardServer(store, port, project)


def run(store: Store, *, port: int = 8767, open_browser: bool = True) -> int:
    project, _ = store.resolve_project(Path.cwd())
    if project not in store.list_projects():
        project = None
    try:
        server = make_server(store, port=port, project=project)
    except OSError as exc:
        raise OSError(f"Cannot open dashboard on port {port}; try ellie ui --port 0 ({exc})") from exc
    with server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Ellie dashboard: {url}", flush=True)
        print("Read-only · local to this machine · Ctrl-C to stop", flush=True)
        if open_browser:
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                print("Open the URL above in your browser.", flush=True)
        try:
            server.serve_forever(poll_interval=0.25)
        except KeyboardInterrupt:
            pass
    return 0
