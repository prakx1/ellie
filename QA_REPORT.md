# Ellie verification

## 0.5.0 light workspace — 2026-12-19

- Python 3.14: all 200 unittest checks pass (125.855s), including the new optional
  browser regression. Python 3.10: 199 pass, one optional browser test skips
  when Playwright is not configured (200 discovered, 149.701s).
- A wheel built from a temporary source copy installs on Python 3.10 with zero
  runtime dependencies. Its four UI assets match source bytes. With PYTHONPATH
  unset, all 14 UI tests pass against the installed wheel (9.484s), including
  the browser regression using a separate temporary Chrome profile.
- Ten additional browser scenarios verify populated/empty counts, project
  search and switching, ranked search/type filters, keyboard tabs, item details
  and copying, selected-conversation isolation, launch commands, message
  pagination and copying/exporting all 55 synthetic prompts. Escape returns
  focus; reduced motion disables animation. No browser page errors occurred.
- Responsive checks cover 1440, 1024, 768, 390, 360 and 320px, including
  eight-digit summary values without clipping or page overflow. Separate checks
  cover a failed-capture notice, an initial HTTP failure, retry recovery, no
  projects, and rendering off-screen cards after scrolling and browser paint.
  Desktop overview, conversation selection, details, prompts and mobile
  screenshots were visually reviewed. This is not a full accessibility audit.
- The browser unittest asserts memory, session registry and native transcript
  bytes are unchanged. Existing HTTP tests retain origin/method/CSP and untrusted
  content coverage. JavaScript syntax and Git whitespace checks pass.

All fixture data and development HOME/CODEX_HOME/ELLIE_HOME/Claude/XDG/browser
roots are temporary. Published images contain fictional demo projects only.
No real-memory reads, model calls, private-queue replay or normal-profile changes
are part of UI verification. Authenticated provider checks, usage accounting and
benchmarking remain deferred by the owner.

## 0.4.4 resumable large-record capture — 2026-12-18

Reproduced both Codex and Claude incremental captures failing with
`one transcript record exceeds the automatic checkpoint limit` on a single
large ordinary text row. Separately reproduced `capture --wait` returning with
unprocessed pieces. Both regressions pass after bounded continuation and drain
handling, including a simulated pre-upgrade failed job with old registry fields.

- All 199 unittest checks pass on Python 3.14 (124.265s) and Python 3.10
  (151.816s). Focused capture/checkpoint/hook coverage passed 63 checks before
  the final archive bookkeeping change; the full suites include that change.
- Fragment reconstruction retains every projected Unicode character and JSON
  escape. Privacy filtering runs before splitting, so private text/credentials
  cannot leak across a fragment boundary. Complete raw archive spans reconstruct
  both agents' source files byte-for-byte in the unfiltered synthetic case.
- Failed validation keeps the previous successful character cursor. A fresh
  worker resumes that exact piece and captures later appended rows. Physical
  Codex branches retain independent hashes, offsets and archive references.
  Pause/exclusion stops model invocation without losing progress.
- An unfinished row changed during a gated model call fails before merge or
  checkpoint advancement. Changed projections, invalid cursors, insufficient
  fragment budgets and incomplete JSONL boundaries are rejected explicitly.
- A wheel built from a temporary source copy installs on Python 3.10 with no
  runtime dependencies. With PYTHONPATH removed, all eight new focused checks
  pass (17.431s). The strengthened legacy-registry CLI retry also passes from
  the installed wheel and source Python 3.14.

The 3.10 full run emitted subprocess ResourceWarnings in a failed-capture path;
the focused timeout/unsupported-flag test passed again under tracemalloc with
ResourceWarnings enabled and no warning. This observation was not reproduced;
no remaining fixture process was found. Keep it as a cleanup follow-up if it
recurs. Functional assertions passed in both full runs.

Tests use isolated HOME/CODEX_HOME/ELLIE_HOME/Claude/XDG roots and fake model
processes. This does not certify authenticated provider extraction quality.
The source projection still materializes one raw JSONL row in memory. Existing
memory-context, nonincremental cross-agent and message-export read limits remain.
The real private capture queue was not replayed during this development pass.

