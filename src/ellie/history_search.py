"""Explicit, read-only discovery of chats by their user-authored messages."""

import re

from .history import _native_messages, _native_sources, read_messages
from .paths import validate_project
from .privacy import policy
from .redact import redact


def find_conversations(store, project, query="", *, codex_homes=()):
    """List native and registered chats; a query matches words in one user message."""
    validate_project(project)
    if not isinstance(query, str) or len(query) > 1000:
        raise ValueError("Conversation search is limited to 1000 characters")
    terms = re.findall(r"\w+", query.casefold())
    if query.strip() and not terms:
        raise ValueError("Use words or a conversation ID to search")
    privacy = policy(store, project)
    records = store.read_sessions(project)
    sources = {}
    for source in _native_sources(store, project, homes=codex_homes):
        if source["id"] not in privacy["excluded"]:
            sources.setdefault(source["conversation"], source)
    conversations, warnings = [], []
    for id in dict.fromkeys([*sources, *records]):
        if id in privacy["excluded"]:
            continue
        record = records.get(id, {})
        source = sources.get(id)
        problems = []
        if source:
            try:
                messages = _native_messages(store, project, source, problems,
                    parents=record.get("ancestry", []) if privacy["archives"] != "off" else (),
                    excluded=privacy["excluded"], homes=codex_homes)
            except (OSError, ValueError):
                warnings.append(id + ": Native history changed or became unreadable during discovery.")
                continue
            agent, kind = source["agent"], "native"
            updated = source["meta"].get("timestamp", "")
        else:
            data = read_messages(store, project, id, limit=None, codex_homes=codex_homes)
            messages, problems = data["messages"], data["warnings"]
            agent, kind = data["agent"], data["source"]
            updated = record.get("last_observed", record.get("started", ""))
        updated = updated if isinstance(updated, str) else ""
        warnings.extend(id + ": " + problem for problem in problems)
        matches = [message for message in messages
                   if all(term in message["text"].casefold() for term in terms)]
        id_match = id.casefold().startswith(query.strip().casefold())
        if terms and not id_match and not matches:
            continue
        preview = (matches or messages or [{"text": record.get("title", "History unavailable")}])[0]["text"]
        conversations.append({"id": id, "agent": agent, "source": kind, "total": len(messages),
                              "updated": updated, "preview": redact(" ".join(preview.split()))[:180]})
    conversations.sort(key=lambda row: (row["updated"], row["id"]), reverse=True)
    return {"project": project, "conversations": conversations, "warnings": list(dict.fromkeys(warnings))}
