# Handoff

## Dashboard polish (2026-12-20)

Added a local elephant logo, illustrated empty states, SVG controls, project
initials, agent badges, larger type, memory color accents, relative times,
reduced-motion-aware transitions and forest dark mode. Light remains the default.
Browser storage holds the theme preference per origin. Agent badges use custom
terminal and sunburst icons. Screenshots use fictional data.

All 14 UI tests passed including Chrome, plus ten browser scenarios covering
navigation, counts, exports and 320–1440px layouts. The installed tool still
needs a reinstall and dashboard restart. Live provider checks remain deferred.

## Light workspace refresh (0.5.0, 2026-12-19)

Implemented the owner's light workspace direction with warm green accents,
searchable project navigation, clearer summary cards, compact capture health,
goal/state/next-step cards and refined memory/conversation layouts. Conversation
cards show coverage, current state and next steps; technical IDs expand on
demand. Message cards have continuous prompt numbers. Keyboard tabs, visible
focus, a skip link, reduced motion and mobile layouts are supported.

Existing APIs, capture, counts, filters, selected-source restrictions and
read-only behavior are preserved. README/guide and all four dashboard images
show the new UI using fictional demo projects. No runtime dependency was added.

Verification: 200 tests pass on Python 3.14 (125.855s, including real-browser
regression); Python 3.10 discovers 200 with 199 passing and the optional browser
test skipped (149.701s). All 14 UI tests then pass against a clean installed
Python 3.10 wheel (9.484s), including that browser test. Ten additional browser
scenarios and empty/error/retry/failed-capture states pass; widths 320–1440px and
eight-digit counts were checked. All homes, stores, sessions and browser profiles
are temporary/synthetic. The owner's installed Ellie was not upgraded/restarted.

Next: owner can reinstall from this checkout and restart `ellie ui` to use the
refresh. Live provider verification, usage accounting and benchmarking remain
deferred at the owner's request. Prior large-row memory limits and other
non-UI follow-ups below remain open; this milestone makes no new capture claim.

## Resumable large-record capture (0.4.4, 2026-12-18)

Fixed the reproduced Codex and Claude automatic-capture stall caused by one
projected JSONL row exceeding the model input budget. New checkpoints.py keeps
ordinary batches intact and splits oversized projected rows into bounded JSON
fragment envelopes. Redaction precedes splitting. Unicode/escaping are budgeted
in actual UTF-8 bytes, and fragment text reconstructs the entire projected row.

Physical source checkpoints now optionally hold a text continuation and source/
projection hashes, without persisting another transcript copy. Raw byte cursors
and archive spans advance only after a full row succeeds. Retry/restart resumes
the last committed piece; append-only growth is accepted. Branches keep separate
progress and archive references. Changed source rows are rejected on resume and
after extraction, before merging or acknowledging a piece. Privacy controls,
binding checks and existing schema retry still apply.

`ellie capture --wait` now uses the worker drain loop to process the acquired
job's remaining chunks. Old oversized-record failures can retry without a
registry migration. Source tests reproduce the old failure, then verify success
for both agents, exact archives/source preservation, complete Unicode content,
restart after a failed piece, appended turns, branch isolation, pause/exclusion,
concurrent source changes and the old-registry retry path.

Verification: all 199 unittest checks pass on Python 3.14 (124.265s) and 3.10
(151.816s). Eight focused checks pass from a clean installed Python 3.10 wheel
(17.431s), with PYTHONPATH removed; the subsequent legacy-registry CLI scenario
also passes on source 3.14 and the installed 3.10 wheel. The wheel reports zero
runtime dependencies. All development roots, native histories and models were
temporary/synthetic. The owner's installed tool and private queue were not
upgraded or replayed. See QA_REPORT.md for a transient 3.10 cleanup warning.

Next: isolated authenticated Codex/Claude/provider and picker verification,
benchmark readiness and usage accounting. Per-record projection still parses a
whole JSONL row in memory. Oversized memory context, nonincremental cross-agent
limits and unavailable source files retain their existing behavior.

## Prompt-export sample images (2026-12-16)

Added a dedicated README section for extracting prompts, a terminal illustration
rendered from actual CLI output, and a dashboard message-viewer screenshot.
Both use a newly created fictional demo-store conversation with four sample
checkout prompts. The guide includes the same images. No real project names,
transcripts or memory appear in the new assets.

Created the fixture under temporary HOME/CODEX_HOME/ELLIE_HOME/Claude/XDG roots
and used a separate temporary Chrome profile for the screenshot. Visually
inspected both images, checked image/Markdown links, parsed the SVG and compared
its displayed prompts with the CLI export. This change affects documentation
and images only; the 191-test 0.4.3 runtime baseline remains unchanged.
Next: the existing isolated provider/picker verification and benchmark work.

## Searchable numbered message export (0.4.3, 2026-12-15)

Implemented `ellie messages [ID_OR_TOPIC]` with native/registered conversation
listing, topic search, unique ID prefixes, `--list`, `--cwd`, repeatable
`--codex-home`, and numbered `--plain` output. Explicit profile roots also work
for native Codex parent prefixes. Ambiguous matches list previews and require an
ID. Native metadata must resolve to the requested project; exclusions and
archive policy remain enforced. No transcript contents were copied into Git.

User-message reads omit injected skill blocks and unwrap structured question
replies to answers. Invalid answer wrappers produce a coverage warning. The UI
now copies all available messages across pages and downloads numbered text;
JSON and annotated CLI output remain available. README and guide document the
commands, manual custom-profile discovery and availability limits.

Verification: 191 unittest checks pass on Python 3.14 (174.8s) and 3.10 (199.5s),
with temporary homes, stores and native roots. A clean Python 3.10 wheel smoke
test with source imports disabled verified search, uncaptured custom-profile
chats, numbered/JSON output, normalization, packaged assets, no source writes
and zero runtime dependencies. HTTP tests export all 55 synthetic messages;
a separate Node clipboard harness verifies copying all 55 while only 50 are
visible, preserving branch and conversation scope. JavaScript syntax passes.
Chrome interaction verification was blocked by its existing profile lock;
no other browser was stopped or user profile altered.