## 0.4.3 searchable numbered user messages — 2026-12-15

- All 191 unittest checks pass on Python 3.14 (174.808s) and Python 3.10
  (199.469s), using isolated HOME, CODEX_HOME, ELLIE_HOME, Claude and XDG roots.
  Model-dependent existing tests still use canned agent scripts.
- New CLI regressions find an unregistered chat in an explicit extra Codex
  profile, list available native chats and export exact numbered text without
  changing source/store/repository bytes. Ambiguous searches require an ID;
  unique prefixes work, exclusions are honored, and foreign native histories
  are rejected even with misleading Ellie registry associations.
- History regression covers injected skills in both Codex event/response
  formats, structured answers, malformed answer warnings, redaction, paired
  records and repeated user input. Existing branch, bounded-parent, archive,
  pagination, read-limit and privacy checks still pass.
- Real local HTTP requests verify numbered text export includes all 55 fixture
  messages across pages. A private Node harness runs the actual clipboard click
  handler with a 50-message visible page and a 55-message export, checking all
  messages, numbering, pinned branch and selected-conversation parameters.
  JavaScript syntax validation passes. Browser interaction testing could not
  start because the Chrome tool reported an existing profile lock.
- A wheel built from a temporary source copy installs in a clean Python 3.10
  environment. With PYTHONPATH removed, its CLI verifies custom-profile topic
  search, unregistered conversation listing, numbered/JSON output, skill and
  answer filtering, packaged search/UI files, no source writes and no runtime
  dependencies. No real transcript, credential, private memory or project
  content was used as a development fixture or committed.

## Operational queue recovery — 2026-12-14

Ran an owner-authorized recovery pass against private application state, with
development checks kept in temporary profiles and fictional stores. Audited
native identity, project ownership, source availability, privacy policy and
physical checkpoint progress before taking action. Exact-identity recursive
native and owned-archive searches did not recover the unavailable transcripts.

The private quarantine helper passed eight unittest checks on Python 3.14 and
3.10. Coverage includes byte-exact job/registry backups, unchanged-job hashes,
excluded conversations, worker locks, source revalidation, missing sources,
preserving a newer successful record, and legacy records without a capture
state. Each live quarantine was revalidated and its backup/quarantine SHA-256
matched the original. Registry comparisons verified preserved item IDs,
historical snapshots, context and source checkpoints. Missing sources remain
explicitly unavailable; quarantining a job did not count as a completed capture.

Retried the valid inactive job using the installed CLI-based capture path and
the user's existing login, with API-key variables and CLI shim paths removed.
Backed up its target project first. Capture completed, its queued job finished
normally, and its source file hash was unchanged. Its source checkpoint matched
the exact latest native version. The active conversation advanced past fresh
verification watermarks, with later activity left to normal incremental capture.
The excluded job remained byte-identical and no failed active jobs remained at
final verification.

All operational manifests, transcripts, backups, IDs and private project names
remain outside Git. No runtime code changed, so the unchanged 188-test 0.4.2
baseline was not rerun. This was operational recovery, not the pending isolated
authenticated provider/picker end-to-end suite.

## 0.4.2 capture isolation — 2026-12-14

Reproduced automatic capture resolving an unselected question in a bound
memory, using both fake Codex and Claude processes. Before the fix, capture
reported success and also wrote a preceding note from the invalid batch.
An additional regression reproduced duplicate-title reuse attaching an
unselected item's historical body to the current conversation.

The shared capture policy now checks source membership and writable owning
memories for decision supersedes and question resolutions. Full-batch preflight
and merge-time checks reject invalid references before memory-content writes.
Queued/live permissions are intersected for model context; binding narrowing
during a model call aborts without a stale-context retry. Scoped Store duplicate
filtering prevents title matches from importing unselected history.

