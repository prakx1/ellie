"""On-demand, read-only user-message history, independent of model extraction."""

from __future__ import annotations

import json
import hashlib
from collections import defaultdict, deque
from pathlib import Path
import re
import zlib

from .agents import claude, codex, session_id
from .conversations import validate_id
from .paths import validate_project
from .privacy import policy
from .redact import redact

MAX_BYTES = 32 * 1024 * 1024
MAX_LINE = 4 * 1024 * 1024
NOTICE = "Available persisted messages only. Private text and common credentials are filtered; missing records cannot be recovered."
INJECTED = ("<environment_context>", "<instructions>", "# AGENTS.md", "# Repository instructions", "<skill>")


def _user_text(text, warnings):
    """Remove client-injected context and keep only answers from question replies."""
    stripped = text.lstrip()
    if stripped.startswith(INJECTED):
        return ""
    if stripped.startswith("<send_user_message_question_reply>"):
        match = re.fullmatch(r"<send_user_message_question_reply>\s*(.*?)\s*</send_user_message_question_reply>\s*",
                             stripped, re.DOTALL)
        try:
            replies = json.loads(match[1]) if match else None
            if not isinstance(replies, list) or not all(isinstance(reply, dict)
                    and isinstance(reply.get("answer"), str) for reply in replies):
                raise ValueError("Invalid answers")
            return "\n".join(reply["answer"] for reply in replies)
        except ValueError:
            warnings.append("An unreadable question answer was omitted; history may have gaps.")
            return ""
    return text


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [block["text"] for block in content if isinstance(block, dict)
                 and block.get("type") in {"text", "input_text"} and isinstance(block.get("text"), str)]
        if any(isinstance(block, dict) and block.get("type") in {"image", "input_image", "image_url"} for block in content):
            parts.append("[Image attachment]")
        return "\n".join(parts)
    return ""


def _codex_roots(homes=()):
    return list(dict.fromkeys(path.expanduser().resolve() for path in [codex.root(), *map(Path, homes)]))


def _codex_paths(homes=()):
    return sorted({path for root in _codex_roots(homes) for folder in ("sessions", "archived_sessions")
                   for path in (root / folder).glob("**/rollout-*.jsonl")})


def _source_project(store, cwd, cache):
    if cwd not in cache:
        cache[cwd] = store.resolve_project(Path(cwd))[0]
    return cache[cwd]


def _codex_source(store, project, path, homes=(), project_cache=None):
    resolved = path.resolve()
    if not any(resolved.is_relative_to(root / folder) for root in _codex_roots(homes)
               for folder in ("sessions", "archived_sessions")):
        raise ValueError("Session path is outside the Codex session directories")
    meta = codex.metadata(path)
    cache = {} if project_cache is None else project_cache
    if "subagent" in str(meta.get("source", "")).lower() or _source_project(store, meta["cwd"], cache) != project:
        raise ValueError("Session is outside this project")
    return {"path": path, "agent": "codex", "id": session_id(path.stem[-36:]), "meta": meta,
            "version": path.stat().st_mtime_ns}


def _native_sources(store, project, conversation=None, record=None, homes=()):
    """Read project-verified headers, including uncaptured local conversations."""
    record = record or {}
    candidates = []
    project_cache = {}
    tokens = {conversation, record.get("source_history_id", conversation), *record.get("source_checkpoints", {})}
    for agent, paths, root in (("codex", _codex_paths(homes), None),
                               ("claude", claude.paths(), claude.root())):
        for path in paths:
            try:
                if conversation and not any(token in path.name for token in tokens if isinstance(token, str)):
                    continue
                if root is not None and not path.resolve().is_relative_to(root.resolve() / "projects"):
                    continue
                with path.open("rb") as stream:
                    if agent == "codex":
                        source = _codex_source(store, project, path, homes, project_cache)
                        meta = source["meta"]
                        logical = meta.get("id", meta.get("session_id"))
                        if conversation and logical != conversation:
                            continue
                    else:
                        meta = {}
                        used = 0
                        for _ in range(100):
                            line = stream.readline(MAX_LINE)
                            used += len(line)
                            if not line or used > MAX_BYTES:
                                break
                            try:
                                row = json.loads(line)
                            except ValueError:
                                continue
                            if not isinstance(row, dict):
                                continue
                            if row.get("sessionId") == path.stem and row.get("cwd") and not row.get("isSidechain"):
                                meta = row
                                break
                        logical = session_id(path.stem)
                    if not meta.get("cwd") or _source_project(store, meta["cwd"], project_cache) != project:
                        continue
                    if conversation and logical != conversation:
                        continue
                physical = session_id(path.stem[-36:])
                candidates.append({"path": path, "agent": agent, "id": physical, "conversation": logical, "meta": meta,
                                   "version": path.stat().st_mtime_ns})
            except (OSError, ValueError, TypeError, AttributeError):
                continue
    return sorted(candidates, key=lambda source: (source["version"], source["id"]), reverse=True)