Next: isolated authenticated provider/picker checks and benchmark readiness
remain pending from 0.4.2. Extra native roots must be supplied or inherited;
they are not automatically discovered or persisted. Existing read limits can
omit later messages and continue to warn. The owner's installed CLI was not
upgraded during development; reinstall the checkout to use 0.4.3 locally.

## Required commit attribution (2026-11-20)

All commits made for this project must be attributed to the user's personal
GitHub account, prakx1. Use the repository's configured Git identity. Never
override the author or committer with Codex, codex@localhost, or another bot
identity. If a fresh checkout has no identity, resolve the user's authenticated
GitHub profile instead of inventing an author; keep any configuration local to
the intended repository.

The original 13 commits were repaired to use the user's GitHub-linked identity,
preserving each commit's files, message, author date, and commit date. This
changes commit IDs, so milestone hashes recorded below predate that repair.
A verified original-history bundle and old-to-new mapping are kept locally
under .git; they are not pushed. The repair was published with an explicit
force-with-lease check against the original remote tip. Runtime code and
private memory are unchanged by this attribution correction.

## Operational capture-queue recovery (2026-12-14)

Completed the owner-authorized recovery pass using the installed 0.4.2 runtime.
Classified queued jobs against native session identity, current project identity,
privacy controls and physical source checkpoints. Invalid project associations
and unavailable-source jobs were backed up and quarantined under the owner's
private `.local/recovery/` directory. No project history was reassigned, copied
into development fixtures, or committed. Missing sources were checked by exact
session identity across native session/archive locations and Ellie archives.

Quarantine used worker/job/pending locks, content-hash checks and revalidation
before moving each job. Original job bytes and registry backups were preserved;
registry updates changed capture disposition only, preserving item snapshots,
context and checkpoints. Invalid associations are marked skipped. Existing
unavailable-source conversation records remain explicitly failed, with recovery
metadata pointing to the preserved job. The excluded job was byte-identical
before and after; successful or newly changed work was not overwritten.

The inactive valid job completed through the existing headless Codex path after
backing up its destination project. Its native file hash was unchanged and its
physical checkpoint exactly matched the latest source version. The already
active conversation continued normally and passed both inventory and later
verification watermarks; new messages continue to queue normal work. No failed
jobs remained in the active queue at final verification. Quarantined sources
that are genuinely missing require restoration before they can be recovered.

The private operator helper passed eight fictional checks on Python 3.10 and
3.14 covering backups, hash changes, privacy, live locks, reclassification,
unavailable sources, later successes and absent legacy capture-state fields.
Product runtime code is unchanged; the 188-test 0.4.2 suite remains the current
baseline. This operational CLI success does not close isolated authenticated
Codex/Claude verification. Next: that integration pass, then benchmark readiness,
usage accounting and oversized-text handling. Source restoration is separate.

## Capture reference isolation (0.4.2, 2026-12-14)

The owner explicitly limited this change to capture isolation. Reproduced the
bug with fake Codex and Claude processes: a model could resolve an unselected
question in a bound memory, and a valid earlier item in that batch was written.
The new shared capture_scope checks require allowed source membership and a
writable referenced workstream/project before any memory-content mutation.
Both extraction validation and direct merge enforce the complete batch.

Queued permissions are intersected with the live binding before context is
built. If a model call outlives a narrowed binding, it aborts without sending
the stale prompt again. Merge rechecks the original extraction permissions,
refreshed job and live binding. Source selection cannot be widened by a queued
update. Selected items from unbound workstreams are read-only to automatic
capture; bind those workstreams too before changing their items.

Also reproduced and fixed a duplicate-title bypass that reused an unselected
item and attached its historical body to the current conversation. FileStore
now accepts a capture-provided deduplication ID filter; capture includes newly
created IDs to preserve repeated-item and resumed-session idempotence. Default
Store/MCP behavior is unchanged for callers without this filter.

All 188 source tests pass on Python 3.10.20 and 3.14.3, with 12 new regressions.
Tests include fake provider retries, real-subprocess permission changes during
extraction, merge-time changes, byte-identical Markdown on rejected batches,
current/selected valid references, and scoped deduplication. Profiles, source
sessions, stores, model output and package verification are temporary/fictional.
See QA_REPORT.md for final package and deployment checks.

Installed 0.4.2 from the verified wheel; all 34 runtime files match source and
49 clean-wheel capture/store checks pass. The pre-upgrade worker finished
before deployment required stopping it. No pending jobs were replayed, moved
or cleared, and no native profile/configuration files were changed.

Remaining work: failed-queue recovery, authenticated live provider verification,
benchmark readiness/usage accounting and oversized-text handling remain open.
The capture reference authorization blocker is fixed; this change does not
claim those separate tasks are complete or alter live MCP authorization rules.

## Empty-project count diagnosis (0.4.1, 2026-12-08)

The owner reported zero summary cards on the initial view and some projects.
Read-only live checks found that populated projects return and render real
counts; the default alphabetical project was empty. Many empty registrations
came from Codex hooks whose cwd referred to a visited repository while their
native conversation belonged elsewhere. The worker correctly rejected those
foreign transcripts, but only after the hook had created bindings and jobs.

Codex hooks now verify a bounded native header before any binding/queue writes,
ignoring mismatched projects/IDs and subagents. Legitimate subdirectories and
same-project clones remain valid; partially written message tails are not read.
The dashboard defaults to a recently updated project with active saved items
when no project is explicitly selected, while preserving explicit empty-project
choices. Cards now say Saved items and show their project/conversation/archive
scope. Notices explain empty, archived-only and filtered-context zeros.

