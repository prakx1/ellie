"""Ellie's standard-library command-line interface."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import sqlite3
import sys

from . import __version__
from .briefing import render_briefing, select_history
from .paths import ellie_home
from .service import DEFAULTS, MemoryService


class EllieParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def parser() -> argparse.ArgumentParser:
    root = EllieParser(prog="ellie", description="🐘 Local project memory for coding agents")
    root.add_argument("--version", action="version", version=__version__)
    commands = root.add_subparsers(dest="command")
    ui = commands.add_parser("ui", help="Open the local memory dashboard")
    ui.add_argument("--port", type=int, default=8767, help="Local port (0 selects a free port)")
    ui.add_argument("--no-open", action="store_true", help="Print the URL without opening a browser")
    for name in ("status", "where", "projects", "reindex", "mcp"):
        commands.add_parser(name)
    start = commands.add_parser("start", help="Start an agent with selected project memory")
    start.add_argument("agent", nargs="?", choices=["codex", "claude"])
    choices = start.add_mutually_exclusive_group()
    choices.add_argument("-m", "--memory", action="append")
    choices.add_argument("-p", "--project-only", action="store_true")
    choices.add_argument("--new")
    start.add_argument("-d", "--description")
    start.add_argument("--about")
    start.add_argument("--with", dest="with_ids", action="append")
    start.add_argument("--no-capture", action="store_true")
    start.add_argument("--dry-run", action="store_true")
    start.add_argument("--from-conversation", "--from-session", dest="conversations", action="append", help="Use only this source conversation (repeatable)")
    start.add_argument("--pick-conversations", action="store_true", help="Choose source conversations before starting")
    start.add_argument("--no-history", action="store_true", help="Start without past conversation context")
    brief = commands.add_parser("brief", help="Select and print history relevant to a task")
    brief.add_argument("task")
    brief.add_argument("--json", action="store_true")
    brief.add_argument("--conversation", dest="conversations", action="append")
    recall = commands.add_parser("recall", help="Search project history")
    recall.add_argument("query")
    recall.add_argument("--type", dest="types")
    recall.add_argument("--all-projects", action="store_true")
    recall.add_argument("--include-superseded", action="store_true")
    recall.add_argument("-n", type=int, default=10)
    recall.add_argument("--conversation", dest="conversations", action="append")
    conversations = commands.add_parser("conversations", help="List this project's saved conversations and source item IDs")
    conversations.add_argument("--json", action="store_true")
    messages = commands.add_parser("messages", help="View or export your messages from one local conversation")
    messages.add_argument("conversation", nargs="?", help="Conversation ID, unique ID prefix, or words from your messages")
    output = messages.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Print messages and coverage metadata as JSON")
    output.add_argument("--plain", action="store_true", help="Print only your messages, numbered and ready to copy")
    messages.add_argument("--list", action="store_true", help="List matching local chats instead of exporting one")
    messages.add_argument("--cwd", type=Path, help="Find conversations for this repository folder")
    messages.add_argument("--codex-home", type=Path, action="append", default=[], help="Also read this custom Codex profile (repeatable)")
    messages.add_argument("--branch", help="Select a physical Codex history instead of the most recently updated one")
    messages.add_argument("--offset", type=int, default=0)
    messages.add_argument("--limit", type=int, help="Print a page of 1–200 messages (default: all available)")
    timeline = commands.add_parser("timeline", help="Show items around a historical ID")
    timeline.add_argument("anchor", nargs="?")
    timeline.add_argument("--conversation", dest="conversations", action="append")
    privacy = commands.add_parser("privacy", help="Pause saving or exclude a conversation from future capture")
    privacy.add_argument("action", nargs="?", default="status", choices=["status", "pause", "resume", "exclude", "include"])
    privacy.add_argument("conversation", nargs="?")
    privacy.add_argument("--archives", choices=["filtered", "off"])
    show = commands.add_parser("show")
    show.add_argument("name", nargs="?", default="project")
    new = commands.add_parser("new")
    new.add_argument("name")
    new.add_argument("-d", "--description", default="")
    new.add_argument("--goal", default="")
    new.add_argument("--done-when", default="")
    edit = commands.add_parser("edit")
    edit.add_argument("name", nargs="?", default="project")
    log = commands.add_parser("log")
    log.add_argument("name")
    log.add_argument("text")
    log.add_argument("-k", "--kind", choices=["progress", "issue", "note"], default="note")
    for name in ("archive", "restore"):
        command = commands.add_parser(name)
        command.add_argument("name")
    import_command = commands.add_parser("import")
    import_command.add_argument("file", type=Path)
    import_command.add_argument("--as", dest="name", required=True)
    import_command.add_argument("-d", "--description")
    link = commands.add_parser("link")
    link.add_argument("project")
    config = commands.add_parser("config")
    config.add_argument("key", nargs="?")
    config.add_argument("value", nargs="?")
    install = commands.add_parser("install", help="Register Ellie with Codex and Claude Code")
    install.add_argument("--codex", action="store_true")
    install.add_argument("--claude", action="store_true")
    commands.add_parser("uninstall", help="Remove agent integration; keep all project memories")
    capture = commands.add_parser("capture", help="Capture pending and uncaptured sessions")
    capture.add_argument("--wait", action="store_true")
    capture.add_argument("--session")
    capture.add_argument("--since", default="7d")
    capture.add_argument("--dry-run", action="store_true")
    worker = commands.add_parser("_capture", help=argparse.SUPPRESS)
    worker.add_argument("run_id")
    hook = commands.add_parser("hook", help="Handle agent lifecycle events (normally installed automatically)")
    hook.add_argument("agent", choices=["codex", "claude"])
    hook.add_argument("event")
    hook.add_argument("--no-worker", action="store_true", help=argparse.SUPPRESS)
    hook.add_argument("--ellie-managed", action="store_true", help=argparse.SUPPRESS)
    history = commands.add_parser("backfill", help="Capture historical sessions after confirmation")
    history.add_argument("--since")
    history.add_argument("--limit", type=int)
    history.add_argument("--agent", choices=["codex", "claude"])
    history.add_argument("--yes", action="store_true")
    commands.add_parser("doctor", help="Check tools, integrations, session formats, and store health")
    return root


def set_config(service, key, value):
    if key not in DEFAULTS:
        raise ValueError("unknown config key: " + key)
    if isinstance(DEFAULTS[key], int):
        try:
            value = int(value)
        except ValueError:
            raise ValueError(f"{key} must be an integer") from None
        if value < (0 if key in {"log_limit", "brief_preselect"} else 1):
            raise ValueError(f"{key} is out of range")
    choices = {"agent": {"codex", "claude"}, "capture": {"auto", "ask", "off"}, "extract_with": {"same", "codex", "claude"}}
    if key in choices and value not in choices[key]:
        raise ValueError("invalid value for " + key)
    if key == "backfill_default_since" and not re.fullmatch(r"[1-9][0-9]*[dhw]", value):
        raise ValueError("time windows use a positive count followed by d, h, or w")
    service.store.update_local("config", lambda data: data.update({key: value}))
    return value


def dispatch(service, options, agent_args):
    command = options.command or "status"
    if command == "_capture":
        from .capture import drain_job
        result = drain_job(service.store, options.run_id)
        print(json.dumps(result, ensure_ascii=False))
        return int(result["capture"] == "failed")
    if command == "start":
        from .launch import start
        return start(service, options, agent_args)
    if command == "config":
        if options.key is None:
            print(json.dumps(service.config, indent=2))
        elif options.value is None:
            if options.key not in DEFAULTS:
                raise ValueError("unknown config key: " + options.key)
            print(service.config[options.key])
        else:
            print(set_config(service, options.key, options.value))
        return 0
    if command == "projects":
        for project in service.store.list_projects():
            print(f"{project}  {len(service.store.list_memories(project))} memories  {len(service.store.list_memories(project, True))} archived")
        return 0
    if command == "reindex":
        print(f"Indexed {service.index.reindex()} items.")
        return 0
    project = service.project()
    summaries = service.store.read_local("state").get("capture_summaries", {}).get(project, [])
    if summaries and not (command == "brief" and options.json):
        messages = service.store.update_local("state", lambda data: data.get("capture_summaries", {}).pop(project, []))
        for message in messages:
            print(message)
    if command == "status":
        status = service.status(project)
        print("Project: " + project)
        print("Repo: " + str(service.store.resolve_project(Path.cwd())[1]))
        for memory in status["memories"]:
            marker = "*" if memory["name"] in status["last_used"] else " "
            print(f"{marker} {memory['name']}  {memory['description']}  {memory['updated']} · {memory['updated_by']}")
        if not status["memories"]:
            print("No workstreams yet. Create one with ellie new NAME.")
        print(f"{status['archived_count']} archived memories")
        print(f"{status['uncaptured_sessions']} uncaptured sessions" + (" — run ellie capture" if status["uncaptured_sessions"] else ""))
        health = status["capture_health"]
        print(f"Last saved: {health['last_saved'] or 'never'} · {health['pending']} pending · {health['failed']} failed" + (" · PAUSED" if health['paused'] else ""))
    elif command == "privacy":
        print(json.dumps(service.privacy(project, options.action, options.conversation, options.archives), indent=2))
    elif command == "conversations":
        data = service.conversations(project)
        if options.json:
            print(json.dumps(data, ensure_ascii=False))
        else:
            for record in data["conversations"]:
                print(f"{record['id']} · {record['title']} · {record['agent']} · {len(record['items'])} items · {record['capture']}")
    elif command == "timeline":
        print(json.dumps(service.timeline(project, anchor=options.anchor, conversations=options.conversations), ensure_ascii=False, indent=2))
    elif command == "new":
        service.create(project, options.name, options.description, options.goal, options.done_when)
        print("Created " + options.name)
    elif command == "show":
        if re.fullmatch(r"[DRFQN][0-9]+", options.name) or ":" in options.name:
            print(service.get(project, [options.name])["items"][0]["text"], end="")
        else:
            print(service.store.read_memory(project, options.name).render(), end="")
    elif command == "edit":
        editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") or ("notepad" if os.name == "nt" else "vi")
        service.store.edit_memory(project, options.name, shlex.split(editor, posix=os.name != "nt"))
    elif command == "log":
        service.log(project, options.name, options.text, options.kind)
    elif command in {"archive", "restore"}:
        service.store.move_memory(project, options.name, command == "archive")
    elif command == "import":
        service.store.import_memory(project, options.file, options.name, options.description)
        print("Imported " + options.name)
    elif command == "link":
        service.store.link(Path.cwd(), options.project)
        print("Linked to " + options.project)
    elif command == "recall":
        types = options.types.split(",") if options.types else None
        hits = service.recall(project, options.query, types, options.n, options.include_superseded, options.all_projects, conversations=options.conversations)["items"]
        for hit in hits:
            prefix = hit["project"] + ":" if options.all_projects else ""
            print(f"{prefix}{hit['id']} · {hit['title']} · {hit['date']} · {hit['status'] or hit['outcome']} · {hit['memory']}\n  {hit['snippet']}")
    elif command == "brief":
        selection = select_history(service, project, options.task, interactive=False if options.json else None, conversations=options.conversations)
        context = render_briefing(service, project, selection)
        print(json.dumps({"project": project, "memories": selection.memories, "ids": selection.ids, "briefing": context}, ensure_ascii=False) if options.json else context)
    elif command == "capture":
        from .capture import plan_jobs, process_job, start_background
        jobs, errors = plan_jobs(service.store, project, since=options.since, session_id=options.session)
        failed = bool(errors)
        for error in errors:
            print("ellie: " + error, file=sys.stderr)
        for job in jobs:
            if options.dry_run:
                print(f"Would capture {job['agent']} {job['session_id']} for {project}")
                continue
            if service.store.read_pending(job["run_id"]):
                service.store.update_pending(job["run_id"], lambda data: data.update({"session_id": job["session_id"]}))
            else:
                service.store.write_pending(job["run_id"], job)
            if options.wait:
                result = process_job(service.store, job["run_id"])
                if result["capture"] == "failed":
                    print("ellie: " + result["error"], file=sys.stderr)
                    failed = True
                else:
                    print(result.get("summary", result["capture"]))
            else:
                start_background(service.store, job["run_id"])
                print("ellie: capturing " + job["session_id"] + " in background")
        if not jobs and not errors:
            print("No uncaptured sessions.")
        return int(failed)
    elif command == "backfill":
        from .backfill import backfill
        return backfill(service, project, since=options.since, limit=options.limit, agent=options.agent, yes=options.yes)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    agent_args = []
    if "--" in argv:
        position = argv.index("--")
        argv, agent_args = argv[:position], argv[position + 1:]
    try:
        options = parser().parse_args(argv)
        if agent_args and options.command != "start":
            raise ValueError("arguments after -- are only supported by ellie start")
        if options.command == "where":
            print(ellie_home())
            return 0
        if options.command == "ui":
            from .ui import run
            from .store import FileStore
            return run(FileStore(), port=options.port, open_browser=not options.no_open)
        if options.command == "messages":
            from .history import format_messages, read_messages
            from .history_search import find_conversations
            from .store import FileStore
            store = FileStore()
            cwd = options.cwd.expanduser() if options.cwd else Path.cwd()
            if not cwd.is_dir():
                raise ValueError("Repository folder does not exist: " + str(cwd))
            project, _ = store.resolve_project(cwd)
            conversation = options.conversation
            if options.list or not conversation or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", conversation):
                matches = find_conversations(store, project, conversation or "", codex_homes=options.codex_home)
                rows = matches["conversations"]
                if options.list or not conversation or len(rows) != 1:
                    if options.json:
                        print(json.dumps(matches, ensure_ascii=False, indent=2))
                    else:
                        for row in rows:
                            print(f"{row['id']} · {row['agent']} · {row['total']} messages · {row['updated']}\n  {row['preview']}")
                        if not rows:
                            print("No matching conversations in the configured profiles. Use --codex-home PATH for a custom Codex profile.")
                    for warning in matches["warnings"]:
                        print("ellie: " + warning, file=sys.stderr)
                    if conversation and not options.list:
                        print("ellie: Choose a conversation ID from the matches above." if rows else "ellie: No matching conversation found.", file=sys.stderr)
                        return 1
                    return 0
                conversation = rows[0]["id"]
            data = read_messages(store, project, conversation, branch=options.branch,
                                 offset=options.offset, limit=options.limit, codex_homes=options.codex_home)
            print(json.dumps(data, ensure_ascii=False, indent=2) if options.json else format_messages(data, plain=options.plain), end="\n")
            if options.plain:
                for warning in data["warnings"]:
                    print("ellie: " + warning, file=sys.stderr)
            return 0
        if options.command == "mcp":
            from .mcp_server import main as mcp
            return mcp()
        if options.command == "hook":
            from .hooks import handle
            from .store import FileStore
            payload = json.loads(sys.stdin.read(2_000_001))
            print(json.dumps(handle(FileStore(), options.agent, options.event, payload, start_worker=not options.no_worker), ensure_ascii=False))
            return 0
        if options.command == "install":
            from .install import install
            installed = install(codex=options.codex, claude=options.claude)
            print("Installed Ellie for " + ", ".join(installed))
            if "Claude Code" in installed:
                print('Tip: add "mcp__ellie" to permissions.allow in Claude settings to skip approval prompts.')
            print("Lifecycle hooks registered. Restart your agent; review and trust Ellie in Codex /hooks.")
            return 0
        if options.command == "uninstall":
            from .install import uninstall
            uninstall()
            print("Removed Ellie agent integration. Project memories are intact.")
            return 0
        if options.command == "doctor":
            from .doctor import run
            from .store import FileStore
            return run(FileStore())
        if options.command == "reindex":
            from .index import Index
            from .store import FileStore
            store = FileStore()
            try:
                index = Index(store)
            except sqlite3.DatabaseError as exc:
                if not any(word in str(exc).lower() for word in ("not a database", "malformed", "no such module")):
                    raise
                store.quarantine_index()
                index = Index(store)
            with index:
                print(f"Indexed {index.reindex()} items.")
            return 0
        service = MemoryService()
        try:
            return dispatch(service, options, agent_args)
        finally:
            service.close()
    except BrokenPipeError:
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        return 0
    except KeyboardInterrupt:
        print("ellie: interrupted", file=sys.stderr)
        return 130
    except (OSError, ValueError, TypeError, KeyError, EOFError, sqlite3.Error) as exc:
        print("ellie: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