def _native_candidates(store, project, conversation, record, homes=()):
    try:
        session_id(conversation)
    except ValueError:
        return []
    return _native_sources(store, project, conversation, record, homes)


def _project_messages(lines, agent, conversation, physical, warnings, *, budget=None, origin=0, excluded=(), occurrences=None):
    events, fallback = [], []
    budget = budget if budget is not None else [MAX_BYTES]
    position = origin
    occurrences = defaultdict(int) if occurrences is None else occurrences
    for number, line in enumerate(lines):
        record_position = position
        position += len(line)
        budget[0] -= len(line)
        if budget[0] < 0 or len(line) > MAX_LINE:
            warnings.append("History exceeds the read limit; only the available prefix is shown.")
            break
        try:
            row = json.loads(line)
        except (ValueError, UnicodeError):
            warnings.append("Incomplete or malformed session records were omitted; history may have gaps.")
            continue
        if not isinstance(row, dict):
            continue
        if agent == "codex" and row.get("type") == "session_meta":
            meta = row.get("payload", {})
            if not isinstance(meta, dict) or meta.get("id", meta.get("session_id")) not in {conversation, physical}:
                raise ValueError("Transcript metadata belongs to a different conversation")
            if meta.get("id", meta.get("session_id")) in excluded:
                raise ValueError("This ancestor conversation is excluded")
        stamp = row.get("timestamp", "")
        stamp = stamp if isinstance(stamp, str) else ""
        identity, text, target = None, "", events
        if agent == "claude":
            if row.get("sessionId") != conversation or row.get("type") != "user" or row.get("isMeta") or row.get("isSidechain"):
                continue
            message = row.get("message")
            if not isinstance(message, dict):
                continue
            content = message.get("content")
            if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                continue
            text, identity = _text(content), row.get("uuid")
        else:
            payload = row.get("payload")
            if not isinstance(payload, dict):
                continue
            if row.get("type") == "event_msg" and payload.get("type") == "user_message":
                text, identity = _text(payload.get("message")), payload.get("id")
            elif row.get("type") == "event_msg" and payload.get("type") == "item_completed":
                item = payload.get("item")
                if isinstance(item, dict) and item.get("type") == "UserMessage":
                    text, identity = _text(item.get("content")), item.get("id")
            elif row.get("type") == "response_item" and payload.get("type") == "message" and payload.get("role") == "user":
                text, identity, target = _text(payload.get("content")), payload.get("id"), fallback
        text = _user_text(text, warnings)
        if text:
            safe = redact(text)
            fallback_id = f"{physical}:{record_position}"
            if not identity and stamp:
                # Old Codex replay records have no message IDs. Match identical
                # persisted records across inherited histories, while preserving
                # multiple genuine occurrences within each history.
                fingerprint = hashlib.sha256(json.dumps([agent, stamp, safe], ensure_ascii=True).encode()).hexdigest()
                key = (fingerprint, target is fallback)
                fallback_id = f"record-{fingerprint}:{occurrences[key]}"
                occurrences[key] += 1
            target.append([number, {"id": str(identity or fallback_id), "role": "user",
                                   "timestamp": stamp, "text": safe}, identity])
    # Pair event/response representations by ID or identical timestamp + content.
    # Keep fallback-only turns and preserve occurrences of repeated user input.
    by_id, by_content, paired = defaultdict(deque), defaultdict(deque), set()
    for index, (_, message, identity) in enumerate(events):
        if isinstance(identity, str):
            by_id[identity].append(index)
        if message["timestamp"]:
            by_content[message["timestamp"], message["text"]].append(index)
    for order, message, identity in fallback:
        options = by_id.get(identity, deque()) if isinstance(identity, str) else deque()
        while options and options[0] in paired:
            options.popleft()
        if not options:
            options = by_content.get((message["timestamp"], message["text"]), deque())
            while options and options[0] in paired:
                options.popleft()
        if options:
            index = options.popleft()
            paired.add(index)
            events[index][0] = min(events[index][0], order)
        else:
            events.append([order, message, identity])
    return _dedupe(message for _, message, _ in sorted(events, key=lambda event: event[0]))