Unit regressions and fictional browser checks cover initial selection,
populated totals, explicit empty projects with capture failures, archived-only
items, no-history selection, and readable notices at 390px. Source and clean
wheel checks pass; see QA_REPORT.md for full results. Installed 0.4.1 and
restarted the owner's dashboard on port 8767; source assets match and the
unqualified snapshot selects a populated project.

Open operational issue: the audit found existing failed capture jobs, mainly
foreign-project mismatches, plus queued/running/paused work. Existing jobs,
empty registrations and private memory were retained. No extraction retry or
cross-project migration was run. A capture recovery pass must distinguish
invalid foreign jobs from genuine work and preserve source/privacy boundaries;
do not describe capture health as fully recovered by this UI/hook fix.

## Conversation message viewer and export (0.4.0, 2026-12-05)

Implemented native-session-first user-message retrieval for Codex and Claude,
independent of extraction success. The shared history reader validates project
identity, filters private text/credentials, follows exact Codex parent byte
prefixes, discloses physical branches, and falls back to registered permitted
archives. Initial full captures followed by incremental parts are supported.
Legacy inherited replay records are deduplicated while genuine repeated user
prompts stay present. Missing/malformed sources and read limits are disclosed.

`ellie messages ID` prints all available messages; `--json`, `--branch`, and
`--offset/--limit` support exports and paging. The read-only dashboard adds
Conversations → Your messages with 50-message pages, individual/page copy,
text/JSON downloads, branch selection, and source/gap notices. Ordinary refresh
does not read transcripts. Same-origin checks and selected-conversation scopes
apply; excluded conversations are blocked. Archives-off disables archive
fallback while explicit filtered native reads remain available without copying.

README, user guide, design walkthrough, and DECISIONS document the feature.
All development fixtures, profiles, source archives, screenshots and package
builds are temporary and fictional. Python 3.10 and 3.14 suites pass; clean
Python 3.10 wheel checks cover the history reader, CLI and real HTTP server.
Desktop/mobile browser checks include paging, copy, exports, literal HTML,
privacy filtering and selected-source boundaries. The owner installation is
0.4.0 with the dashboard restarted on port 8767; packaged runtime and served
history JavaScript match source. See QA_REPORT.md for final check counts.

Next: user feedback on the message viewer. Optional message search can add a
rebuildable index later. The 32 MiB combined read budget / 4 MiB record limit
can return only a prefix with warnings; no full-history guarantee is made.
This feature does not resolve the previously recorded extraction benchmark
blockers or complete the still-pending authenticated isolated provider tests.

## Dashboard number readability (0.3.9, 2026-12-04)

The owner identified the top summary cards and project cards as hard to read.
Reproduced 29px medium-weight totals with tight tracking, 10px faded project
counts, and project counts hidden entirely below the mobile breakpoint. Made
totals 40px/32px and bold, improved label/subtitle contrast, used tabular figures
and locale-aware grouping, and added clear project-count badges that remain
rendered on mobile. Medium widths use two columns; mobile headers reserve room
for wrapped labels to align totals. Changed only presentation and the version.

All 11 existing UI unittest checks pass on Python 3.14.3 (6.0s); JavaScript
syntax and whitespace checks pass. Browser checks with fictional data cover
320, 390, 768, 1024, and 1440px widths, zero and large grouped counts, no clipped
counters/page overflow, and mobile badge visibility. Measured text contrast
for the affected elements is at least 5.37:1; desktop/mobile views were visually
inspected. All development/test profiles and stores were temporary.

Installed 0.3.9 and restarted the dashboard on port 8767. Read-only operational
checks confirm it serves the exact tested CSS/JavaScript. No private data or
screenshots are committed. The separate capture/benchmark issues listed below
remain open; this change does not alter capture, count meanings, or filtering.

## Dashboard performance repair (0.3.8, 2026-12-03)

Reproduced slow dashboard snapshots with a synthetic 45-project, 2,592-item
store: 4.05–4.16s to return a small selected view. Repeated document-name lookup
split whole Markdown files per item. Hoisted it out of item parsing, made
FileStore.memory_versions metadata-only, cached parsed viewer documents by
Store version, and built detailed payloads only for the selected project.
Mutable metadata is reread per request and source filtering runs afresh; the
Store interface and read-only dashboard contract are unchanged.

The synthetic cold snapshot is now 0.15–0.17s and warm HTTP requests 0.06–0.09s.
Chrome loaded a 900-item project in 145ms and rendered its library in 123ms;
selected-chat refreshes retained the intended 300 items. All 159 source tests
pass on Python 3.10.20 and 3.14.3; 14 focused tests pass from a clean 3.10 wheel
with source imports excluded. All 31 source/wheel/installed runtime files match,
with no runtime dependencies. See QA_REPORT.md for measured scope.

The owner installation is 0.3.8 and the dashboard was restarted on port 8767.
Read-only operational requests improved from 5.11s to 0.27s cold and
0.09–0.11s warm; the largest project returned in 0.18s. Live data and capture
continued independently. Private content stayed outside fixtures and Git;
development/test profiles and stores were temporary and fictional.

Next: the separate benchmark preflight findings remain open, including capture
reference authorization, readiness gating, usage accounting, and oversized
text-record handling. This performance repair does not complete those tasks or
the authenticated isolated-provider suite.

## Horizontal architecture visual (2026-11-29)

Replaced the opening auto-layout diagram with docs/images/architecture.svg:
a horizontal, self-contained vector with clear column headings and consistent
colors for direct memory tools, automatic capture, and browsing/search. The
capture worker explicitly lists CLI model calls, JSON validation, deduplication,
merge, and checkpoints. The Store boundary, authoritative Markdown/conversation
records, and derived search cache remain distinct. No private data is included.

