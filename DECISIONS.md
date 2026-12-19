# Decisions

## Light workspace refresh (0.5.0, 2026-12-19)

- Follow the owner's chosen direction: a lighter workspace with warm green
  accents. Use system fonts, packaged CSS and existing DOM rendering; add no
  frontend build, remote assets, or runtime dependencies.
- Keep the existing Store, HTTP routes, capture behavior and conversation scope
  rules. Sidebar project search only filters navigation. Summary counts retain
  their project/conversation/archive meaning; workstream and type filters apply
  to the item list. Empty and failed-capture notices stay explicit.
- Make conversation cards useful at a glance: topic coverage, agent, saved-item
  count, current state and next steps; put IDs/workstreams behind details.
  Number message cards continuously across pages and preserve full-history copy
  and export behavior. Center detail dialogs and retain Escape/focus return.
- Provide keyboard tabs, visible focus, a skip link, reduced motion and mobile
  layouts. Check with synthetic sessions and an isolated Chrome profile. An
  optional Playwright unittest is a development check, not an Ellie dependency.
- Refresh public screenshots using only fictional demo projects. The owner
  deferred live provider verification, usage accounting and benchmarking;
  this UI milestone does not resume those tasks or change private installations.

## Resumable oversized capture records (0.4.4, 2026-12-18)

- Preserve complete-record batching for ordinary transcript rows. When one
  projected row exceeds the available CLI input budget, send consecutive JSON
  fragment envelopes with source identity, character ranges and a final marker.
  Each envelope fits the same whole-input budget, including context and schema
  retry space. Guidance identifies fragments as incomplete historical data.
- Apply privacy filtering and the existing media/duplicate projection to the
  complete row before splitting it. Split at Unicode character boundaries and
  account for JSON escaping in the actual UTF-8 envelope size. Concatenating
  fragment text exactly reconstructs the projected row; ordinary text is not
  summarized, truncated or skipped by the chunker.
- Keep the raw byte cursor at the last completed JSONL boundary until every
  piece of a large row succeeds. Persist a character continuation, source and
  projection hashes in the physical source's checkpoint. This metadata contains
  no transcript text. Old checkpoints without a continuation remain valid.
  Failed attempts retain the previous successful piece, including after restart.
- Validate source identity on resume and recheck a fragment's source bytes after
  extraction, before merging or acknowledging progress. Changed rows or invalid
  continuation state stop with an explicit error. Appending later rows remains
  valid. Project, binding, exclusion and pause checks still apply between pieces.
- Write archive ranges only for completed raw records, retaining each physical
  source's own last archive while a row is unfinished. Archives reconstruct the
  original source with the existing privacy filtering; fragment envelopes are
  model input only. Keep the Store interface unchanged.
- Have `capture --wait` use the existing worker drain loop so an acquired queued
  job processes its remaining pieces. Extra pieces consume extra CLI calls.
  This replaces the earlier intentional oversized-record failure in the 0.3.7
  and lifecycle-hook decisions below. Nonincremental native forks, separate
  cross-agent size limits, and unavailable transcripts retain their existing
  behavior; this change does not replay the owner's private capture queue.

## Searchable numbered message export (0.4.3, 2026-12-15)

- Extend the existing read-only message viewer with an explicit CLI catalog and
  topic/ID-prefix search, including native chats that have no Ellie registry
  entry. Search user-authored messages in the newest physical history and its
  permitted ancestor prefixes. Multiple matches return previews and require an
  ID; never select a conversation because its registry entry happened to exist.
- Keep project ownership verified against native metadata. `--cwd` selects the
  repository and repeatable `--codex-home` adds explicit profile roots for this
  invocation. Preserve the usual environment overrides. Do not search arbitrary
  home directories, evaluate repository launchers or change profile settings.
  Cache project resolution per cwd within one discovery request.
- Normalize structured question replies to their answers before redaction and
  event/response pairing. Omit injected skill/instruction blocks in both Codex
  formats, retain repeated user input, and warn when an answer cannot be parsed.