def _dedupe(messages):
    seen, result = set(), []
    for message in messages:
        key = (message["id"], message["timestamp"], message["text"])
        if key not in seen:
            seen.add(key)
            result.append(message)
    return result


def _native_lines(path, end=None):
    with path.open("rb") as stream:
        remaining = path.stat().st_size if end is None else end
        while remaining > 0:
            line = stream.readline(min(MAX_LINE + 1, remaining))
            if not line:
                break
            remaining -= len(line)
            yield line


def _native_messages(store, project, source, warnings, *, budget=None, end=None, seen=None, parents=(), excluded=(), homes=()):
    budget = budget if budget is not None else [MAX_BYTES]
    seen = set() if seen is None else seen
    if source["id"] in seen or len(seen) >= 50:
        warnings.append("Cyclic or excessive parent history was omitted.")
        return []
    seen.add(source["id"])
    result = []
    base = source["meta"].get("history_base") if source["agent"] == "codex" else None
    if base:
        try:
            parent_id = session_id(base["thread_id"])
            bound = base["end_byte_offset"]
            parent_path = next(path for path in _codex_paths(homes) if path.stem.endswith(parent_id))
            if isinstance(bound, bool) or not isinstance(bound, int) or not 0 < bound <= parent_path.stat().st_size:
                raise ValueError("Invalid parent boundary")
            parent = _codex_source(store, project, parent_path, homes)
            if parent_id in excluded or parent["meta"].get("id", parent["meta"].get("session_id")) in excluded:
                raise ValueError("Parent history is excluded")
            result.extend(_native_messages(store, project, parent, warnings, budget=budget, end=bound,
                                           seen=seen, parents=parents, excluded=excluded, homes=homes))
        except (StopIteration, KeyError, TypeError, OSError, ValueError):
            matching = next((i for i, parent in enumerate(parents) if isinstance(base, dict)
                and parent.get("thread_id") == base.get("thread_id")
                and parent.get("end_byte_offset") == base.get("end_byte_offset")), None)
            if matching is not None and base.get("thread_id") not in excluded:
                logical = source["meta"].get("id", source["meta"].get("session_id"))
                result.extend(_archived_parents(store, project, logical, parents[matching:], warnings, budget, excluded))
                warnings.append("A native parent prefix is unavailable; its permitted archive was used where available.")
            else:
                warnings.append("A parent session prefix is unavailable or excluded; earlier messages may be missing.")
    logical = source["meta"].get("id", source["meta"].get("session_id")) if source["agent"] == "codex" else source["meta"]["sessionId"]
    result.extend(_project_messages(_native_lines(source["path"], end), source["agent"], logical, source["id"], warnings, budget=budget, excluded=excluded))
    return _dedupe(result)


def _archived_parents(store, project, conversation, parents, warnings, budget, excluded):
    result = []
    for parent in reversed(parents):
        if not parent.get("archive") or parent.get("thread_id") in excluded:
            warnings.append("An archived parent prefix is unavailable or excluded.")
            continue
        try:
            result.extend(_project_messages(store.iter_archive_lines(project, parent["archive"], MAX_LINE),
                "codex", conversation, parent["thread_id"], warnings, budget=budget, excluded=excluded))
        except (OSError, EOFError, ValueError, KeyError, zlib.error):
            warnings.append("An archived parent prefix is missing, excluded or unreadable.")
    return result