Kept an editable Mermaid diagram in a collapsed section, changed its direction
to left-to-right, and styled its component groups. Runtime behavior is unchanged.
Verified 46 local links/anchors, SVG XML and internal references, accessibility
labels, horizontal proportions, component coverage, and absence of private data
in temporary profiles. The artwork and 17-node Mermaid source render in an
isolated browser without text clipping or page overflow; the final artwork was
visually inspected. Git whitespace checks pass. No runtime tests were rerun for
this documentation/assets-only change.

## Architecture walkthrough (2026-11-29)

Added docs/architecture.md and linked it from README.md. The Mermaid diagram
adds terminal access, native conversation input, CLI-only model extraction,
JSON validation/merge, the local dashboard, and search-cache reads to the
existing component map. The walkthrough distinguishes explicit MCP saves from
background capture, read-context selection from write bindings, authoritative
Markdown/conversation records from the rebuildable index, and checkpoint success
from being fully caught up. It also documents the current overlapping pending
and failed counts without changing behavior. All examples are fictional.

This is documentation only; no runtime, user integration, or private memory
changes. Verified 45 local links and their anchors, code fences, diagram
components, and private-data checks in temporary profiles. Rendered and visually
inspected the final 17-node, 19-edge Mermaid diagram in an isolated browser
context; no page overflow. Git whitespace checks pass. The runtime suite was
not rerun for this documentation-only change.
Next: improve capture visibility/recovery as discussed with the owner;
authenticated isolated-provider verification remains a separate pending task.

## Live Claude capture evidence (2026-11-27)

Read-only operational inspection of an owner-initiated Claude Code conversation
now confirms the normal-profile workflow: SessionStart and Stop hooks completed,
two MCP finding calls saved items, and automatic extraction saved an additional
decision and question with Claude/auto provenance for that same conversation.
The registry is done, its source version matches the current native transcript,
and the project has zero pending or failed jobs. Extraction is configured for
the same agent. SessionStart took 1.074s, Stop 0.629s; observed Ellie tool hooks
completed in 0.294–0.556s with exit code zero.

The reported 60-second UserPromptSubmit cancellation identifies the separate
claude-mem plugin's session-init command. Its startup/context commands also
timed out. Ellie configuration and saved memory were left unchanged; this
investigation did not disable other plugins, invoke a new model, replay the
chat, change the user's repository, or use real data as test fixtures.

This is evidence for one live normal-profile Claude capture, supplementing the
synthetic tests and earlier Codex recovery. The separately authenticated isolated
provider suite remains pending. Private names, session IDs, transcripts and
memory contents are omitted from the repository.

## Capture reliability repair (0.3.7, 2026-11-26)

Fixed Codex physical rollout identity versus logical conversation provenance.
Ancestry lookup, cycle checks, archive names and native forks use physical IDs;
bindings and item sources keep logical IDs. Successful cursors are tracked per
physical source. Unknown, mismatched or invalid cursors restart from zero rather
than skipping activity. Explicit transcript paths disambiguate branches and are
retained in backfill jobs. Store's public interface is unchanged.

Model input normalizes embedded images, encrypted reasoning, internal compaction
replay metadata and exact derived command duplicates. Message history and normal
text/code remain. Original filtered archives and source bytes are unchanged by
this projection. A live recovery exposed Codex's whole-input 1048576-character
limit; checkpoint budgets now reserve instructions, selected memory context,
framing and bounded schema-retry space, conservatively counting UTF-8 bytes.
Genuinely oversized text records remain explicit, retryable failures.

All 155 tests pass on Python 3.10.20 (141.4s) and 3.14.3 (123.1s). Ten focused
checks pass from a clean installed wheel (9.1s), with source imports excluded.
Native Codex tests use an unauthenticated loopback responder, including a
persisted branch forked again without modifying any original transcript.
The user's installed 0.3.7 runtime matches all 31 wheel/source files and has no
runtime dependencies. Same-version development reinstalls bypass uv's build
cache; version strings alone do not prove the installed source is current.

Separately authorized operational recovery backed up queue/project records
locally outside Git, verified seven legacy cursors against actual archives, and
retired an obsolete wrong-project job only after finding its valid counterpart
and confirming its live items remain saved. A historical registration's obsolete
error is retained as history while current capture continues under its existing
replacement project. No saved memories were moved or merged across projects.

All ten identified valid failed jobs saved a checkpoint through the normal
Codex CLI. Two finished; eight large-history jobs remain pending across seven
project entries. Final verification finds no failed jobs or registry failures,
no duplicate item IDs, all 578 backed-up item IDs retained, ten original source
prefixes unchanged, old historical Markdown unchanged and SQLite quick_check ok.
The dashboard was restarted and serves HTTP 200 for all 15 registered entries.
Some entries are historical aliases or live saves without extraction evidence;
queue health is not a claim that every entry has verified automatic extraction.

The normal-profile doctor passes all 21 checks, including Claude login and MCP.
Operational probes must preserve the original CLAUDE_CONFIG_DIR setting;
explicitly setting it can select a different configuration/authentication scope.
Normal Claude login is confirmed after the owner signed in. Authenticated
isolated Claude end-to-end extraction remains a separate pending check; never
copy real credentials into test profiles. Development/tests used temporary
HOME/CODEX_HOME/ELLIE_HOME/Claude/XDG roots and invented fixtures throughout.
Private audit reports, transcripts, session IDs and backups stay outside Git.
Next: let queued histories catch up through normal hooks or explicit capture;
complete provider checks only with separately authenticated isolated profiles.

## Capture project identity repair (0.3.6, 2026-11-25)

Reproduced a hook job retaining its local project ID after the same folder
gained a Git remote. Jobs now use a project/session key, while unchanged legacy
jobs retain their old key for compatibility. The replacement is durable before
idle older jobs for the exact source are retired. Active worker/job locks are
respected; old project item IDs, handoff markers, retry state and selections
are not copied. Current bindings supply the destination and source restriction.