- Preserve the existing annotated text and JSON formats. Add `--plain` for
  numbered messages with coverage warnings on stderr. Dashboard Copy all messages
  fetches every available message from the pinned branch and current selection;
  numbered text downloads use the same renderer. Existing bounds and exclusions
  still apply. Reading history does not load it into the agent's memory context.

## Capture reference isolation (0.4.2, 2026-12-14)

- Treat supersedes and resolved_questions as writes to their referenced items,
  requiring both selected-source membership and a writable owning workstream
  (or shared project memory). Selected history in an unbound workstream is
  read-only to automatic capture; bind it for writing before changing its items.
  The current conversation's items remain available under a strict selection.
- Intersect queued permissions with the latest session binding when building
  context. Never widen either. Mark writable memories in the extraction prompt.
  If permissions narrow during a model call, retain the job and abort that run
  without retrying the stale prompt.
- Validate the whole output before creating a target memory or writing content,
  then repeat authorization at merge using the extraction snapshot, refreshed
  job, and current binding. Direct merge callers receive the same checks.
  Authorization failures use the existing correction retry when the binding
  itself has not changed; rejected batches leave Markdown content unchanged.
- Scope deduplication to authorized IDs, including the existing recent-write
  retry path. Matching an unselected item's title must create a fresh item,
  rather than attach that item's historical content to the current conversation.
  Add IDs created earlier in the batch to the allowed set to preserve retry and
  repeated-item idempotence. FileStore enforces this filter under its write lock.
- Use the existing Store interface and a small shared capture_scope module.
  Live MCP semantics and capture-queue recovery are outside this change.

## Empty project counts and foreign hook cwd (0.4.1, 2026-12-08)

- A Codex tool hook can carry a visited repository's cwd while referencing a
  conversation created elsewhere. Validate the bounded native session header
  before binding or queuing: the logical/physical source ID must match, and
  both cwd values must resolve to the same project. Ignore mismatches without
  store writes. Do not reassign or extract a foreign conversation into the
  visited repository. Same-remote clones and subfolders remain valid.
- Header verification reads at most 64 KiB, rather than scanning the session
  body. Growing or partially written message records do not delay binding.
- When no project was explicitly selected, choose a recently updated project
  with active saved items, then one with archived items, then an empty project.
  An explicit project choice always wins, including an empty project.
- Keep the cards scoped to that project and its selected conversation/archive
  visibility. Label them as project totals and saved items; explain zeros due
  to empty projects, archived-only items, or selected conversation context.
  Do not manufacture counts or widen context to fill the cards.
- Existing mismatched jobs and empty registrations are retained for inspection;
  the fix prevents new invalid bindings and does not migrate private history,
  retry models, delete user memory, or silently clear failed work.

## On-demand conversation messages (0.4.0, 2026-12-05)

- Read native Codex and Claude files locally for an explicitly requested
  conversation, verifying project identity from native metadata. Reuse the
  existing root overrides. Viewing and export do not depend on extraction,
  call a model, persist another copy, or mutate agent files or repositories.
- Use Ellie archives through Store only when native history is unavailable.
  The registry selects archives and exact inherited parent prefixes; derive
  only the same-session base archive when an initial full capture precedes
  incremental parts. Do not concatenate unrelated files or parallel branches.
- Keep physical Codex histories selectable. Default to the newest modified
  matching native file, disclose alternatives, and pin subsequent page/export
  requests to the selected branch. Honor the parent byte boundary.
- Match replayed legacy records using their timestamp, filtered content and
  occurrence number, preserving repeated prompts within a history. Pair Codex
  event/response representations by native ID or matching timestamp/content;
  retain fallback-only turns when formats are mixed.
- Filter private text and credentials on every output path. Exclusions block
  viewing; archives-off disables archive fallback. Explicit native viewing
  remains read-only when archives are off or capture is paused.