All **188 unittest checks** pass on Python **3.14.3** (133.4s) and **3.10.20**
(156.4s). The 12 new regressions cover unselected questions and shared decisions,
read-only source workstreams, valid selected/current references, direct merge,
stale queued context, corrected-output retries, original-scope widening,
real-subprocess binding changes, merge-time narrowing, duplicate-title leakage,
and within-batch/resumed deduplication. Rejected batches preserve Markdown
bytes, remain retryable, and do not advance capture as successful.

A clean Python 3.10 wheel passes **49 capture/store checks** (42.9s), with
checkout runtime imports excluded. All **34 runtime files** match source;
there are no runtime dependencies. Wheel SHA-256:
`55ab4dae344d660330a69c537f87f3e16ac8312bc8801f517232f9c19165cc4e`.
Git whitespace checks pass. All development profiles, sessions and model
responses are temporary and fictional; no authenticated provider test was run.

Installed 0.4.2 matches all source runtime files. The previously observed
pre-upgrade worker had finished by deployment, so no worker was stopped and
no pending job was replayed or migrated. Queue recovery, live provider testing,
and the other benchmark blockers remain outside this owner-requested fix.

## 0.4.1 empty-project counts and foreign hooks — 2026-12-08

Reproduced the default empty-project selection through the live snapshot API
and a fresh browser. Populated projects returned nonzero item/type counts and
rendered them correctly. Header-only operational inspection identified Codex
hook cwd/session-owner mismatches behind invalid registrations and failed jobs.
Personal source messages were not used as test fixtures or committed artifacts.

Regressions exercise foreign hooks performing no store writes, legitimate
subdirectory hooks binding despite a partially written transcript tail, and
default selection of a populated project while explicit empty choices remain
empty. Fictional browser checks verify populated totals, failed empty-project
notices, archived-item visibility, and zero-history scope without widening.
The 390px mobile notice was visually inspected, with no page overflow.

All 176 unittest checks pass on Python 3.14.3 (312.2s) and Python 3.10.20
(335.1s), on a busy machine with unrelated CPU-heavy applications running.
The clean Python 3.10 wheel passes 15 focused UI/hook checks (22.5s).
JavaScript syntax and Git whitespace checks pass. All 33 wheel runtime files
match source, with no runtime dependencies. Wheel SHA-256:
`08ca8b8eec4a6a232b76a0af01786316933b45e8a1817feef3828b48ae976203`.

Installed 0.4.1 runtime matches source; the restarted dashboard serves the new
JavaScript and opens a project with saved items by default. Existing failed
jobs and empty registrations remain intact for a separate recovery pass.

## 0.4.0 conversation messages and export — 2026-12-05

All **173 unittest checks** pass on Python **3.10.20** (133.6s) and
**3.14.3** (114.2s), using only temporary profiles, stores and fictional
sessions. The new coverage exercises native Codex/Claude messages while
extraction is failed, source order, pagination, mixed Codex event/response
formats, private text, credentials, tool/meta records, image placeholders,
project/exclusion boundaries, incomplete records, read limits, exact parent
prefixes, branch isolation, legacy replay deduplication, genuine repeated
prompts, incremental archives, initial full archives and missing-parent fallback.

Real subprocess CLI and HTTP checks verify plain-text/JSON export, full export
beyond the first 50-message page, malformed ID rejection, selected-context
boundaries, no transcript content in ordinary snapshots, and no mutation of
native files or repositories. JavaScript syntax and Git whitespace checks pass.

Real-browser checks with fictional conversations verify Codex and Claude views,
50/5 pagination for a 55-message conversation, all-message text/JSON exports,
successful clipboard copy, Escape dismissal, literal HTML rendering, privacy
filtering, source-selection controls, and branch switching with exports pinned
to the selected physical history. Legacy replayed branches show 55 messages,
rather than 110. Desktop and actual 390px mobile layouts were visually inspected;
the mobile history pane has no horizontal overflow.

