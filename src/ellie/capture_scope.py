"""Authorize a complete extraction against its source and write bindings."""

from __future__ import annotations

from .conversations import selected_items


def capture_context(store, project: str, config: dict) -> dict:
    """Intersect queued permissions with live permissions; never widen either."""
    live = store.read_sessions(project).get(config.get("current_session"), {})
    result = dict(config)
    for key in ("bound_memories", "context_conversations"):
        original, current = config.get(key), live.get(key)
        if original is not None and (not isinstance(original, list) or any(not isinstance(value, str) for value in original)):
            raise ValueError("capture has an invalid " + key)
        if current is not None and (not isinstance(current, list) or any(not isinstance(value, str) for value in current)):
            raise ValueError("capture has an invalid live " + key)
        if original is None:
            result[key] = list(current) if current is not None else None
        elif current is None:
            result[key] = list(original)
        else:
            result[key] = [value for value in original if value in current]
    return result


def capture_item_ids(store, project: str, config: dict) -> set[str] | None:
    """IDs a capture may reuse; None means history is unrestricted."""
    context = capture_context(store, project, config)
    selected = context.get("context_conversations")
    if selected is None:
        return None
    current = context.get("current_session")
    sources = list(dict.fromkeys([*selected, *([current] if current in store.read_sessions(project) else [])]))
    return {item.id for _, item in selected_items(store, project, sources)}


def check_capture_scope(store, project: str, value: dict, target: str, config: dict | None = None) -> None:
    """Require both the extraction's scope and the latest live binding to allow it."""
    config = config or {}
    current = config.get("current_session")
    sessions = store.read_sessions(project)
    policies = [config, sessions.get(current, {})] if current else [config]
    destinations = [(target, "target_memory")]
    references = []
    for key in ("decisions", "results", "findings", "questions", "notes"):
        for item in value[key]:
            destination = "project" if key == "findings" and item["scope"] == "project" else item["memory"] or target
            destinations.append((destination, key))
            if key == "decisions":
                references.extend((id, "supersedes") for id in item["supersedes"])
    references.extend((item["id"], "resolved_questions") for item in value["resolved_questions"])
    for policy in policies:
        bound = policy.get("bound_memories")
        if bound is not None:
            if not isinstance(bound, list) or any(not isinstance(name, str) for name in bound):
                raise ValueError("capture has an invalid workstream binding")
            writable = {"project", *bound}
            for name, kind in destinations:
                if name not in writable:
                    raise ValueError(kind + " is outside the conversation's bound workstreams")
        selected = policy.get("context_conversations")
        if selected is not None:
            if not isinstance(selected, list) or any(not isinstance(id, str) for id in selected):
                raise ValueError("capture has an invalid conversation selection")
            sources = list(dict.fromkeys([*selected, *([current] if current in sessions else [])]))
            allowed = {item.id for _, item in selected_items(store, project, sources)}
            for id, kind in references:
                if id not in allowed:
                    raise ValueError(kind + " reference is outside the selected conversations: " + id)
        if bound is not None:
            for id, kind in references:
                if store.get_item(project, id)[0] not in writable:
                    raise ValueError(kind + " reference is outside the conversation's bound workstreams: " + id)