- Share one reader across CLI and dedicated same-origin dashboard endpoints.
  Load 50 messages per page; export all available messages. Enforce a 32 MiB
  read budget and 4 MiB record limit, and disclose missing/partial history.
  Leave ordinary snapshots, memory briefings, MCP source selection and memory
  search unchanged. No additional SQLite cache is needed for this first view.

## Dashboard scaling (0.3.8, 2026-12-03)

- Resolve a document's name once when parsing its items. Recomputing it for
  each item repeatedly split the whole Markdown file and made large files
  expensive to read. Parsing/rendering semantics stay lossless.
- Keep a per-server cache of parsed viewer documents keyed by the existing
  Store memory versions. FileStore obtains those versions from file metadata,
  without parsing Markdown. The Store interface is unchanged.
- Build detailed payloads only for the selected project. Other projects need
  sidebar metadata/counts. Reuse unchanged parsed files and evict removed ones;
  detect external edits, moves, and newly registered projects each request.
- Cache neither final responses nor source selections. Conversation registries,
  pending jobs, privacy policy, and save state are read afresh per request, with
  repeated reads shared only within that request. Selection filtering still
  runs on the server before returning content.
- Serialize cache refreshes across HTTP threads. This remains a read-only
  dashboard optimization, with no new runtime dependency or repository write.

## Physical history and extraction checkpoints (0.3.7, 2026-11-26)

- Codex rollout filenames can identify different physical branches with the
  same logical chat ID in their metadata. Preserve the logical ID for bindings
  and memory provenance; use the physical UUID for native forks, ancestry cycle
  checks, archive filenames, launcher snapshots and checkpoint bookkeeping.
  Explicit transcript paths select a branch; genuine launcher ambiguity still
  requires a choice. Backfill jobs retain their discovered source path.
- Store successful checkpoints per physical source within a conversation's
  existing registry record. A cursor without matching source identity, outside
  the file, or inside a record restarts from zero. This favors deduplicated
  replay over silently skipping new branch activity. Legacy cursor migration
  requires separately verified archive/source agreement; never guess from
  byte length alone. Existing saved items are not moved between projects.
- The installed Codex CLI limits the entire turn/start input to 1048576
  characters. Budget checkpoints within that limit after reserving instructions,
  selected memory context, transcript framing and a bounded schema correction.
  Keep offsets in original source bytes. Replace inline binary images and opaque
  encrypted reasoning and internal compaction replay metadata with explicit
  placeholders; keep the replacement message history. Replace a parsed command
  only when it exactly duplicates a retained command. Keep ordinary text/code
  intact. Truly oversized text records remain explicit, retryable failures.
  Filtered archives retain the full original data when archiving is enabled;
  the model projection never changes source files or archive contents.
- Keep all changes behind the existing Store interface. Private operational
  recovery, local backups and normal CLI authentication remain separate from
  synthetic tests using temporary profiles and unauthenticated loopback models.

## Capture jobs after project identity changes (0.3.6, 2026-11-25)

- A Git remote can appear or change during a native chat. New hook jobs include
  both project and session in their key. Existing session-only jobs are reused
  while their project still matches, avoiding duplicate jobs after upgrading.
- Persist a fresh current-project job before retiring an idle older job for
  the exact same agent, session, cwd and transcript. Keep active workers locked
  to their original job; their generation cannot acknowledge the replacement.
  Do not copy item IDs, handoff markers, retry counters or source selections
  across project namespaces. Use the current conversation's binding instead.
- Never merge old saved memories automatically. Paused/excluded capture and an
  archives-off policy cannot be bypassed by changing the project's identity.
  Keep the original transcript/project check and recheck identity after model
  extraction, before merging, to reject a change during an in-flight call.
- These operations use the existing Store boundary and device-local locks.
  No agent configuration, Git remote or project repository is rewritten.

## Full verification and Markdown state integrity (0.3.5, 2026-11-22)