The final wheel has **33 runtime files** matching source, no runtime
dependencies, and passes **25 focused history/CLI/UI checks** in a clean Python
3.10 environment (10.4s), without importing checkout runtime code. SHA-256:
`76836c5698695b344b7d95b1936831b23e0dee8346c03932387adbea3d52492c`.
The owner installation is 0.4.0, all installed runtime files match source, and
the restarted dashboard on port 8767 serves the tested history JavaScript.
Operational verification reads static assets; personal transcripts and memory
are not development fixtures or committed artifacts.

Availability limits are explicit: a 32 MiB combined read budget, 4 MiB record
limit, and missing/upstream-truncated source history can yield a partial prefix.
These checks do not complete pending authenticated provider tests or resolve
the previously recorded extraction benchmark blockers.

## 0.3.9 dashboard number readability — 2026-12-04

Improved the owner-requested summary and project-card numbers: larger bold
totals, darker labels, locale-aware grouping, tabular figures, and project-count
badges that remain rendered on mobile. A two-column layout at medium widths
and wrapped-label spacing on mobile keep counters readable without clipping.

All 11 existing UI tests pass on Python 3.14.3 in 6.0s. JavaScript syntax and
Git whitespace checks pass. Real-browser checks use only fictional projects in
temporary profiles: 320/390/768/1024/1440px viewports, zero/ordinary/large grouped
values, no clipped counters or page overflow, mobile badges visible, and text
contrast of 5.37:1 or better for the affected elements. Desktop/mobile views
were visually inspected. The wheel matches all 31 source runtime files and has
no runtime dependencies. The full backend suite from 0.3.8 was not rerun for
this presentation-only change.

The owner installation is 0.3.9. After restarting the local dashboard, read-only
HTTP checks confirm that served CSS and JavaScript match the tested source.
Native configuration and saved memory were not used as development fixtures;
private screenshots and memory contents remain outside the repository.

## 0.3.8 dashboard performance — 2026-12-03

Reproduced a slow snapshot with fictional projects in temporary profiles. A
45-project, 2,592-item store took 4.05–4.16 seconds to return an empty selected
project. Profiling found 11,006 frontmatter reads and 276 memory-file reads in
one snapshot. Resolving the document name once removes repeated whole-document
splitting; a per-server parsed-document cache uses Store versions and builds
detailed payloads only for the selected project. Metadata stays request-local,
and final responses/source selections are never cached.

The same synthetic cold snapshots now take 0.15–0.17 seconds. Warm HTTP
snapshots take 0.06–0.09 seconds; a 900-item project (about 3 MB of JSON) takes
0.12–0.14 seconds. Chrome loaded that project in 145 ms and rendered all 900
library cards in 123 ms. A selected-chat view retained its 300 matching items
across refreshes, with no error or page overflow. These are local observations,
not cross-machine performance guarantees.

| Check | Result |
| --- | --- |
| Full source suite, Python 3.10.20 | 159 passed in 127.7s |
| Full source suite, Python 3.14.3 | 159 passed in 109.7s |
| Clean Python 3.10 wheel: UI, parser/version regressions, external-edit search | 14 passed in 6.3s; source imports excluded |
| Runtime comparison | All 31 wheel/source/installed files match; version 0.3.8; no runtime dependencies |

Regression tests failed before the fix for repeated frontmatter parsing,
content reads during version checks, and reparsing unchanged HTTP refreshes.
Tests also cover external edits to other projects, metadata-only updates,
archives, deletions, newly registered projects, historical source filtering,
HTTP boundaries, and read-only operation. The Store interface is unchanged.

Separately, read-only operational checks found a 5.11-second snapshot response
before the update while static assets loaded in milliseconds. After updating
the installed package and restarting the dashboard, the first snapshot took
0.27 seconds and repeat requests took 0.09–0.11 seconds. The largest project's
response took 0.18 seconds. Live capture continued independently, so these
operational timings are not a controlled benchmark. No private store contents
were copied into fixtures or committed; only synthetic data was used for
development, profiling, and automated/browser tests.

## Live Claude operational capture — 2026-11-27

An owner-initiated conversation provides the first observed normal-profile
Claude capture evidence: successful startup/stop hooks, two completed MCP
finding saves, and two additional items from automatic extraction with matching
Claude/auto conversation provenance. Capture is done, the saved source version
matches the current native file, and no jobs are pending or failed for the
project. The configured extraction engine is the source agent.

