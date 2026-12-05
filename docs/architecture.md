# Ellie architecture

Ellie is a local memory layer shared by Codex and Claude Code. It saves useful
decisions, results, findings, questions, current state, and next steps so a new
conversation can pick up earlier work.

There are two save paths: an agent can explicitly save an item through MCP,
or a background worker can extract useful information from a conversation.
Both save to the same project memory.

This page explains the current implementation. The [original v1 specification](../spec.md)
defines the starting design; [DECISIONS.md](../DECISIONS.md) records subsequent
choices, and the [user guide](guide.md) covers commands and setup.

## The complete picture

[![Horizontal Ellie architecture diagram with color-coded paths for memory tools, automatic capture, and browsing](images/architecture.svg)](images/architecture.svg)

Read left to right: **mint** is the direct memory-tool path, **amber** is
automatic capture, and **blue** is browsing and search. Both save paths meet at
Store; Markdown and conversation records hold the durable knowledge, while
SQLite is the rebuildable search cache. Open the image to inspect it at full
size.

<details>
<summary>Editable Mermaid diagram</summary>

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "system-ui, sans-serif", "fontSize": "16px", "primaryColor": "#e8f8f3", "primaryTextColor": "#163e36", "primaryBorderColor": "#64b49d", "lineColor": "#708399"}, "flowchart": {"curve": "basis", "nodeSpacing": 32, "rankSpacing": 48}}}%%
flowchart LR
    Agent["Codex or Claude Code"]
    User["You in a terminal"]
    Browser["Your browser"]

    Agent -->|"memory tools"| MCP["MCP server"]
    User --> CLI["Ellie CLI"]
    MCP --> Service["MemoryService"]
    CLI --> Service

    Agent -->|"session and tool events"| Hooks["Lifecycle hooks"]
    Hooks --> Queue["Durable capture jobs on disk"]
    Queue --> Worker["Background capture worker"]
    Native["Native conversation files<br/>(read-only input)"] --> Worker
    Worker -->|"headless model call"| Engine["User's codex exec or claude -p"]
    Engine -->|"JSON output"| Merge["Validate JSON<br/>merge and deduplicate"]

    Service -->|"read and save"| Store["Store interface<br/>FileStore implementation"]
    Merge --> Store
    Store --> Markdown["Markdown memories<br/>authoritative content"]
    Store --> Records["Conversation records<br/>provenance and checkpoints"]
    Markdown -.->|"derived from saved content"| Index["SQLite search cache<br/>rebuildable"]
    Service -->|"search"| Index

    Browser --> Dashboard["Local read-only dashboard"]
    Dashboard -->|"read"| Store
    Dashboard -->|"search"| Index

    classDef direct fill:#e8f8f3,stroke:#64b49d,color:#163e36,rx:12,ry:12
    classDef capture fill:#fff3df,stroke:#d8a553,color:#624010,rx:12,ry:12
    classDef storage fill:#f0ebff,stroke:#a08acd,color:#402c65,rx:12,ry:12
    classDef browse fill:#eaf3ff,stroke:#81a9dd,color:#24446b,rx:12,ry:12
    class Agent,User,MCP,CLI,Service direct
    class Hooks,Queue,Worker,Native,Engine,Merge capture
    class Store,Markdown,Records storage
    class Browser,Dashboard,Index browse