- Add a real Codex regression using an unauthenticated loopback SSE responder.
  It exercises the exact extraction command, strict schema, output files and
  ephemeral/native-fork history without real profiles or external model calls.
  This exposed the missing --skip-git-repo-check needed for temporary working
  directories. Read-only sandbox and disabled tools/MCP remain in place.
- Filter pending backfill jobs by the requested agent, not just discovery.
  An unrelated agent's retry must not make a successful filtered run fail.
- Preview labels skip Markdown section headings and read their actual content.
  Summary writers strip redundant wrapper headings, nest other headings safely
  and close unfinished fences. Explicit summary replacement also removes stale
  duplicates from older writers. Parsing without mutation remains lossless;
  original per-conversation snapshots remain readable.
- Keep authenticated provider/model quality checks separate from deterministic
  CLI/protocol tests. A real CLI with canned local responses is stronger than a
  fake executable for configuration/startup coverage, but does not prove a live
  model's judgment or the recovery of the user's existing private capture jobs.

## Codex extraction transport and fresh reads (0.3.4, 2026-11-21)

- Codex validates transport configuration even for disabled MCP servers.
  --ignore-user-config removes transport definitions, so the old enabled=false
  overrides created invalid server entries. CLI dotted override keys also do
  not interpret quoted path segments as TOML key syntax. Use one inline TOML
  map with exact server names, enabled=false and an inert transport command
  pointing to a nonexistent file in the extraction directory. This keeps
  external MCP servers disabled without changing the user's configuration.
- A real Codex mcp list regression validates generated overrides with temporary
  profiles, including hyphens, dots and quote characters. It requires no model
  or authentication. Fake extraction tests continue checking read-only mode,
  no API key, disabled servers, merging and durable failure/retry behavior.
- status is inventory/health, not a task briefing. Hook/install guidance now
  requires a fresh load when answering latest-progress questions, preserving
  the existing conversation selection. Parallel saves do not automatically
  replace context an agent has already loaded. Operational diagnosis remains
  read-only; real failed jobs are not retried as a development verification.

## Explain memory contents before selection (0.3.3, 2026-11-21)

- A renamed label alone does not tell the user what a conversation covers.
  Catalogs now include a bounded description, up to three saved topics, and
  saved state/next step. Chat/terminal pickers and dashboard cards display them.
  Agent instructions require visible previews even when native choice controls
  hide descriptions. A native label and item count are insufficient.
- Derive previews from a conversation's own saved goal, useful summary, item
  snapshots and state. Ignore generic completion summaries. Use saved item
  titles when no summary exists, and state when only a handoff exists. Never
  use the opening chat message as the topic or invent a description when no
  useful content is saved. Legacy items can provide titles when historical
  snapshots are unavailable; existing historical-version warnings still apply.
- Previews read through Store without rewriting old memory or calling a model.
  They never borrow a workstream's newer global state for an older conversation.
  Shared-project picker metadata stays general rather than exposing its item
  titles before selection. Existing source bindings and frozen choice mappings
  remain unchanged. An already displayed picker requires a new chat to refresh.

## Conversation labels (2026-11-21)

- The live picker screenshot confirmed the first-reply menu works in Codex,
  but exposed that a casual opening message outranked a saved session summary.
  Conversation catalogs now prefer the existing handoff/capture summary and
  use the opening message only until a summary exists. This changes labels
  across chat pickers, CLI, MCP and the dashboard through list_conversations.
- Derive labels when reading instead of rewriting stored conversations. Old
  captures improve without a migration, changed IDs, or another model call;
  the strict extraction schema remains unchanged. Previously displayed menus
  retain their frozen numbers and labels until a new chat is started.

## Memory picker in ordinary chats (2026-11-21)

- Opening Codex/Claude normally should require no Ellie command in the chat.
  A new unselected session supplies a numbered catalog and asks the agent to
  show it on its first reply to the user's normal message, then wait. A native
  choice control is optional; a numbered text list is the portable fallback.
  Hooks do not open an interactive menu or cause an unsolicited model turn.