The session's 60-second prompt-hook cancellation explicitly names the separate
claude-mem plugin. Ellie's recorded startup/stop/tool hooks exited successfully
in 0.294–1.074 seconds. No Ellie code or integration changes were needed for
this reported timeout, and the other plugin was not disabled.

Verification used read-only operational metadata and trace inspection. No new
model calls, chat replay, user-repository writes or private test fixtures were
introduced. This confirms the observed workflow; it does not complete the
separate authenticated isolated-provider suite or establish provider behavior
for every possible conversation. Private identifiers/content remain local.

## 0.3.7 physical history and checkpoint repair — 2026-11-26

Synthetic regressions reproduced shared logical IDs across distinct Codex
rollouts, false ancestry cycles, missing physical parents, cursor reuse inside
another branch, ambiguous matching despite an explicit transcript, and image or
duplicated-command records exceeding the model input budget. Capture now tracks
physical sources separately while preserving logical conversation provenance.
Each source has its own successful checkpoint; resumed branches retain theirs.

Model text fits the CLI's one-MiB input limit after reserving instructions,
selected memory context and a bounded schema correction. Opaque images,
encrypted reasoning, internal replay metadata and exact derived command
duplicates become explicit placeholders; replacement message history remains.
Tests retain ordinary command/text content, validate raw-byte cursor boundaries,
restore archives, assert the source is unchanged, and keep truly oversized text
as a retryable failure. Codex and Claude image formats are covered.

All development checks use temporary HOME/CODEX_HOME/ELLIE_HOME/Claude/XDG
profiles and synthetic data. A native Codex test persists a branch and forks it
again through an unauthenticated loopback responder, asserting that extraction
leaves all existing transcripts unchanged. These deterministic checks do not
substitute for authenticated provider-quality verification.

| Check | Result |
| --- | --- |
| Full source suite, Python 3.10.20 | 155 passed in 141.4s |
| Full source suite, Python 3.14.3 | 155 passed in 123.1s |
| Regressions from a clean installed wheel | 10 passed in 9.1s |
| Wheel/source/user-install runtime comparison | All 31 files match; version 0.3.7; zero runtime dependencies |

Operational recovery is performed separately using the owner's installed CLI.
Queue and project metadata are backed up locally outside Git. Legacy cursors
are migrated only after exact archive/source comparison; a moved-source job is
retired only after locating its valid counterpart and verifying its live items
remain saved. Existing memory is not moved across project namespaces. Normal
Claude login is confirmed; authenticated isolated Claude extraction remains a
separate pending verification. No private project names, IDs, memory, transcripts
or recovery artifacts are included in this repository.

All ten identified valid failed jobs subsequently saved a checkpoint through
the owner's Codex CLI. Two finished; eight large histories remain queued.
The final operational audit finds zero failed jobs/registry records, all 578
backed-up item IDs preserved, ten original source prefixes unchanged, historical
Markdown unchanged, no duplicate IDs and SQLite quick_check ok. The restarted
viewer serves all 15 registered entries. This is bounded recovery evidence;
queued histories are still catching up and some legacy/live-only entries have
no completed automatic extraction to assess.
The normal-profile doctor also passes all 21 checks, including Claude login,
MCP registration and lifecycle hook configuration.

## 0.3.6 project identity repair — 2026-11-25

A regression reproduced a hook capture retaining its local project ID after
adding a Git remote. New job keys include the project and conversation. An idle
older job for the exact source is retired only after the replacement is durable;
unchanged legacy jobs remain compatible. Old memory files and project-local
item IDs are not moved or merged, and current source restrictions are retained.

A second regression reproduced a remote changing while a model was running.
Capture now rechecks project identity before merge. Tests also verify that
paused/excluded capture and an archives-off policy cannot be bypassed, active
job locks are respected, and successful capture continues under the new ID.
The original transcript/project validation remains intact.