A second regression reproduced saving to the old project when its identity
changed while extraction was running. Identity is now checked again before
merge. Existing transcript validation is retained. Pauses, exclusions and
archives-off cannot be relaxed by automatic requeueing. Old saved memories
remain untouched, and no Store interface or repository-writing path is added.

Tests use synthetic repositories/transcripts and temporary HOME/CODEX_HOME/
ELLIE_HOME/Claude/XDG roots. Authenticated capture verification using separately
logged-in test profiles remains a separate pending task.
Both complete source suites pass: 147 tests on Python 3.10.20 (151.5s) and
3.14.3 (141.6s). Four new regressions also pass from a clean installed wheel
(13.3s), with source imports excluded and zero runtime dependencies. All 31
installed user-runtime files match the tested wheel; user CLI is now 0.3.6.
The earlier cached temporary Python 3.10 interpreter had lost its standard
library; a freshly provisioned isolated interpreter was used for the full run.

Operational recovery is separate from development/testing: after the user's
fix request, affected queue/project records were backed up locally outside Git,
and the real stale job was requeued through the verified hook handler with its
current binding and source restriction. One checkpoint per identified failed
conversation succeeded, and one additional small chunk completed the two
smaller conversations. The live dashboard API reports zero failed captures and
a new extraction time; one large historical backlog remains pending. Original
source transcript prefixes and old local-project Markdown match their backups.
A large historical replay was not started. Backups and operational results stay
in the owner's .local/recovery-backups, outside Git.
No private project names, session IDs, memory or backup contents are committed.

## Claude login diagnostics (2026-11-24)

Fixed a missing check in ellie doctor: Codex authentication was probed, but a
signed-out Claude profile could still produce a successful doctor result.
Doctor now calls claude auth status without invoking a model and requires both
a successful process exit and the JSON boolean loggedIn=true. Signed-out,
malformed, missing-field, wrong-type, and failed status responses fail the
check with the subscription login command. Account metadata is not displayed.

The signed-out regression failed before the fix and passes afterward. Fake
CLIs now explicitly support auth status without recording an extraction call.
The user guide documents the recovery command. Development uses a separate
temporary HOME, CODEX_HOME, ELLIE_HOME, Claude config, and XDG directories, with
API-key variables removed. The user's pending temporary login for live capture
verification is separate and remains on hold; this fix makes no model calls.
Validation: all 143 tests pass on Python 3.10.20 (140.1s), and all eight focused
doctor/backfill tests pass on Python 3.14.3 (15.7s). The real Claude 2.1.278 CLI
also reports signed-out status correctly through the new check in an empty
temporary profile. No user installation or personal memory was changed.

## Launch README refinement (2026-11-24)

Reworked README.md for visitors from an X launch post: a short product pitch,
feature table, four-step quickstart, visible screenshot gallery, selected-chat
examples, capture explanation, privacy controls, and common commands. Features
are checked against current CLI/hooks and QA_REPORT.md; automatic capture is
conditional on trusted hooks, and local storage is distinguished from model
provider extraction. Screenshots remain the existing fictional demo data.

Moved the previous detailed README into docs/guide.md with working relative
image/report links and a backlink. Its verification note now points to the
current QA report and recorded CLI versions. Detailed picker behavior, all
commands, configuration, storage, upgrade/uninstall, and troubleshooting remain
available. No runtime code or personal memory is changed. All 28 local
links/anchors pass; 27 unique README command examples parse in temporary
HOME/CODEX_HOME/ELLIE_HOME/Claude/XDG profiles. Actual version/help subprocesses
also pass with no model calls. GitHub GFM rendering and the feature table/image
gallery were inspected in a temporary local browser preview; images load and
the page has no horizontal overflow. Whitespace checks pass. The runtime suite
was not rerun for this documentation-only change.
The X post is a draft only; publishing to X is not authorized by this request.

## README screenshots (2026-11-22)

Added three actual dashboard captures under docs/images: the project overview,
conversation selection with a startup command, and a decision's full details.
README.md shows the overview near the introduction and expandable examples in
the dashboard section, with captions and an explicit fictional-data notice.

All captures use a newly seeded temporary HOME/CODEX_HOME/ELLIE_HOME and a
separate loopback server/browser context. Only fictional demo-store/demo-api
projects, source IDs, paths, and sample memory are shown; timestamps and capture
statuses are illustrative. No real profiles, project names, or memory were used.
All three images were visually inspected, and page text was checked for private
names/paths. Verified image links, PNG dimensions, and git diff whitespace.
The demo server was stopped; its memory/registry hashes remained unchanged.
This is a documentation/assets change; runtime code and test results from the
0.3.5 verification below remain unchanged. No new runtime work is required.

## Full feature verification (0.3.5, 2026-11-22)

The user requested a thorough check of every feature and bugs. See QA_REPORT.md
for the feature matrix, four reproduced/fixed defects, exact scope and remaining
provider/public-release checks. The original spec.md is unchanged.

Final full suites: 141 tests pass on source Python 3.10.20 (176.1s), source
3.15.0a7 preview (185.0s), a clean installed Python 3.10 wheel (174.4s), and the
installed user executable on 3.14.3 with temporary profiles (86.3s). Final
native/MCP assertion refinements were rerun separately. No runtime code changes
followed the full suites. No authenticated external model calls or real-profile
development/tests were performed; no credentials or private memory were copied.

Fixed: missing Codex --skip-git-repo-check for the temporary extraction cwd;
agent-filtered backfill inspecting unrelated pending jobs; previews selecting
Markdown section labels instead of contents; and duplicate/incomplete Markdown
summary blocks causing stale or hidden current state. Summary writes now safely
contain headings/fences and replace old duplicates on explicit updates, while
unchanged parsing and historical session snapshots remain lossless.