- Before selection, the hook supplies catalog labels, not old item bodies or
  shared item titles. Conversation choices use a strict source filter; Start
  fresh uses conversations=[]. Named workstreams retain their existing ordinary
  load semantics. Explicit first-message selections bypass the question.
- The bounded catalog is frozen through Store in the current session registry
  until bind/load records an explicit selection. Parallel saves cannot silently
  renumber displayed choices. A More choice reaches the full catalog; empty
  automatic chat destinations and archived workstreams are omitted.
- bind/load marks context_selected and removes the temporary picker. Launcher
  selections and legacy existing bindings skip the prompt on resume. If there
  is no saved context at startup, the chat proceeds without a later interruption.
- Updated installed instructions and MCP initialization guidance reinforce the
  same behavior. Rendering remains the agent's responsibility; subprocess tests
  verify hook output and scope preservation, not a live model's compliance.

## Conversation selection and automatic capture (approved 2026-11-19)

- The user approved automatic hooks, incremental capture, startup context,
  timeline retrieval, visible capture health, and privacy controls, then added
  project-scoped conversation selection at item granularity. This extends the
  original v1 spec; its text remains unchanged.
- A workstream is a write destination. A conversation is a source of knowledge.
  They are separate concepts: one workstream can contain many conversations,
  and a repo-wide finding can retain its originating conversation in project.md.
- Explicit source selection is strict. Load, recall, get, timeline, startup,
  and dashboard views exclude unselected and unattributed content, including
  the latest global summary sections. Per-session bindings keep parallel chats
  separate and add only the current conversation's own new work to its context.
- sessions/index.json keeps item provenance and historical item/summary
  snapshots through Store. Markdown remains the current document; historical
  snapshots prevent later resolutions or supersedes leaking into an older
  selected conversation. Dedupe retains each contributing conversation. Legacy
  source fields/registries are supported, but missing old versions cannot be
  reconstructed retroactively and are labelled as such.
- Hooks persist metadata and a coalescing job before returning; model work runs
  in a separate CLI child. Checkpoints default to 120 seconds and flush on Stop,
  PreCompact, Interrupt (Codex), and SessionEnd. Worker/source locks, generation
  acknowledgements, and byte cursors protect parallel and resumed sessions.
- Incremental extraction uses fresh ephemeral CLI runs over filtered new source
  records plus only the bound historical context, avoiding reprocessing the full
  transcript. Records are paged at complete JSONL boundaries, with immutable
  gzip parts whose byte ranges reconstruct the captured session (before privacy
  filtering). Parent prefixes remain separately archived. A single oversized
  record fails clearly and leaves its job pending rather than silently dropping
  it. Hook checkpoints can capture useful work after one human prompt; manual
  v1 backfill retains its fewer-than-two-prompts skip rule.
- Private blocks (including nested/unclosed blocks) are removed from future
  Ellie content and owned archive text before persistence/model invocation.
  New capture archives also redact common credential patterns. Unchanged safe
  records retain their exact bytes. The upstream agent transcript and old raw
  archives remain untouched. Filtered manual captures use a fresh CLI instead
  of resuming private source history. Pause/exclude retain existing data and
  pending jobs; they stop future capture and agent writes. Archive mode can be
  filtered or off, with filtered as the new default.
- User-level Codex hooks.json and Claude settings.json are changed narrowly and
  backed up; repo-local hooks are never written. Commands use a quoted absolute
  interpreter. Uninstall removes only exact Ellie-owned handlers. Codex hooks
  were stable/enabled in the installed CLI under a temporary profile; native
  trust review remains the user's choice, never bypassed by the installer.

- The dashboard's source selection is read-only and generates a quoted startup
  command. Its server filters item text and global summaries before returning
  the selected view; it does not rely only on hiding cards in JavaScript.
  A separate catalog lets the user choose sources without changing bindings in
  other active chats. Project switching clears the source filter.
