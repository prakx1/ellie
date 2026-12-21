<div align="center">

# Ellie 🐘

**Carry forward what matters.**

Local project memory for **Codex CLI** and **Claude Code**.

[Website](https://prakx1.github.io/ellie/) · [Try the interactive demo](https://prakx1.github.io/ellie/#demo) · [Watch the 30-second walkthrough](https://github.com/prakx1/ellie/releases/download/v0.5.0/ellie-demo.mp4)

[Quickstart](#quickstart) · [Features](#features) · [Your prompts](#extract-your-prompts) · [Dashboard](#the-dashboard) · [User guide](docs/guide.md)

</div>

Working on checkout and catalog search in the same repo? Pick the checkout
decision from Codex and the payment tests from Claude Code. Start your next
chat with those two conversations and leave the catalog work out.

[![Ellie demo showing two payment chats selected and catalog search left out](docs/images/ellie-picker.gif)](https://prakx1.github.io/ellie/#demo)

[Try the picker in your browser](https://prakx1.github.io/ellie/#demo) with fictional data.
Select **Checkout retries** and **Payment tests** to see the four items your next chat would receive.
No installation or local chat access is needed for the demo.

**Local Markdown · Python 3.10+ · Zero runtime dependencies · Your existing CLI login**

![Ellie dashboard showing goals, current state, next steps, and saved items for a fictional demo project](docs/images/dashboard-overview.png)

*Your project's goals, current state, next steps, and saved knowledge in one place.*

All screenshots use fictional demo projects (`demo-store`, `demo-api`, and `demo-empty`) with sample
memory. Names, timestamps, and capture statuses are illustrative.

## Features

| Feature | What you get |
| --- | --- |
| 🐘 **Memory across agents** | Save context with Codex and load it in Claude Code, or the other way around, for the same project. |
| 🔄 **Automatic capture** | With trusted hooks enabled, background checkpoints extract useful knowledge as you work. Ask for a handoff to save state and next steps immediately. |
| 🎯 **Choose your context** | Load one conversation, combine several, or start fresh. Conversation-only selection excludes other chats and unrelated shared summaries. |
| 🧵 **Parallel workstreams** | Keep separate goals, current state, and next steps for tasks running in different chats. |
| 💡 **Decisions with reasons** | Keep alternatives, the chosen approach, tradeoffs, and why. Record failed attempts, findings, and open questions too. |
| 🔎 **Search and task briefings** | Find saved decisions, results, findings, and questions, or assemble relevant context for your next task. |
| 🖥️ **A local dashboard** | A light workspace with searchable projects, clear summary counts, conversation previews, and capture health. |
| 💬 **Your conversation messages** | Open a Codex or Claude conversation, read your messages in order, copy them, or export text/JSON directly from local session files. |
| 📝 **Readable, editable storage** | Markdown is the source of truth. The search index is rebuildable, and memory lives outside your repository. |
| 🔒 **Saving controls** | Pause saving, exclude a conversation, mark private text, or disable future transcript archives. |

Memory storage and search run locally. Extraction uses your installed
`codex exec` or `claude -p`, its existing login, and its configured model provider.
No separate API key or hosted memory service is needed. Extraction consumes your
CLI plan's normal usage.

## Quickstart

You need Git, [uv](https://docs.astral.sh/uv/getting-started/installation/), and
Codex CLI or Claude Code installed and signed in. Ellie requires Python 3.10+;
uv can download it during installation.

### 1. Install and connect your agents

```sh
git clone https://github.com/prakx1/ellie.git
cd ellie
uv tool install --python 3.10 .
ellie install
ellie doctor
```

`uv tool install` installs the executable. `ellie install` registers the MCP
tools and automatic capture hooks for Codex, plus Claude Code when detected.
Use `ellie install --codex` or `ellie install --claude` to choose one explicitly.

**Restart your agent after setup.** In Codex, open `/hooks` and review and trust
Ellie's commands. Automatic capture needs enabled, trusted hooks. Keep the
installation running until it finishes; Ctrl-Z suspends it.

### 2. Work in your project as usual

```sh
cd /path/to/your-project
codex
# Or: claude
```

Send your normal first message. When saved context exists, Ellie's instructions
ask the agent to offer a memory picker in its first reply:

```text
Ellie 🐘 — Which memory should I use?
0) Start fresh — no past memory
1) Conversation: Make sign-in reliable across browsers · Codex · 4 items
   State: PKCE login and bounded retries are working
   Next: Add sign-in retry metrics
2) Workstream: checkout-retries · Prevent duplicate charges
m) More choices
```

Choose the context you need and continue your task. The picker is rendered by
the agent after your first message; its appearance can vary. A new project with
no saved context skips the picker. For a terminal picker before launch, run
`ellie start codex` or `ellie start claude` instead.

You can also ask directly:

> Use Ellie for this project. Create a workstream called `auth-refactor`, bind
> this conversation to it, and save important decisions and findings as we work.

### 3. Leave a useful handoff

With capture set to `auto` (the default), trusted hooks queue background review
as you work. For an immediate save through the agent's memory tools, say:

> Save an Ellie handoff with the current state, what we learned, and next steps.

Use separate workstreams for parallel tasks. In a later session, select the
relevant conversation or workstream to continue, including when switching agents.

### 4. See what Ellie remembers

In another terminal:

```sh
ellie ui
```

Open [127.0.0.1:8767](http://127.0.0.1:8767/) if your browser does not open
automatically. **Keep that terminal running.** The dashboard runs separately
from capture; saving does not require an open browser.

Need another install method or an existing-install upgrade?
See the [installation guide](docs/guide.md#install).

## Extract your prompts

Find what you told your agent and copy it as a numbered list, ready to reuse.
Search by words from your messages, or choose a conversation ID.

From your project terminal:

```sh
ellie messages                              # list local conversations
ellie messages "checkout retries" --plain    # find by words from your messages
ellie messages CONVERSATION_ID --plain       # numbered messages, ready to copy
ellie messages CONVERSATION_ID --json
```

[![Sample Ellie terminal output: find the checkout-retries conversation by topic and export four numbered user prompts](docs/images/prompt-export-cli.svg)](docs/images/prompt-export-cli.svg)

*Actual CLI output from a fictional `demo-store` chat. Click to view at full size.*

If several chats match, Ellie lists previews and asks you to choose an ID.
Use `--cwd /path/to/repo` from another folder, and `--codex-home /path/to/profile`
for a separate Codex profile.

In the UI, open **Conversations → Your messages**, then choose **Copy all messages**
or **Export numbered text**. Both include all available messages across pages.

<details>
<summary>See the sample conversation in the dashboard</summary>

[![Ellie message viewer showing numbered fictional checkout prompts with Copy all messages, Export numbered text, and Export JSON controls](docs/images/conversation-prompts.png)](docs/images/conversation-prompts.png)

*A fictional `demo-store` conversation in the local dashboard.*

</details>

History loads when opened, even if extraction is pending or failed. The viewer
reads native Codex/Claude files first, then permitted Ellie archives, and shows
warnings for unavailable history. Private text and common credentials are filtered.

See [message history and export](docs/guide.md#your-messages-and-export) for
branch selection, pagination, privacy controls, and availability limits.

## Choose the context for your next task

A **workstream** groups the goal, state, and next steps for a task. A
**conversation** identifies the chat that produced a piece of memory. You can
use selected past conversations as context while writing new memory to a new
workstream.

```sh
ellie conversations
ellie start codex --from-conversation CONVERSATION_ID --new follow-up
ellie start claude --pick-conversations
ellie start codex --no-history --new fresh-task
```

Repeat `--from-conversation` to combine sources. Selected conversations stay
selected when you search or load memory; unrelated chats remain excluded.
In chat, say “Use only conversation ID for context, and create a new workstream
called NAME.”

To search before starting:

```sh
ellie recall 'token refresh'
ellie brief 'add retry metrics' --conversation CONVERSATION_ID
ellie start --about 'token refresh'
```

See [all context-selection options](docs/guide.md#selecting-context), including
mixing workstreams, loading individual items, and previewing a startup prompt.

## The dashboard

See what a conversation is about, choose what to reuse, and inspect the
reasoning behind each saved item. Click either screenshot to view it at full size.

| Choose your context | Keep the reasoning |
| :---: | :---: |
| [![Conversation selector with a fictional checkout conversation selected and a startup command for a new workstream](docs/images/conversation-selection.png)](docs/images/conversation-selection.png) | [![Saved decision with retry alternatives, chosen approach, tradeoff, reasoning, and source conversation](docs/images/decision-detail.png)](docs/images/decision-detail.png) |
| Select specific chats and copy a startup command for a new task. | Open a decision to see what was chosen, why, and where it came from. |

Use the moon or sun in the top bar to switch between light and
[forest dark mode](docs/images/dashboard-dark.png). Your browser remembers the
choice for that dashboard address. Hover over a relative time for its exact date
and, when available, the time of day.

The workspace uses color-coded memory cards, project initials, and a
searchable project sidebar. It adapts to phones and supports keyboard navigation
between views. Conversation cards show what each chat covered, its current state,
and what comes next. Prompts are numbered across pages for easier copying.

The dashboard includes project switching, goals/state/next steps, ranked search,
type and workstream filters, archived items, conversation history, and activity.
It refreshes every 15 seconds while visible and shows the last memory save
separately from the last extraction.

The viewer does not edit memory or launch agents. Its startup command is copied
for you to run in your project's terminal. The server binds only to this machine.
Use `ellie ui --port 0` if the default port is busy.

[Dashboard usage and troubleshooting →](docs/guide.md#browse-your-memory)

## How memory gets saved

1. **Work normally.** Installed, trusted hooks track the current conversation
   and queue checkpoints while you work and at turn/session boundaries.
2. **Extract useful context.** A background worker reviews new transcript
   content through your CLI using isolated, read-only extraction settings.
3. **Keep structured memory.** Ellie validates the output, deduplicates items,
   links them to their source, and preserves decisions, results, findings,
   questions, and handoff state in Markdown outside the repo. Oversized
   transcript records use resumable pieces so capture can progress through long
   messages; failed pieces resume from the last saved checkpoint.
4. **Bring it into the next session.** Choose a workstream or specific source
   conversations through chat, the launcher, or a command copied from the UI.

Agents can also save directly through MCP tools during a session. Background
capture is asynchronous: `ellie status` shows saved times, pending work, and
failures. Failed jobs remain available for an explicit retry with
`ellie capture --wait`.

To bring older sessions into memory, preview them with `ellie backfill`; Ellie
asks for confirmation before extraction uses your CLI plan.

[Capture details, retries, and limitations →](docs/guide.md#how-capture-works)

## Your files, your controls

Memory is stored under `~/.ellie` by default; set `ELLIE_HOME` to choose another
location. Ellie does not modify your project repository. You can inspect or
edit the Markdown and rebuild search with `ellie reindex`.

```sh
ellie privacy pause
ellie privacy resume
ellie privacy exclude CONVERSATION_ID
ellie privacy --archives off
```

Wrap sensitive text in `<private>...</private>` to filter it from future
Ellie-owned memory and extraction input. Privacy controls apply to future
saving; they do not erase existing data or change your agent's own transcript.
Extraction still sends context through your configured CLI/model provider.

[Privacy and archive controls →](docs/guide.md#privacy-and-save-status)

## Everyday commands

Run project commands from the project you are working on.

| Command | Use it to… |
| --- | --- |
| `ellie status` | Check saved memory and capture health. |
| `ellie start codex` / `ellie start claude` | Choose memory before launching an agent. |
| `ellie new NAME --goal '…' --done-when '…'` | Create a workstream with a clear goal. |
| `ellie conversations` | Find the conversations behind a project's memory. |
| `ellie messages 'TOPIC' --plain` | Find a chat and copy just your numbered messages. |
| `ellie recall 'QUERY'` | Search saved knowledge. |
| `ellie brief 'TASK'` | Assemble relevant context for a task. |
| `ellie ui` | Open the local dashboard. |
| `ellie capture --wait` | Capture uncaptured sessions and explicitly retry pending jobs. |
| `ellie backfill` | Preview and capture older sessions after confirmation. |
| `ellie doctor` | Diagnose setup, session formats, and store health. |

The [full command reference](docs/guide.md#commands) also covers editing,
archiving, imports, timelines, project linking, configuration, and uninstalling.

## Upgrade

From your Ellie checkout:

```sh
git pull --ff-only
uv tool install --force --reinstall --python 3.10 .
ellie install
ellie doctor
```

Run both the package update and `ellie install`, then restart your agents and
review any changed Codex hooks. Updating the executable alone does not refresh
agent integration. Existing memories and unrelated settings are preserved.

## Documentation and verification

- [Architecture and design](docs/architecture.md) — component diagram, explicit saves, automatic capture, retrieval, and storage.
- [User guide](docs/guide.md) — detailed setup, workflows, commands, configuration, and troubleshooting.
- [Verification report](QA_REPORT.md) — test results across Python versions, capture regressions, browser checks, and remaining live-provider checks.
- [v1 specification](spec.md) and [acceptance review](ACCEPTANCE.md) — the design and original acceptance results.
- [Report an issue](https://github.com/prakx1/ellie/issues) — include `ellie --version`, the agent version, and relevant diagnostics with private data removed.

Recorded verification was performed on macOS. Authenticated provider extraction
and public PyPI publishing remain separate checks; install from this repository
using the commands above. Development uses temporary agent profiles and memory
stores; see the [development guide](docs/guide.md#troubleshooting-and-development).

## License

Ellie is available under the [MIT License](LICENSE).