```

</details>

Solid arrows show calls or data flow; routine read responses are omitted.
Dashed blue connectors show searches; the dashed purple connector shows the
cache derived from saved Markdown. The index code reads memory through Store.
The editable Mermaid version uses a dotted connector only for cache derivation.
The CLI also exposes operational commands such as capture, install, and doctor;
those use their own modules rather than going through MemoryService.

These boxes are components and local processes, not independently deployed
backend services. Each MCP server or ordinary memory CLI command creates its
own MemoryService. Capture workers are separate background Python processes;
the optional dashboard has its own loopback HTTP server.

## 1. Explicit saves: the agent already knows what matters

For example, you say: **"Save why we chose SQLite."**

1. Codex or Claude calls Ellie's `decide` MCP tool with the choice,
   alternatives, tradeoff, and reason.
2. MemoryService checks the destination, conversation binding, and privacy
   policy, then calls Store.
3. FileStore locks the relevant data and saves the item to Markdown using an
   atomic replacement. Conversation records associate the item with its source
   chat.
4. The search index synchronizes with the saved memory.

Ellie does not start another model call for this path: the agent supplies the
structured information. Other tools save findings, results, questions, and
handoffs in the same way. A handoff records current state and next steps.

## 2. Automatic capture: extract useful memory in the background

For example, you finish a coding turn without explicitly asking to save it.

1. A trusted native lifecycle hook observes activity. Hooks also supply the
   current conversation ID and startup context or picker instructions.
2. The hook writes or updates a durable job through Store and starts a worker
   when needed. It does not run the extraction model inside the hook.
3. The worker reads the native conversation through the agent adapter. For
   automatic checkpoints it processes new activity after the last successful
   byte cursor, in bounded chunks.
4. The extraction module invokes the user's installed `codex exec` or
   `claude -p`. It supplies extraction instructions, relevant existing memory,
   and the conversation input. Full-session capture can use a native history
   fork; automatic checkpoints use filtered transcript chunks.
5. Ellie validates the returned JSON against its schema and checks referenced
   memories and items. Invalid output gets one corrective retry.
6. Merge rules deduplicate items, preserve source attribution, and protect newer
   explicit handoffs. FileStore saves memory and successful source checkpoints.
7. More chunks or new activity keep the job pending. A failed job remains on
   disk for retry; a completed job is removed from the queue.

Automatic checkpoints normally batch activity with a 120-second interval.
Stop, SessionEnd, PreCompact, and Interrupt events request processing immediately,
but model execution still happens asynchronously. A durable job can outlive the
chat that created it.

The worker owns the capture orchestration, while extraction, validation, and
merge are functions it calls. They are shown separately to explain their roles.
The [capture guide](guide.md#how-capture-works) covers retries and configuration.

## 3. Retrieving memory: bring the right history into a new chat

The agent calls `status` and `conversations` to discover available context.
`load` returns a briefing containing the selected memory, current state, and
next steps. `recall` searches saved knowledge; `get` retrieves full items.

Ordinary project searches use the SQLite cache, with FTS5 when available and
a LIKE fallback. Searches restricted to selected conversations use their saved
item versions through Store, so unrelated or newer chat content is excluded.

The dashboard reads the same Store and search code. It displays saved memory
and capture metadata without loading that memory into an agent. Refreshing the
page reads saved state; it does not initiate an extraction or update an open
agent's context. The dashboard can maintain the derived search cache while
remaining read-only for memory and capture jobs.

Opening **Your messages** is a separate explicit read. The shared
[history reader](../src/ellie/history.py) resolves that conversation's native
Codex or Claude files, verifies the project, follows bounded Codex parent
prefixes, and filters user text. If native sources are missing, it reads the
permitted selected archives through Store. The CLI and dashboard use the same
reader and export formatter. History never enters the ordinary snapshot or
memory index; source and gap metadata accompany paginated messages and exports.

The server also caches parsed Markdown documents using Store-provided file
versions, reloading only changed files. Each request reads fresh conversation
and capture metadata and rebuilds its selected view, so the cache preserves
conversation restrictions and reflects external edits.

## How projects, workstreams, conversations, and items relate

| Concept | What it represents | Example |
| --- | --- | --- |
| Project | A repository's memory namespace, usually identified by its normalized Git remote. | `github.com/example/demo-api` |
| Workstream | A named area of work with its own goal, state, and next steps. Shared facts can live in `project.md`. | `sign-in` |
| Conversation | One native Codex or Claude chat, with source attribution and capture checkpoints. | A chat investigating sign-in retries. |
| Item | An individual decision, result, finding, question, or note. IDs are unique within the project. | `D7`: use exponential backoff. |

**A conversation is the source of memory, not the memory's title.** A workstream
can receive items from multiple conversations, and a conversation can contribute
to more than one workstream. Source records preserve which chat contributed
each item and its saved version.

Selecting past conversations controls what an agent can read. Binding the
current conversation to workstreams controls where it writes. These are
separate choices: selecting no past chats does not disable saving new work.
An existing context selection is not widened automatically.

## What lives on disk

The default root is `~/.ellie`, outside the user's repositories. `ELLIE_HOME`
can relocate it.

```text
~/.ellie/
  projects/<project-id>/
    project.md                 # Shared project memory
    memories/<workstream>.md   # Goals, state, next steps, and items
    archive/<workstream>.md    # Archived workstreams
    sessions/index.json        # Conversation sources, versions, and checkpoints
    sessions/*.jsonl.gz        # Optional filtered conversation archives
  extraction.md                # Extraction guidance override, if present
  .local/
    index.db                   # Rebuildable SQLite search cache
    pending/<run-id>.json      # Durable unfinished capture jobs
    locks/, jobs/, workers/    # Coordination between processes
    logs/                      # Background worker logs
    config.json                # Device configuration
    privacy.json               # Capture/privacy controls
    paths.json, state.json     # Folder associations and device-local state
```

Markdown is authoritative for current memory content. Conversation records
hold provenance, selected context snapshots, and successful source checkpoints.
SQLite accelerates search and can be rebuilt; it is not the only copy of memory.

Store is the backend boundary used by memory operations. FileStore implements
it with local files, locks, and atomic writes. A future cloud Store could
implement that interface without replacing the MCP tool contract; cloud sync
is not part of the current implementation.

## Understanding capture status

| State | Meaning |
| --- | --- |
| `pending` / queued | A durable job is waiting, batching activity, or has more chunks to process. |
| `running` | A worker has started processing the job. |
| `done` | The processed checkpoint completed successfully. More activity may still require capture. |
| `failed` | An attempt failed. Its error and job remain available for retry. |
| `paused` | A privacy policy blocks the queued capture, including conversation exclusion. |
| `skipped` | A full-session capture was too short to extract. |

The current dashboard combines queued and running into one label. Its pending
count includes all unfinished jobs, including failed jobs, so `1 pending · 1
failed` can represent one job. A clear queue alone does not prove that hooks
have observed every conversation. Fully caught up means the successful source
checkpoint matches the current native transcript and no chunks remain.

## Where to find the implementation

| Responsibility | Modules |
| --- | --- |
| Agent tools and terminal commands | [mcp_server.py](../src/ellie/mcp_server.py), [cli.py](../src/ellie/cli.py) |
| Shared memory operations and context rules | [service.py](../src/ellie/service.py), [conversations.py](../src/ellie/conversations.py) |
| Durable storage and lossless Markdown | [store.py](../src/ellie/store.py), [model.py](../src/ellie/model.py), [paths.py](../src/ellie/paths.py) |
| Search and ranking | [index.py](../src/ellie/index.py) |
| Hooks, jobs, checkpoints, and merge | [hooks.py](../src/ellie/hooks.py), [capture.py](../src/ellie/capture.py) |
| Model invocation and output validation | [extract.py](../src/ellie/extract.py), [validation.py](../src/ellie/validation.py), [schema.json](../src/ellie/resources/schema.json) |
| Native session discovery and CLI flags | [agents/codex.py](../src/ellie/agents/codex.py), [agents/claude.py](../src/ellie/agents/claude.py) |
| Startup picker and briefing | [launch.py](../src/ellie/launch.py), [briefing.py](../src/ellie/briefing.py), [preview.py](../src/ellie/preview.py) |
| Local dashboard | [ui.py](../src/ellie/ui.py), [UI assets](../src/ellie/resources/ui) |
| Conversation messages and export | [history.py](../src/ellie/history.py), [history.js](../src/ellie/resources/ui/history.js) |
| Setup, diagnostics, and historical capture | [install.py](../src/ellie/install.py), [doctor.py](../src/ellie/doctor.py), [backfill.py](../src/ellie/backfill.py) |
| Capture privacy and text filtering | [privacy.py](../src/ellie/privacy.py), [redact.py](../src/ellie/redact.py) |

The runtime uses Python's standard library only. Model calls use CLI subscription
authentication, not API keys managed by Ellie. Those CLIs can send extraction
input to their model providers; local memory storage does not mean local model
execution. Ellie reads native source transcripts without modifying them, and
its application paths do not edit the user's repository.