| Check | Result |
| --- | --- |
| Full source suite, Python 3.10.20 | 147 passed in 151.5s |
| Full source suite, Python 3.14.3 | 147 passed in 141.6s |
| Four regressions from a clean installed wheel | 4 passed in 13.3s |
| Wheel/source/user-install runtime comparison | All 31 files match; version 0.3.6; zero runtime dependencies |

All development tests use temporary agent profiles and synthetic projects.
Native Codex checks continue using the unauthenticated loopback responder.
The user's separately authenticated test-profile suite remains pending.
Operational recovery of existing private jobs is separate from these test
results; private data and recovery backups stay outside the repository.

Separately, user-authorized operational retries saved four checkpoints across
three previously failed Codex conversations. The two smaller histories finished;
the live viewer reports zero failed captures and one remaining large backlog.
Original transcript prefixes and old local-project Markdown match the local
backups. This verifies those Codex recovery calls, not Claude provider behavior
or the still-pending isolated authenticated suite.

## Historical 0.3.5 verification

Date: 2026-11-22. This report covers the current implementation, including the
conversation picker, content previews, dashboard and automatic checkpoints.
It supplements the historical v1 review in [ACCEPTANCE.md](ACCEPTANCE.md).

### Result and scope

All exercised checks pass after fixing four reproducible bugs. This is not a
claim that every possible input or live provider behavior is bug-free.

Every development test uses temporary HOME, CODEX_HOME, ELLIE_HOME,
CLAUDE_CONFIG_DIR and XDG directories. No real agent configuration, session
files or private memory was used, changed or copied into fixtures. No API keys
or authenticated external model calls were used. Fixtures contain invented
project data. The normal installed executable was updated separately.

### Test runs

| Runtime / installation | Result | Time |
| --- | --- | --- |
| Python 3.10.20, source | 141 passed | 176.1 seconds |
| Python 3.15.0a7 preview, source | 141 passed | 185.0 seconds |
| Python 3.10.20, clean installed wheel | 141 passed | 174.4 seconds |
| Python 3.14.3, installed user executable with temporary profiles | 141 passed | 86.3 seconds |

The wheel suite runs with PYTHONPATH unset and the installed interpreter;
source layout cannot accidentally supply missing package modules/resources.
These runs were performed on macOS arm64; Linux and Windows were not executed.
The build has 31 runtime files, zero runtime dependencies and the unchanged
strict extraction schema. JavaScript syntax and Git whitespace checks pass.
Native versions: Codex CLI 0.171.0 and Claude Code 2.1.278. Final strengthened
native-session parsing and MCP privacy assertions were additionally rerun.

### Feature coverage