def _archive_messages(store, project, conversation, record, warnings, excluded):
    physical = record.get("source_history_id", conversation)
    parts = list(record.get("archive_parts", []))
    archive = record.get("archive")
    if archive and not any(part.get("archive") == archive for part in parts):
        parts.append({"archive": archive, "start": 0, "end": 0})
    def same_history(part):
        identity = re.search(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", part.get("archive", ""))
        return identity is None or identity.group() == physical
    parts = [part for part in parts if same_history(part)]
    # Initial full captures precede the incremental ledger. Derive only the exact
    # same-session base filename, never scan unrelated archives in the directory.
    for part in list(parts):
        name = part.get("archive", "")
        base = re.sub(r"_part-[0-9]+-[0-9]+(?=\.jsonl\.gz$)", "", name)
        if base != name and part.get("start", 0) and not any(p.get("start", 0) == 0 for p in parts):
            parts.append({"archive": base, "start": 0, "end": part["start"]})
    result, names, budget, covered = [], set(), [MAX_BYTES], 0
    occurrences = defaultdict(int)
    # The registry is the authority for which exact ancestor prefixes are allowed.
    result.extend(_archived_parents(store, project, conversation, record.get("ancestry", []), warnings, budget, excluded))
    for part in sorted(parts, key=lambda part: (part.get("start", 0), -part.get("end", 0))):
        name = part.get("archive")
        if not name or name in names:
            continue
        names.add(name)
        if part.get("end", 0) and part["end"] <= covered:
            continue
        if part.get("start", 0) > covered:
            warnings.append("Some archived transcript ranges are missing.")
        try:
            result.extend(_project_messages(store.iter_archive_lines(project, name, MAX_LINE),
                "claude" if record.get("agent") == "claude-code" else record.get("agent", "codex"),
                conversation, physical, warnings, budget=budget, origin=part.get("start", 0),
                excluded=excluded, occurrences=occurrences))
            covered = max(covered, part.get("end", 0))
        except (OSError, EOFError, ValueError, zlib.error):
            warnings.append("An archived transcript is missing or unreadable; history may have gaps.")
        if budget[0] < 0:
            break
    return _dedupe(result)


def read_messages(store, project: str, conversation: str, *, offset: int = 0, limit: int | None = 50,
                  branch: str | None = None, codex_homes=()) -> dict:
    validate_project(project)
    validate_id(conversation)
    if branch is not None:
        session_id(branch)
    if not isinstance(offset, int) or offset < 0 or limit is not None and (not isinstance(limit, int) or not 1 <= limit <= 200):
        raise ValueError("offset must be nonnegative; limit must be between 1 and 200")
    record = store.read_sessions(project).get(conversation)
    privacy = policy(store, project)
    if conversation in privacy["excluded"]:
        raise ValueError("This conversation is excluded from history viewing")
    candidates = _native_candidates(store, project, conversation, record or {}, codex_homes)
    warnings = []
    if candidates:
        source = next((candidate for candidate in candidates if candidate["id"] == branch), None) if branch else candidates[0]
        if source is None:
            raise ValueError("The selected branch is unavailable in this conversation")
        agent, physical, kind = source["agent"], source["id"], "native"
        if len(candidates) > 1:
            warnings.append("This conversation has multiple physical histories. Only the selected branch and its parent prefixes are shown.")
        messages = _native_messages(store, project, source, warnings,
            parents=(record or {}).get("ancestry", []) if privacy["archives"] != "off" else (),
            excluded=privacy["excluded"], homes=codex_homes)
    else:
        if record is None:
            raise FileNotFoundError("Conversation history is unavailable in this project")
        agent, physical, kind = record.get("agent", "unknown"), record.get("source_history_id", conversation), "unavailable"
        if branch and branch != physical:
            raise ValueError("The selected branch is unavailable in this conversation")
        warnings.append("The native session is unavailable. Archives may contain only part of the conversation.")
        messages = []
        if privacy["archives"] == "off":
            warnings.append("Archive access is disabled by this project's privacy setting.")
        else:
            messages = _archive_messages(store, project, conversation, record, warnings, privacy["excluded"])
            if messages:
                kind = "archive"
        if not messages:
            warnings.append("No user messages are available from the permitted sources.")
    stop = len(messages) if limit is None else offset + limit
    return {"project": project, "conversation": conversation, "agent": agent, "source": kind,
            "branch": physical, "total": len(messages), "offset": offset,
            "branches": [{"id": candidate["id"]} for candidate in candidates],
            "notice": NOTICE,
            "next_offset": stop if stop < len(messages) else None, "warnings": list(dict.fromkeys(warnings)),
            "messages": messages[offset:stop]}


def format_messages(data: dict, *, plain: bool = False) -> str:
    if plain:
        return "\n\n".join(f"{data['offset'] + i + 1}.\n{message['text']}"
                           for i, message in enumerate(data["messages"]))
    header = ["Your messages · " + data["conversation"], "Project: " + data["project"],
              "Source: " + data["source"] + " · Branch: " + data["branch"],
              f"Showing {len(data['messages'])} of {data['total']} available messages", data["notice"]]
    header.extend("Warning: " + warning for warning in data["warnings"])
    messages = [f"[{data['offset'] + i + 1}] {message['timestamp'] or 'Timestamp unavailable'}\n{message['text']}"
                for i, message in enumerate(data["messages"])]
    return "\n".join(header) + "\n\n" + "\n\n".join(messages)