New test_native_codex.py uses the actual CLI with a loopback-only canned SSE
responder and no authentication. It verifies fresh ephemeral extraction,
strict schema submission/JSON output, native session discovery, ephemeral
forking, unchanged source bytes and no extra rollout files. This reproduced a
real startup failure that fake executables had hidden. The full native Claude
flag set and Codex config/features also parse with real installed CLIs.

Real Codex + Claude installation in fresh temporary profiles is idempotent;
uninstall twice preserves unrelated MCP servers and stored memory. Setup to
first dry-run launch took 7.04s. No user repository files were changed by app
paths. All 31 installed runtime files match the tested 0.3.5 wheel, metadata
reports zero runtime dependencies, and schema remains 11 required properties.

Real Chrome verification now supersedes the earlier unavailable-browser notes:
checked previews, historical question details, scoped search, no-history,
startup commands, copy success, project switching/reset, activity, manual and
automatic refresh, and 1440px/390px layouts. Screenshots were visually inspected;
no application console errors or page overflow occurred. Viewer read-only
Markdown/registry hashes stayed unchanged, including after a separate synthetic
writer tested refreshing newly saved state without widening source scope.

Current isolated artifacts/runner:
/private/var/folders/93/djm21yqn3979_wbdq5vpv4_c0000gq/T/ellie-qa-2vgwx8w3
run.py isolates profiles/caches; installed-run.py also removes PYTHONPATH.
dist/ellie-0.3.5-py3-none-any.whl SHA256:
5682f9681eb5610fc436646475fa24cfbf0f421dcaa12c9c38144cf44b52a955.
install_smoke.py and UI fixture/screenshots remain local, outside Git. QA-only
browser tabs and fixture servers were closed. The actual user executable was
upgraded separately using isolated profile/cache variables. Restart active
agents/viewer to load it. Real pending jobs were not replayed; authenticated
provider behavior, model quality/live recap and PyPI publishing remain open.

## Capture transport fix and fresh reads (0.3.4, 2026-11-21)

A read-only operational check found live memory writes continuing while
background extraction failed before a model could run. The generated Codex
command ignored user configuration and then created disabled MCP entries with
no transport. Codex still validates those entries. Quoted dotted CLI override
keys also produced incorrect names, so an initial transport-only repair did
not handle server names containing dots. A real CLI regression reproduced
both failures under temporary profiles before the final fix passed.

Codex overrides now use an inline TOML server map with exact quoted names,
enabled=false and inert commands pointing to nonexistent paths in the temporary
extraction directory. External MCP remains disabled, with read-only sandbox,
no shell/hooks/plugins/apps, ephemeral sessions and no API keys. No user
configuration is rewritten. Tests cover ordinary, hyphenated, dotted and
quote-containing server names using real Codex mcp list without model/auth.

The operational check also found an existing briefing older than a subsequent
live save. Hook/install guidance now requires a fresh load for latest-progress
questions while preserving the user's source selection. status's tool
description clarifies that it returns inventory/health, not current work.

All 53 relevant session/capture/hook/MCP/install tests pass on Python 3.10.20
(112.2s) and 3.15.0a7 (114.4s). The original red/green config-parser regression
and fake extraction subprocess also pass on 3.14.3. No unrelated runtime/UI
code changed; the 132-test 0.3.3 baseline remains recorded below. Real failed
jobs were not retried, memory/bindings were not changed, and no authenticated
extraction was run during this read-only check. Provider/auth/schema success
and recovery of those jobs still require operational verification.
The isolated Python 3.10 installed wheel passes real Codex config validation,
both hook entrypoints, scoped no-history loading and MCP initialization with
zero model calls. The user executable was separately upgraded to 0.3.4 using
isolated profiles; all 31 runtime files match the tested wheel. A subsequent
read-only health check still reports the old failed jobs: updating code alone
does not claim or acknowledge a capture retry. No private project content,
session identifiers or user configuration is included in the regression tests.

## Memory content previews (0.3.3, 2026-11-21)

The user clarified that the picker must explain what each memory is about;
preferring a summary over an opening message did not meet that requirement.
Choices now show a Covers description, up to three saved topics, state and
next step where present. Chat instructions explicitly require the preview to
remain visible even if native choice controls hide option descriptions. The
terminal conversation picker and dashboard cards show the same fields.

preview.py derives small redacted excerpts from saved goals, useful summaries,
historical item titles and per-conversation state. Generic completion text is
ignored, missing summaries fall back to saved topics, state-only handoffs are
described, and the raw chat opener is never the topic. No useful saved content
produces an explicit missing-description label rather than an invented topic.
Conversation state comes only from its own session snapshots, never another
chat's newer global workstream state. Shared-project picker text stays general.
All reads use Store; no migration, extra model call or extraction-schema change.

Regression loops reproduced the generic-summary and missing-preview failures
before implementing the fixes. Tests cover own-session provenance, state-only
handoffs, chat hooks for both agents, terminal selection and actual HTTP data.
All 132 tests pass on Python 3.10.20 (207.7s) and 3.15.0a7 (218.3s), following
34 focused passes on 3.14.3. JavaScript syntax checks pass. The isolated 3.10
installed wheel's real hooks produce Covers/State/Next previews for both
agents from a generic-summary fixture, keep full bodies unloaded, preserve a
subsequent no-history selection, and pass MCP initialization. No model calls
or runtime dependencies were added. Live agent rendering of these new preview
lines and visual dashboard layout remain unverified. Existing frozen menus
need a new chat after restarting the agent; real profiles/memory are not edited.
The user tool was separately upgraded to 0.3.3 with isolated profile/cache
directories; its 31 runtime files match the tested wheel. No real-profile
ellie install was run. Existing installed hook paths remain valid.

## Conversation label fix (0.3.2, 2026-11-21)

The user's screenshot shows the first-reply picker in Codex 0.171.0 after a
normal greeting, confirming that the agent displayed the menu. It
also exposes an old conversation's casual opening message as its label. No
selection/load action or automatic extraction was demonstrated by that image.