- Agent content calls without session_id fail once bindings exist, rather than
  silently escaping a conversation restriction. Status/catalog/privacy remain
  available for setup. CLI browsing and the local viewer stay user-controlled.
- Dedupe and delayed capture acknowledgement preserve existing historical item
  snapshots; they cannot copy another conversation's later answer/status into
  the earlier snapshot. Worker liveness checks require the owned heartbeat lock
  as well as a live PID. Explicit retry includes incremental jobs even while
  the original conversation is still open.
- Browser preview remains unavailable (untrusted/missing privileged bridge).
  Temporary jsdom tests exercise UI interactions against real isolated HTTP
  endpoints; this is DOM verification, not visual browser verification. The
  test library lives outside the repo and adds no runtime/test-suite dependency.

## Step 0 compatibility decisions (approved 2026-11-18)

The user approved proceeding after Step 0. `spec.md` remains unchanged.
See `STEP0.md` for evidence and verification limits.

- Strengthen extraction isolation to exclude inherited write-capable tools,
  MCP servers, and hooks. An empty Codex MCP table does not clear servers;
  disable them explicitly or use a verified isolated configuration.
- Unwrap Claude's `structured_output` envelope before schema validation.
- Support legacy/paginated Codex prompt events and Claude's distributed
  metadata. Count human prompts rather than raw user-role records.
- Match launcher sessions with a before/after snapshot and run window;
  keep ambiguous jobs pending.
- For explicit cross-agent extraction, propose a fresh ephemeral CLI run
  with transcript context because native session IDs are not portable.
- Preserve available raw transcripts and required fork ancestry; report
  upstream truncation/missing history instead of promising recovery.
- Use supported versioned Python interpreters, isolated homes, and fake
  agent scripts in tests.

## Milestone 1

- Parsing/rendering is byte-exact, including an absent final newline and CRLF
  input. An explicit store save normalizes line endings to LF and removes
  earlier duplicate frontmatter keys, retaining the last value. This separates
  the round-trip promise from the explicit save normalization in §4.5.
- Hand-edited incomplete items remain readable; programmatically created items
  validate their required fields and enumerated values before allocation.
- A project-wide lock serializes ID allocation and cross-memory mutations;
  file locks protect individual replacements. Locks refresh their mtime while
  alive so long operations do not become falsely stale after 60 seconds.
- IDs scan active/shared/archived memories. A per-device high-water mark in
  state.json also prevents reuse after manual deletion or a failed write.
  Failed writes can leave ID gaps; reusing reserved IDs would be less safe.
- Store extends the spec's minimal interface with locked mutations and local
  JSON operations so callers do not perform unsafe read/modify/write sequences.
- Store roots inside Git repositories and symlinks inside the store are
  rejected, preventing memory writes from reaching a user's repository.
- Common-secret redaction is implemented at the storage boundary now because
  milestone 1 already introduces item write paths. Raw transcript archives
  remain exact copies of the available source, as specified.

## Milestone 2

- SQLite bm25 returns negative relevance values, with more relevant matches
  more negative. Negate it before applying the recency/type multipliers and
  sort scores descending; multiplying raw negatives would reverse the weights.
- Natural-language queries match any word, with title weight 5 and body weight
  1. Escape FTS terms and LIKE wildcard characters rather than accepting SQL or
  FTS query syntax. LIKE applies Python Unicode casefolding.
- Search includes archived memories, preserving project history and IDs.
  Missing/invalid dates receive a neutral recency multiplier; future ages clamp
  to zero. The index records mtime nanoseconds, size, and archive location.
- Write callbacks update the cache immediately. Startup/search checks also
  detect external edits, moves, and deletions. Closing an index detaches its
  callback; Markdown remains the source of truth.

## Milestone 3

- A shared MemoryService routes MCP operations through Store mutations and
  keeps the search cache current. Protocol includes these mutation/cache/local
  operations so callers do not depend on FileStore-specific implementation.