| Area | Result | Evidence |
| --- | --- | --- |
| Projects and paths | PASS | Remote normalization, folder aliases, subfolders, clones, worktrees and rejection of unsafe paths/store roots. |
| Markdown and items | PASS | Byte-exact parsing, Unicode/CRLF, unknown fields, IDs, concurrent writes, superseding, resolving, locks and atomic failure recovery. New checks cover nested headings, duplicate state and incomplete fences. |
| Search | PASS | FTS5, LIKE fallback, ranking, superseded filters, external edits, corrupt-cache recovery and reindexing. |
| CLI | PASS | Status/new/show/edit/log/archive/restore/import/recall/brief/projects/link/config/where/reindex, launch picker, history checklist, passthrough, cancellation and BrokenPipe. |
| MCP | PASS | Real stdio subprocesses, initialization, 18 tools, invalid requests, retry deduplication and interleaved conversation bindings. |
| Conversation history | PASS | Provenance, historical item versions, selected-source exclusion, no-history, timeline, previews, per-chat goals/state and fresh reads after parallel saves. |
| Hooks and checkpoint workers | PASS | Both agent entrypoints, durable/coalesced jobs, incremental byte cursors, generation races, worker ownership, startup recovery and explicit retries. Canned CLI outputs drive extraction. |
| Extraction and merge | PASS within test scope | Valid/invalid/retried JSON, timeout/missing output, read-only flags, environment filtering, live handoff preservation, archives and pending-job retention. |
| Native Codex startup and fork | PASS with local responder | The actual Codex binary completes fresh ephemeral extraction outside Git, submits the strict schema, writes JSON, and forks a native temporary session without changing its source transcript or adding a rollout file. |
| Native Claude flags | PASS | The installed CLI accepts the full extraction flag set. Actual Claude-generated JSON remains unverified; canned Claude subprocess tests cover Ellie's parsing/merging/retry paths. |
| Install/uninstall | PASS | Real Codex and Claude registrations in fresh temporary profiles, idempotent repeated install, absolute interpreter, backups, owned-hook removal and preservation of other servers/memory. |
| Backfill and doctor | PASS | Confirmation, oldest-first capture, limits, agent filtering with another agent's failed jobs, diagnostic success/failure cases, malformed state and write errors. |
| Privacy | PASS | Secret/private-block filtering, pause/resume, conversation exclusion, archive-off, source restrictions and no repository mutations. |
| Dashboard HTTP | PASS | Packaged assets, API/search, read-only methods, loopback/origin/path boundaries, historical versions, empty state and graceful shutdown. |
| Dashboard browser | PASS | Real Chrome: previews, selected history, open historical question details, scoped search, no-history, startup commands, actual copy-button success, project switching, activity and refreshing saved changes without widening scope. |
| Responsive/visual checks | PASS for exercised views | Inspected desktop and narrow screenshots; real emulated 390×844 mobile viewport and 1440px desktop have no page overflow. No application console errors/warnings were observed. |

Real install → repeated integration setup → first dry-run launch took
**7.04 seconds**. The checkout sentinel, stored memory and unrelated MCP
registrations were preserved through uninstall. The viewer's Markdown/session
registry hashes remained unchanged after browser interaction; a separate
synthetic writer was used to verify refresh of newly saved state.

### Bugs fixed by this audit

1. **Native capture stopped before reaching a provider.** Extraction uses a
   temporary working directory, but Codex required `--skip-git-repo-check`.
   Added the flag and its compatibility check. The new real-Codex/local-SSE
   regression failed with the exact startup error before passing after the fix.
2. **Agent-filtered backfill reported unrelated pending jobs as failures.**
   Pending jobs now follow the requested agent filter, including the
   claude-code alias; other agents' jobs remain untouched.
3. **Previews could show a Markdown section label as the topic.** They now
   skip generic Goal/Current state/Next steps labels and use the content below.
4. **Markdown handoffs could leave stale current state.** Summary writes now
   remove redundant wrapper headings, contain nested headings, close unfinished
   code fences, and replace legacy duplicate summary blocks on explicit writes.
   Parsing alone remains byte-exact; historical conversation snapshots remain
   available and unrelated sections/items are preserved.

### Native CLI testing boundary

The native Codex tests run the real CLI against a loopback-only canned Responses
server with authentication disabled. They test startup, flags, streaming,
schema submission, output files and history behavior. The responder does not
call a model. This closes the earlier configuration-only test gap without
using anyone's login or credentials. See [test_native_codex.py](tests/test_native_codex.py).
The provider configuration is described in the
[official Codex reference](https://learn.chatgpt.com/docs/config-file/config-reference).

### Still unverified or outside this release

- Actual authenticated Codex/Claude provider extraction, provider-side schema
  enforcement, extraction quality and live Claude recaps require a separately
  authenticated temporary profile. Existing private capture jobs were not
  replayed by this audit, so their recovery is not certified here.
- The chat picker is rendered by the agent. A previous user screenshot proves
  the first-reply picker appeared; live model compliance with every updated
  preview instruction is not guaranteed by the hook/browser tests.
- A public PyPI release was not performed. Installation from this repository
  or a local wheel passes; v1 acceptance criterion 1's public-package clause
  remains open.
- Missing legacy historical versions cannot be reconstructed. The oversized
  incremental-record limit recorded by this earlier audit is addressed by the
  0.4.4 continuation work above.

Restart existing agents and a running UI server to load the updated code.