The cause is list_conversations preferring the stored opening-message title
over a saved handoff/capture summary. It now prefers the summary and retains
the opener only as a fallback. The shared catalog fixes chat, CLI, MCP and UI
labels without rewriting old memory or changing IDs, bindings, extraction
schema or model calls. An already displayed picker keeps its frozen labels;
start a new chat to receive the improved ones. README explains this distinction
between a conversation label and a workstream name.

The regression reproduced the exact label-precedence failure before the fix,
then passed through MemoryService.conversations with unchanged session data.
The real hook subprocess regression checks summary labels for both agents.
All 126 tests pass on Python 3.10.20 (217.1s) and 3.15.0a7 (227.6s); the final
synthetic-label regressions also pass on 3.14.3. The isolated installed 3.10
wheel passes both hook entrypoints and MCP initialization with no model calls
or runtime dependencies. The user's executable was separately upgraded to
0.3.2 with isolated profiles; all 30 runtime files match the tested wheel.
No real agent configuration or private memory was changed. Tests use invented
conversation content, not the user's session files or copied memory.

## Chat memory picker (0.3.1, 2026-11-21)

The user wants a picker inside ordinary Codex/Claude chats without typing an
Ellie command. New unselected sessions now inject a numbered catalog and ask
the agent to show it on its first reply to a normal message, then wait before
starting the task. Conversation titles/dates/counts, named workstreams, Start
fresh, shared project memory when present, and More choices are available.
Old memory bodies are not injected before the choice. The client can render
a native choice control or a numbered text list; hooks do not start a model
turn before the user's first message.

Choices are frozen through Store so parallel captures cannot renumber the
displayed catalog. bind/load marks the context selected and removes the
temporary picker. Strict conversation filters and no-history remain intact.
Launcher choices, existing legacy bindings, and resumed selections skip the
question. Projects with no saved context skip it; empty automatic destinations
and archived workstreams are omitted. Catalog rows stay within the hook budget
and a More option reaches the full catalog. Updated install/MCP guidance and
README describe this behavior. The original spec remains unchanged.

Validation: 32 focused hook/install/conversation/MCP tests passed on Python
3.14.3. The clean Python 3.10 installed wheel passed real hook subprocesses for
both agents, source exclusion/selection checks and an MCP initialize round-trip
with isolated profiles and no model calls. Its metadata has zero runtime deps.
All 125 tests pass on Python 3.10.20 (166.9s) and 3.15.0a7 (177.6s). Live model
compliance with the prompt and a native choice widget remain unverified.

Current isolated development runner and wheel are under
/private/var/folders/93/djm21yqn3979_wbdq5vpv4_c0000gq/T/ellie-picker-gozwbkpb.
The older development temp root below has expired. run.py isolates all agent,
memory, XDG and uv directories; smoke.py checks the installed wheel using -I.
No real agent configuration or private memory files were changed by this work.
The existing user tool executable was upgraded separately to 0.3.1 using the
same Python 3.14 interpreter and isolated configuration/cache directories;
all 30 installed runtime files match the tested wheel. Existing hook command
paths remain valid. Restart agents for new MCP guidance; ellie install can
refresh the expanded instruction block, but was not run against real profiles.

## README update (2026-11-20)

Expanded installation prerequisites, clone/setup commands, agent-specific setup,
and upgrade steps. The guide now distinguishes installing the executable from
registering MCP/hooks, explains restart and Codex hook trust, supports starting
agents normally, and walks through the local UI and conversation selection.
Troubleshooting covers a stopped/suspended UI server, occupied ports, empty
memory views, ELLIE_HOME mismatches, and missing capture timestamps.

Documentation-only change. Verified the documented CLI/uv flags using help
commands with temporary HOME/CODEX_HOME/ELLIE_HOME/Claude/XDG/uv-cache paths;
no memory was created. Markdown fences and git diff whitespace checks pass.
The application version and runtime behavior remain 0.3.0. The previous full
119-test Python 3.10/3.15 results remain the runtime baseline; no full rerun was
needed for prose changes. No real agent profiles or private memory were read
or changed for this documentation task.

## Active extension: conversations and automatic capture (2026-11-19)

User approved the claude-mem-inspired improvements and specifically requires
selecting source conversations per project, at item granularity, while excluding
others. Implementation is complete in 0.3.0.

First slice: conversation provenance and historical versions are stored through
Store in sessions/index.json. New source filters cover load/get/recall/timeline,
briefings, startup flags and the picker. Explicit session_id bindings isolate
parallel MCP chats. Added conversations, bind and timeline tools (17 total).
47 focused tests pass, including real MCP subprocess and CLI exclusion checks.

Second slice: native Codex/Claude lifecycle commands now bind normal sessions,
inject compact context, and queue durable checkpoints. Background workers batch
complete new JSONL records, preserve newly queued generations during extraction,
and retry CLI failures at most three times. Hooks never call a model directly.
Installation/uninstall preserve other hooks and permissions. Private text and
common secrets are filtered from new Ellie-owned archives and model input; pause,
exclude/include, and archive-off controls are available. Existing raw archives
are not retroactively changed. Capture health includes observed/saved/captured
times, pending work and errors. 116 tests pass on Python 3.14.3.

Third slice: the dashboard has conversation selection, server-side source
filtering, historical details, per-item source labels, save/capture health, and
a startup-command copier. --no-history starts without old context. Agent content
calls missing session_id fail closed once bindings exist. Historical snapshot
replay and active-session explicit retry have regression coverage.

Final validation: 119 unittest tests pass on Python 3.10.20 and 3.15.2. The clean
Python 3.10 wheel serves its packaged UI, registers 18 MCP tools, preserves strict
conversation versions and scope, and runs the installed hook entrypoint with no
model calls. Fresh install to dry-run startup took 3.29 seconds. Metadata has no
runtime dependencies; schema remains 11 top-level properties. Node syntax and
temporary DOM tests passed project switching, source choice, search, historical
details, clipboard, timeline, no-history and empty state without DOM errors.
Visual layout remains unverified because the browser bridge is unavailable.