- Briefing rendering was brought forward from milestone 4 to meet the MCP
  load contract. Shared memory includes Overview and Conventions; workstreams
  use Goal/State. Both apply the specified active/open/recent-item filters.
- MCP returns text content plus structuredContent for successful object
  results; tool errors return isError without terminating the process. Invalid
  transport JSON returns standard JSON-RPC errors. Notifications have no reply.
- Handoffs also mark the pending launcher record under a lock. This preserves
  live state for Codex runs whose session ID is not known until after exit.

## Milestone 4

- Argument splitting happens before argparse; only start accepts the suffix
  after --. Argument errors follow the spec's ellie: prefix and exit code 1.
- Dry-run renders draft memories without saving them, recording last-used
  state, creating pending captures, or invoking an agent. The rebuildable
  index can still be initialized. Non-TTY selection uses valid last-used names.
- Imported Markdown is fenced under Current state with a fence longer than
  any source fence. This keeps imported headings/IDs from becoming Ellie
  sections or items while preserving the text for subsequent capture.
- Explicit Claude --session-id passthrough is preserved and validated rather
  than duplicated; otherwise the launcher generates a UUID.
- The selector supports show/search-more/toggle/cancel and whole-memory rows.
  Automatic preselection stops at 12 items or 8000 item characters. Explicit
  choices can exceed that budget; startup's total briefing limit still applies.
- Background extraction and external uncaptured-session discovery are connected
  in milestone 6, after the agent adapters exist; launcher tests use fake agents
  with --no-capture and already verify durable pending records.

## Milestone 5

- Installation backs up existing config before invoking either agent's MCP
  mutation commands. Backups are never overwritten; memory files and Claude
  permission settings are not modified by uninstall/integration setup.
- A small lexical TOML scanner targets only Ellie's table/subtables and tracks
  arrays, quotes, multiline strings, and comments. It rejects unsafe inline or
  dotted Ellie assignments in fallback mode rather than risk unrelated config.
- Installed Claude 2.1.278 writes user MCP config to HOME/.claude.json normally,
  or CLAUDE_CONFIG_DIR/.claude.json when the override is set (verified with the
  actual CLI in a temporary home). Instruction files respect that override too.
- Claude also has a JSON fallback when its CLI is unavailable or unsuccessful;
  registration is verified from config before success is reported. Other JSON
  keys/servers are preserved. The user explicitly opts into blanket approvals.
- Agent-config targets inside a Git repo or symlinked config files are refused,
  consistent with the no-repository-modifications constraint.

## Milestone 6

- Discovery reads agent-owned formats only through their adapters, filters by
  project identity (including subfolders/clones), and reports malformed files
  rather than guessing. Codex matching uses snapshot changes and exact launch
  cwd; ambiguous jobs stay pending. Active known launcher runs are excluded.
- Capture uses source mtime/size versions, so resumed sessions with new records
  become uncaptured again. Job and session locks prevent duplicate extraction.
- Codex extraction ignores user config/rules, disables hooks/plugins/apps/shell
  and multi-agent tools, disables configured MCP servers explicitly, and forces
  read-only/never-escalate policy from a temporary cwd. Claude uses safe mode,
  no built-in tools, an empty strict MCP config, and disabled permission prompts;
  its native resume runs from the source project cwd for history lookup. Old
  clients missing required safety flags fail before model invocation.
- API-key/auth-token environment variables are removed from extraction children.
  Subscription credentials remain the CLI's responsibility; Ellie never reads
  or copies login files. Live authenticated behavior remains unverified here.
- Every schema object is strict with all properties required and explicit nulls.
  Python validates shape and references before merge; invalid JSON/schema gets
  one retry. CLI failures/timeouts retain pending records for explicit retry.
- Archives are saved before model invocation so failed extraction does not lose
  the available source snapshot. Paginated parent prefixes are archived at their
  recorded byte boundary under distinct names, and linked from the registry.
  Missing parent history fails the job. Cross-agent input uses these snapshots,
  with an explicit 2000000-character limit; native forks avoid that transfer.