No authenticated model run or real agent-profile edit has been performed. Codex
hooks were stable/enabled under a temporary profile. The installed user CLI is
updated separately; the user must run ellie install, restart the client, and
review/trust Codex hooks with /hooks to activate automatic capture. Only source,
tests and development docs are committed/pushed; never the user's real memory.

Extension commits: fc03930 (provenance/selection), 6d8d0bc (hooks/privacy/capture),
and the following dashboard/integration commit. Wheel: dist/ellie-0.3.0-py3-none-any.whl.
Isolated smoke: temporary-root/package-smoke-conversations-final/result.json.
DOM smoke: temporary-root/ui-dom/smoke.cjs (temporary jsdom; not a runtime dep).
Remaining limits: legacy untracked sources/versions cannot be reconstructed;
single JSONL records over 1000000 bytes remain pending; live authenticated
extraction/provider behavior and browser layout need separate verification.

## State

All eight requested implementation/review milestones are complete. The original
spec.md is unchanged. See ACCEPTANCE.md for every §19 criterion and its scope.
The original 93 unittest tests passed on Python 3.10.20, 3.14.3, and 3.15.2.
The 0.2.0 dashboard brings the suite to 100 tests: all pass on 3.10.20 and
3.15.2, and the seven dashboard tests also pass on 3.14.3. No automation failures
remain.

The final wheel was installed into an isolated uv tool environment with
PYTHONPATH unset. Fresh local install through dry-run startup took 5.97 seconds;
the registered installed MCP command successfully lists all 14 tools. Wheel
metadata has no runtime dependencies, and its modules/resources match source.
Artifact: dist/ellie-0.1.0-py3-none-any.whl (ignored build artifact).

## Local dashboard (0.2.0)

The user's follow-up requested an HTML UI. `ellie ui` now opens a loopback-only
dashboard with project navigation, workstream/type/archive filters, ranked
search, goals/state/next steps, complete item fields and memory text, copy,
and saved log/capture activity. It refreshes every 15 seconds while visible.
Use `--no-open` to print the URL or `--port 0` to select a free port.

The server uses stdlib only and Store for saved data. It never loads agent
context, scans agent session roots, starts extraction, or writes memory. Search
uses the existing SQLite cache. Foreign Host/Origin/cross-site requests and
mutation methods are rejected. User text never becomes HTML. Packaged assets
make the installed tool self-contained and require no network.

Verification: real HTTP requests and CLI subprocesses cover content, search
ranking, archives, capture records, empty stores, path/method/origin boundaries,
unchanged document/repo bytes, and graceful shutdown. A clean Python 3.10 wheel
installation serves HTML/CSS/JS/JSON with PYTHONPATH unset; its MCP registration
still lists 14 tools and package metadata has no runtime dependencies. Node's
JavaScript syntax check passes. The browser plugin could not connect because
its privileged bridge was unavailable/untrusted, so browser interactions and
visual layout remain unverified. Do not describe this as browser-tested.

Wheel: dist/ellie-0.2.0-py3-none-any.whl (ignored build artifact).
Isolated installed-wheel smoke record: temporary-root/package-smoke-ui/result.json.

## Milestone commits

1. 40d6606 — paths, lossless model, locked file store, IDs, supersede/resolve.
2. 2dce7ec — FTS5/LIKE index, ranking, external edits, reindex.
3. d918285 — stdio MCP and all 14 tools, subprocess protocol tests.
4. b8c2687 — CLI, launcher, picker, history checklist, startup template.
5. c491ecb — idempotent safe install/uninstall and backups.
6. 7b27d54 — adapters, safe extraction, strict schema/retry, merge/background jobs.
7. 6394135 — backfill, doctor, README, interpreter and startup-race fixes.
8. This commit — acceptance report, corrupt-index recovery, final regressions.

## Next steps / open issues

- Public PyPI publishing was not requested/performed. Criterion 1 is not closed;
  local-wheel installation is verified, but public uv tool install ellie is not.
- Real authenticated native extraction, no-resume-history behavior, provider
  schema enforcement, live approval behavior, and Claude-generated recap remain
  unverified. Automated model-dependent verdicts use canned CLI processes.
- Use a separately authenticated isolated profile for live checks. Never copy
  the user's real credentials or run development/tests against real agent roots.
- If an already-running client retains a corrupt cache connection, restart it
  after ellie reindex quarantines/rebuilds the damaged cache. Markdown is intact.
- No known failing automated checks. Store is ready for another backend through
  its protocol; cloud, sync, and semantic search remain outside this release.
  Hooks for ordinary sessions are included in the 0.3.0 extension above.
- Visually check the dashboard in a browser when browser access is available,
  including narrow screens, search/filter combinations, and the details dialog.

## Development environment

Temporary root:
/var/folders/93/djm21yqn3979_wbdq5vpv4_c0000gq/T/ellie-dev-l1b5i_i2

run.py in that root runs commands with isolated HOME/CODEX_HOME/ELLIE_HOME,
CLAUDE_CONFIG_DIR/XDG/uv directories and source PYTHONPATH. The installed-wheel
smoke helper deliberately unsets PYTHONPATH and uses a separate tool directory.
Python 3.10 and 3.15 are under python/cpython-<version>-macos-aarch64-none/bin/;
Python 3.14 is /opt/homebrew/bin/python3.14. README also documents a fresh test
home setup that does not depend on these temporary paths.

The initial v1 development used real agent state only for the explicitly
requested read-only Step 0 inspection. Subsequent user-authorized operational
recovery and CLI upgrades are documented separately above. Development/tests
remain isolated from real agent configuration, memory and credentials. No API
keys are used; normal operational extraction runs through the owner's CLIs.