- Live tool items are tracked in pending records even before a Codex session ID
  is known. Their IDs join the final registry. Auto handoff log entries carry a
  capture marker so subsequent extraction does not mistake them for live state.
- Duplicate decision retries also repair supersede statuses, allowing recovery
  from an interrupted multi-file save. Summaries count associated items and
  distinguish failed/partial/worked results; they are displayed on the next CLI
  project command (JSON output remains machine-readable).

## Milestone 7

- Backfill shows candidates and an extraction-use estimate, requires explicit
  confirmation unless --yes, and runs oldest first through the same durable
  capture pipeline. Default ambiguous external assignments are proposed by the
  model rather than prompting for every session.
- Doctor runs without constructing the index so it can diagnose a corrupt
  cache. It checks CLI help/login status without a model invocation, uses the
  actual Codex MCP get response for registration, inspects session formats,
  reports corrupt pending JSON, and probes real store write access.
- An isolated wheel installation exposed that resolving sys.executable follows
  a virtual-environment symlink to the base interpreter, losing installed Ellie.
  Registration now preserves the absolute interpreter path without resolving
  symlinks. A unit regression and installed-wheel MCP handshake verify this.
- Local wheel installation through dry-run startup was measured separately
  from source imports, with PYTHONPATH unset and temporary homes/tool directories.
  Package metadata reports no runtime dependencies and both resource files ship.
- The full suite reproduced a simultaneous SQLite schema-creation race on both
  Python 3.14 and 3.15. Cache initialization is now serialized under its file
  lock; failed initialization closes the connection and does not attach a store
  callback. An eight-process fresh-cache barrier test exercises this boundary.

## Milestone 8 acceptance review

- A regression reproduced failure to reindex a corrupt cache. Reindex now
  initializes separately from normal service startup and quarantines corrupt
  database/WAL/SHM files before rebuilding from Markdown. Lock-contention errors
  do not trigger quarantine. Memory bytes are asserted unchanged after recovery.
  Already-running clients holding the damaged cache may require a restart.
- Claude image-only user messages count as human prompts; tool results and
  meta/sidechain records remain excluded. Extraction output decoding is UTF-8.
- The complete public Store protocol now includes the logical mutations and
  local support operations actually used by CLI/MCP/capture; root/path describe
  per-device cache/support locations, not a future cloud backend's content.
- Public PyPI publishing and authenticated end-to-end CLI checks are separate
  from the automated fixture verdicts. No live model call or real-home install
  was performed; the acceptance report makes these limits explicit.

## Local dashboard (0.2.0)

- The user's follow-up explicitly requests an HTML UI, bringing forward the
  dashboard deferred in §2 of the original v1 spec. The original spec remains
  unchanged. `ellie ui` serves packaged HTML/CSS/JavaScript through Python's
  standard-library HTTP server; no frontend build or runtime dependency is added.
- This first viewer is read-only. It reads documents, logs, and saved capture
  metadata through Store; search uses the existing ranked index and may rebuild
  its cache. It does not call load/status, discover agent sessions, start models,
  inspect transcript archives, write memory, or modify a user's repository.
- Bind only to 127.0.0.1. Reject foreign Host/Origin and cross-site fetch headers,
  provide no CORS access, and disallow mutation methods. Package a fixed asset
  whitelist and use a restrictive content policy. Saved Markdown is inserted as
  text, never evaluated as HTML. No analytics or external assets are requested.
- Each search opens and closes its own index on the request thread. The server
  handles simultaneous browser requests with a bounded socket timeout; it shares
  the Store interface rather than introducing another content backend.
- Automatic browser preview could not connect: the browser plugin reported
  "privileged native pipe bridge is not available; browser-client is not trusted".
  HTTP/subprocess, asset packaging, and JavaScript syntax checks cover behavior;
  visual and browser-interaction verification remains an explicit limitation.
