# Doodle · Where Was I? — Linux desktop companion

**First target** · Ubuntu · GNOME Shell 46 · Wayland  
**Design goal** · One install, one companion, no browser or editor add-ons.  
**First question to answer** · “What was I working on before I switched away?”

## 1. Start with a work marker

Suppose you mark `Login.java` as your work, read some documentation and then open a cricket video. Your previous page is the documentation. Your work marker is still `Login.java`. Keeping those facts separate makes the companion useful on day one, even when it cannot judge why you switched tabs.

| Time | Observed event | Now | Before | Marked work |
|---|---|---|---|---|
| 10:00 | Focus editor and mark | Login.java | — | Login.java |
| 10:04 | Focus an approved document viewer | OAuth docs | Login.java | Login.java |
| 10:08 | Focus a permitted video player | Cricket highlights | OAuth docs | Login.java |
| 10:11 | Ask where you left off | Cricket highlights | OAuth docs | Login.java |

These are example labels with title mode enabled. A title is evidence about a window. It does not prove what the user read, which error they saw or whether they were distracted.

## 2. One install, two components

Keep the desktop code small because it runs inside GNOME Shell. Use a per-user Python service for the work that can grow over time. Both components ship together. The extension uses asynchronous calls over the user's session bus. Doodle exposes no HTTP port.

```mermaid
flowchart TD
    A["GNOME focus and title signals"] --> B["GJS observer and privacy filter"]
    B --> C["Session D-Bus"]
    C --> D["Python recall engine"]
    D --> E["Session timeline, marker and explained links"]
    E --> F["Panel face and recall menu"]
    F -->|"Mark, unmark or pause"| C
    F -->|"Confirmed moods and requested answers"| G["Doodle on Shell chrome"]
    G -->|"Explicit recall or open controls"| F
    H["Local visual preferences"] --> G
```

The panel and Doodle share one recall engine. The panel stays available when the character is hidden. The extension translates confirmed replies into cosmetic events. The companion has no method for editing code, opening apps, clicking, typing, running commands or switching windows.

| Boundary | Source | Responsibility |
|---|---|---|
| GNOME adapter | `gnome/extension.js` | Observe focus, approved titles and location. Filter before sending. Draw the face and menu. |
| Character | `gnome/character/` | Playback, movement, interaction, native sprites and explicit speech. |
| Preferences | `gnome/schemas/` | Separate visual settings and explicitly saved app grants. |
| Shell compatibility | `gnome/metadata.json` | Declare the extension UUID, GNOME 46 and normal user sessions. |
| Transport | `companion/service.py` | Accept requests from the GNOME Shell bus owner. Decode and validate the event. |
| Desktop evidence | `gnome/observer.js`, `gnome/panel.js` | Resolve identity, manage permission and window references, display evidence and previews. |
| Session | `companion/events.py`, `timeline.py`, `context.py` | Validate observations, retain spans and explain links. |
| Optional selected labels | `companion/adapters.py`, `accessibility.py` | Parse trusted formats and isolate scoped AT-SPI lookups. |
| Legacy core | `companion/core.py` | Update the three places and answer recall requests. Works without GNOME or a model. |
| Preview | `companion/demo.py` | Exercise the whole recall rule using invented events. |
| Lifetime | `where-was-i.service` | Tie the backend to the graphical session and bound crash retries. |
| Packaging | `manage.py` and the install, update, uninstall and doctor scripts | Manage per-user files, verify ownership and diagnose the installed copy. |
| Tests | `tests/` | Check behaviour, D-Bus message encoding, simulated Shell events and an optional isolated D-Bus session with a simulated Shell owner. |

### Graphical login and logout

Ubuntu's GNOME session binds to `graphical-session.target`. Its shutdown target stops the graphical session and requests a restart of the user message bus. The per-user manager can stay alive across both events. The old `default.target` link therefore missed the next graphical login.

- `WantedBy=graphical-session.target` places a weak dependency in that target's wants directory. The target orders itself after its wanted services by default. Adding the opposite ordering would risk a cycle. The service uses `After=graphical-session-pre.target` for the early session boundary. The [systemd target manual](https://manpages.ubuntu.com/manpages/noble/man5/systemd.target.5.html) describes this ordering.
- `PartOf=graphical-session.target` propagates session shutdown to the backend. `Type=dbus` associates readiness with ownership of `local.wherewasi.Companion`. Shell and the service may appear in either order. Neither waits synchronously for the other to become ready.
- `Restart=on-failure` handles errors and crashes. `RestartForceExitStatus=SIGTERM` also covers unexpected TERM, ordinarily treated as clean. An explicit systemd stop still suppresses restart. Five starts in 30 seconds and a two-second restart interval limit persistent failure. See the [systemd service manual](https://manpages.debian.org/bookworm/systemd/systemd.service.5.en.html).
- The extension watches the name without activating it. A missing owner costs no polling and a deliberate service stop remains effective. D-Bus activation would complicate this guarantee. Once the owner appears, the panel requests only an empty reset. A transient caller-registration race can produce a denial even after the service name exists.

### Installation boundary

The four management wrappers call `manage.py` with system Python. This helper stays in the repository. The 58-file payload adds thirty Python modules, two Shell modules and a permission schema to the seven Phase 1 files plus seven character modules, CSS, schema XML, a privately compiled schema and eight PNGs. It maps `assets/doodle/gnome/doodle/strips/` into the installed extension’s `character/assets/` directory. Development previews, SVGs, rig, test files and the starter renderer stay in the source tree. The app path matches systemd's `%h/.local/share/where-was-i-starter`. The extension and unit respect XDG data and configuration roots.

A fixed set of original SHA-256 digests identifies the pre-manifest release. Later releases store installation hashes in `installed.json` inside the private application directory. They describe package files only. The seven-file, 24-file, 37-file, 40-file, 45-file, 46-file, 48-file, 53-file, 55-file, 56-file and current 58-file manifests are accepted. New paths must be unoccupied on upgrade. The manifest cannot extend the removal list. These checks detect accidental changes and do not protect against malicious code already running as the user.

Updates replace individual files atomically and migrate the exact old login link only when it points to the owned unit. They preserve disabled installations, reload the manager and use `try-restart` to respect stopped services. Recovery of prior files and links on caught errors is best effort. Multi-file changes are not atomic across power loss. An enabled extension already loaded by GNOME keeps its old JavaScript until a new session. The [README](../README.md) includes diagnostics and recovery commands.

## Phase 4.1 · optional local history

`gnome/panel.js` uses the authenticated Companion2 History method alongside Dispatch. A Shell probe revalidates the existing focused window, metadata, permissions, generation and idle state every three seconds while saving is enabled. It sends references, state and monotonic freshness only. Live invalidation brackets changes. A gap or stale Shell stops continuity. A focused idle window can continue contributing visible seconds while the live focus clock stops.

`companion/history.py` joins each probe with the approved RAM row and saved privacy schema. Temporary approvals cannot widen disk access. A fresh capture token and opaque per-state identity are private to the service. FocusTracker and GLibHeartbeat checkpoint one interval every 30 seconds. A bounded writer queue orders edits, cleanup and SQLite commits off the GLib loop. Signal handlers ask the current Shell owner to verify the final tail within 350 ms and allow 3.8 seconds overall within the five-second service stop budget. Without confirmation, shutdown flushes queued work only.

Policy reconciliation runs before access, including after restart. A policy table stores hashed preference keys and access levels for downgrade detection. A pending erase scope survives in GSettings until a committed deletion. The Settings helper communicates over the existing private pipe. Epoch and request checks discard stale results. Dates use local calendar arithmetic. The recovery card reads separate last and marked rows. Historical rows never enter the live reducer. Historical AI uses an isolated Summaries instance, one explicit local Ollama ticket, topic aliases, no tools and validated links. The service rejects stale or expired confirmation.

## Phases 4.2–4.5 · evidence, proposals and intent

The Shell observer remains the only foreground authority. A temporary anonymous window approval uses a session UUID and the exact Mutter window. The service projects approved timeline intervals into version 1 evidence records with opaque IDs, scope, timing and source. A gap changes the segment even when the next title matches. Identity, title similarity and category are separate signals.

`companion/sources.py` owns optional Gio directory monitors and MPRIS subscriptions. It validates directory identity and filters direct regular files before copying a basename into RAM. Repeated saves update one record and observed renames preserve identity. Playback requires an approved bus name and matching explicit app permission. Async replies are tied to one unique bus owner. Only the playing title is extracted from the optional MPRIS metadata dictionary. Up to 30 auxiliary records share a volatile buffer. They never advance the foreground clock, run through model adapters or create history rows. No Git command is needed.

`companion/activities.py` handles a bounded local review on stable focus changes and optional 30-second checks. It considers at most 30 recent eligible focus intervals within 900 active seconds and exposes up to 12 folder events for manual selection. It normalizes Unicode and discards repeated token sets, short switches and app names. Two distinct foreground labels must share a term and together support at least 120 seconds in the current segment. Tied disjoint explanations stay quiet. A paused activity needs corroboration from at least two terms for a resume offer. Questions never switch, finish or assign an activity.

The panel checks availability, idle state, notification banners, busy and fullscreen state, and rechecks the conversation revision on delivery. The login greeting is separately scheduled after the initial owner reset and deduplicated by local date. The GTK dialog accepts text only on user action. Activity requests travel through the Shell-owned Companion2 History method even while paused. The service checks session, generation, edit revision and selected evidence again. The character uses its existing animation scheduler and native scrollable bubble.

Schema 3 adds goals and one membership per confirmed span to the existing SQLite worker. A link awaiting its first checkpoint is held in memory. Only a committed foreground span can satisfy that link. Foreign keys cascade deletions. Saved goals and next steps use separate timestamps, bounded by the lifetime of the parent goal. Goal names, manual corrections and activity membership require history plus note consent. The service limits the book to 32 activities, 512 archived links and one undo snapshot. Unconfirmed guesses, rejected pairs and prompt counters are session-only.

## Phase 5 · explicit activity questions

The GTK helper sends scope and question through the private panel pipe. The Shell owner uses the existing Companion2 History method with the hybrid operation. The service derives permission and model settings from its own state. Live labels use the v11 timeline, stable event references and activity memberships. Saved ranges go through a bounded query on the same SQLite writer. The history projection represents verified document and file chooser labels as selected labels. Background folder events and MPRIS state are excluded. Scope restriction precedes ranking. No vectors, queries or answers are persisted.

The GLib controller in `companion/hybrid.py` owns one immutable review at a time. It cancels stale jobs, checks the unique owner, timeline, profile and activity revisions and enforces both monotonic and evidence deadlines. It signals Shell to discard an invalid review. A private, single-use child in `companion/hybrid_worker.py` runs the supplied ranker, or reconstructs the authorized request for one confirmed send. The original provider adapters handle cost policy, catalogs, transport and keyring selection. The chat bytes must match the review before transmission. Worker output contains checked interpretations, references, status and optional timing information. The parent revalidates interpretations and computes times and local facts independently. The service never accepts cloud authorization, endpoint, model or evidence text as caller policy.

### Phase 5.1 · local answers and checked relationships

`companion/answers.py` routes questions before ranking. The service gives the existing SQLite writer a query with a snapshot of the relevant permissions, memberships and corrections. The writer streams the selected dates with the same retention boundary. A sweep over ordered start times counts the union of foreground spans minus unavailable intervals. The live buffer uses the existing foreground counters. Search retains at most 100 records after selection, with time samples and high-relevance candidates. Exact lookups bypass the ranking child.

`doodle_hybrid/topics.py` maintains a content view for phrase scoring. The original label supplies the visible evidence and exact request. The engine gives up to 12 distinct eligible labels to the verified local embedder when enabled. It merges term and semantic ranks, keeping individual visits for time questions. The parent constructs an ephemeral typed answer. The GJS bubble has separate answer, evidence, details and review views.

Only the explicitly reviewed question and up to four chronological labels with request aliases go into the model's user message. The worker and parent both validate the bounded relation, evidence, topic source and proposed next step. Neither a valid alias nor a model preference proves intent. Both require independent content support for a shared topic, respecting separation and activity boundaries.

### Phase 5.2–5.5 · version 14

Generation changes invalidate jobs and approvals. A separate ten-minute follow-up record uses event IDs, timestamps and scope information. Each use projects the records again against the current policy. A reset, anonymous gap, owner change, activity edit, deletion or revoked policy invalidates the subject. The first exact match can anchor chronology while a different pointer identifies the single visible record for Interpret. The full authorized reference set stays available for duration. Ambiguity prompts a clarification.

A transient NVIDIA catalogue receipt contains a random salt, a digest bound to the endpoint, model and current key, and a monotonic expiry. Only the child sees the raw key. The receipt is consumed before dispatch. A valid answer can return it with the original expiry. A failed dispatch discards it. A cache hit never releases a request. Every generation needs a fresh exact review, independent key lookup, budget check and deadline validation. Neither titles nor model answers are in the receipt. Local-only verification still runs for each Ollama batch.

### Phase 5 activity repair

The typed query in `answers.py` separates the original question from local routing, time filters, literal text, topic and referent. The writer independently selects up to 100 local and provider candidates. The single-use ranking worker computes at most one verified local batch over distinct permitted labels. It returns query and seed agreement scores by event reference and releases the vectors. Provider selection uses an independent keyword ranking without local group hints or scores. The service retains the original correction boundaries to validate each citation.

`companion/intelligence.py` resolves the local subject and attributes foreground seconds once after subtracting idle and unknown intervals. Named questions use the same membership for first seen and duration. The subject retains references and the measurement cutoff independently of the question card and review ticket. A revision-bound Why action changes only this in-memory membership and invalidates the pending review. The full-day sweep counts all permitted visits separately from bounded grouping and example selection. It assigns each second once, with the active interval ending latest taking priority.

### Phase 5.7 · version 15

The privacy policy below remains in force for all later query routes. The package keeps the existing D-Bus interfaces and SQLite schema 3. No extra daemon, model or background inference is required.

#### Effective collection policy

Apply the first applicable restriction, then intersect it with the current session, per-app settings, field grants and disk or provider permissions. GJS and Python exercise the same [fixture](../tests/privacy-cases.json).

| Surface | Maximum observation in ordinary sessions |
|---|---|
| Off, locked, sleeping, ignored, confirmed private, password or denied surface | End timing and cancel affected work. At most an anonymous gap. |
| Unverified identity, missing usable metadata, ambiguous or denied web launcher | Gap. An explicitly chosen unregistered window can carry a temporary opaque identity only. |
| Recognized browser with unknown privacy | At most stable app identity and placement. No title getter, selection request, tab reference, URL or browser media metadata. Ignore suppresses presence too. |
| Independently verified normal browser | No trusted signal is available in this integration. This route remains disabled. |
| Terminal or app-only permission | App identity and placement only. |
| Eligible native desktop app | Only the granted title or selected label after filtering. Label access is separate and explicit. |

Shell verifies the registered ID, static display name, executable, categories, launcher and web-handler hints before reading a title. Browser and sensitive signals only reduce access. A negative title pattern or a matching PID cannot establish normal browsing. The 450 ms settle timer, inventory, manual exact-title shortcut, refresh and legacy interface obey this ceiling. Browser title changes trigger samples only during explicit broader observation. A focused app can be recognized later when its desktop entry becomes available.

Python resolves the desktop file independently, checks the versioned envelope and rejects unexpected fields. A rejected sample closes the old timing interval. Session, owner, generation, window and event checks protect late AT-SPI messages. Media metadata requires its own eligible native player. Folder events have their own explicit directory grants and cannot establish which browser window caused a change. No browser add-on, page inspection, clipboard or notification reader is involved.

The archive narrows the event before queueing. A SQLite visibility predicate runs before search, pagination, marks, totals, linked places and hybrid selection. The service rechecks registration with a bounded per-read cache. It suppresses old detailed browser rows without rewriting the database. Ordinary seven-day expiry and explicit permission reductions still apply. Session, app and day erasure use the original confirmation and deletion flow. An application that intentionally disguises its identity as an eligible native program is outside this metadata-based trust boundary.

#### One question through the system

1. The Session page sends a question, date range, optional goal or two live event IDs via the existing private pipe. Shell checks the session and calls Companion2 History asynchronously. Both interfaces use one controller. Loaded build identifiers in Settings help detect a stale Shell or service after an update.
2. The service checks the owner and permission snapshot. The typed plan separates original wording, language hints, operation, quoted literal, subject, dates, day part and reference. Direct lookups bypass chat. A short follow-up rechecks the ten-minute RAM subject and its original cutoff. An event anchor is independent of the group and its current preview.
3. The writer streams permitted saved evidence in bounded pages. Local and provider shortlists are independent. Local retrieval can use up to 12 unique labels with the verified loopback model. The worker balances seeds, adjacent visits and time coverage, then reuses vectors for similarity to the subject and its seeds. One strong candidate cannot bring along a chain of weak neighbors. Goals, separation decisions and gaps constrain membership.
4. The service unions clipped foreground intervals, subtracts idle and unknown ranges and rounds the result once. Why lists membership and supports Include, Exclude and one-step Undo. Direct global time and daily accounting scan the full permitted scope. Representative labels and broad inferences have bounded coverage. Each day has one assignment per second and an unassigned remainder. Day comparisons show the two selected endpoints separately.
5. A hosted candidate needs an individual field grant and the relevant question or summary consent. The review contains at most four eligible labels, the original question and the exact destination and body. GTK and the bubble share a single expiring service ticket. Focus, expansion and navigation never authorize sending. Exclusion replaces the ticket. Explicit confirmation consumes it, rechecks access and sends only approved bytes. Provider claims are checked against reviewed aliases. The local total survives narrower citations and cancellation. Already sent requests cannot be recalled.
6. Lock, suspend, revocation, erasure, owner loss and substantive focus changes cancel affected pending work. Editing or dismissing a review preserves permitted subject references. Clear conversation drops them. Details separates configured and actual retrieval, embedding coverage, fallback, reasoning origin and timing.

### Phase 5.8 · English retrieval, version 16

The panel marks new Ask and Summary requests with `englishVersion: 1`. Earlier callers retain the prior planner. This route keeps the question for review and builds a separate matching phrase, exclusions, literal, date window and reference. It bypasses legacy language rewrites. Chronology and arithmetic stay local. Resolved follow-ups reuse reauthorized visits, cutoff and one undo record. Data comes from either the live timeline or one saved scope. This avoids counting a checkpoint and its live copy twice.

The GLib controller snapshots `hybrid-backend` with the permission and conversation revisions. The legacy sentinel reads the old boolean without writing preferences. Chat choice and consent stay separate. The existing disposable ranking process receives two independently filtered candidate sets. Only permitted local title text reaches an embedding model. Provider ordering uses its own lexical pass. Explanations require a separate review, per-field grants and a single-use ticket. Confirmation still rechecks profile and eligibility. Validation timing is separate from provider catalogue and generation time.

`doodle_hybrid/discovery.py` runs on the bounded local pool. TF-IDF remains the default sparse ranker. The evaluator compares in-memory FTS5 and BM25 on identical permitted labels. Named search uses one-based reciprocal rank fusion. Missing vectors add no vote. Ranking orders candidates. Confirmed links and direct matches anchor a separate membership decision. Inference needs independent core support and a margin over competing titles. Uncertain candidates remain outside the interval union. A bounded set of nearby permitted observations can be included manually. The marginal increase is recomputed from the union after blocked intervals. Only four examples appear on the answer card.

Broad questions omit the query embedding. Bounded average linkage requires cross-group support and rejects incompatible goals, segments and corrections. Distinct content supplies pair evidence. The daily sweep still accounts for all permitted time. The worker clusters only sampled representatives and shows possible connections separately. It never extrapolates a sampled group to unscored titles. Typical limits are 100 rows after streaming, 12 MiniLM titles or 16 BGE titles per batch. Large BGE discovery uses two time windows and a stratified comparison batch from that pool. Coverage counts are distinct, including overlap between batches.

`companion/bge_worker.py` is both a standard-library client and the isolated optional entry point. Only the service environment chooses the absolute [Section 12 model directory](bge-setup.md). The fixed venv interpreter runs with isolated mode, bytecode disabled, a minimal environment and private pipes. The child checks revision, pinned weight digest, recorded tokenizer digest, graph, CPU provider and normalized 384-dimensional vectors. The tokenizer limit is 128 tokens. A compact ordered score triangle stays inside the ranking process. No vectors or transcript are written to disk. A Linux parent-death signal, eight-second per-call deadline and existing ranking cancellation limit process lifetime. No cross-query vector cache is enabled. The private venv and native libraries must be trusted. Offline mode and Python audit hooks are not an operating-system sandbox.



### Observation and retrieval stabilization in 5.8.2

The Shell listener starts only after the service acknowledges a new session. Settings receives a revision while the extension is paused and ready. A start request requires the same revision, a visible Observation page, an unlocked active Shell, no pending reset and an explicit mode. The panel reloads saved permissions before starting. Scope changes and resets invalidate old requests. A running session can reattach a lost focus listener. Unknown boundaries discard the unconfirmed tail. Pausing, locking, suspending and service replacement require a fresh start.

A stable sample, D-Bus dispatch, service acceptance, interval start and SQLite commit are separate counters. The writer reports inserts after commit. A later checkpoint extends the same interval. Title access for a temporary session alone does not authorize persistent storage. Settings displays counters and elapsed ages without adding labels to diagnostics.

Local matching removes file chrome from a working copy. Search and document observations can support each other even when their normalized phrase matches. Filename extensions alone do not supply independent evidence. BGE compares candidates to fixed groups using existing pair scores. Close alternatives limit expansion, and weak query evidence alone cannot remove a detour from an interruption answer. The optional calibration file is bound to the model and grouping algorithm. The evaluator compares default and candidate thresholds in fresh conversations. No model, database migration or background AI task is required.

### Local document search in 5.8.3

For editor titles that include a parenthesized folder, Shell and Python mask the folder as a unit before masking individual tokens. This covers paths with spaces. The original privacy checks run first. The service never reconstructs a path.

After checking the current app and title permissions, `companion.hybrid.permitted` can recover a filename from an approved text editor, development or office window. The title must contain a recognized document name, a single `[link]` marker and the matching application suffix. The filename must pass the text safety checks. Selected tabs, unsupported extensions and ambiguous titles with masked text stay excluded. The same rule applies to live and saved observations. The matching copy leaves the source record unchanged.

Keyword search and the selected local embedding backend can use the filename. The evidence has no cloud permission. The service also excludes that observation from the separate chat projection before ranking for NVIDIA, OpenRouter or Ollama. This restriction applies even with explicit app grants and hosted sharing enabled. A user's own question is still visible in the review, so avoid typing sensitive information. No history migration is required.

## 3. The event contract

### Phase 3 · Companion2

The same owner, path and service expose `local.wherewasi.Companion2.Dispatch(s) → (s)`. The request is one JSON object in a GVariant string, limited to 32 KiB including framing. Shell bounds reply text to 262,144 code units. Version 1 remains available to older installed extensions. The new panel probes with a version 2 reset. An older service receives only a best-effort legacy reset and the panel asks for an update. This prevents collecting through an interface without per-app consent.

| Operation | Inputs and consequence |
|---|---|
| `off` | Only version 2 and the operation. Cancel work and clear both engines. |
| `start` | Session mode, desktop-ID overrides, optional `all_apps` flag and exact `matches`. Purge, then mint a random session ID. The service trusts only the current Shell owner to set this policy. |
| `invalidate` | Advance focus generation, stop elapsed time, discard pending selection and cancel model work. Preserve the last known place. |
| `focus`, `gap` | After invalidation, accept one settled sample or an empty anonymous gap. No payload field can raise a grant. |
| `enrich` | Acknowledge a pending result for the same event after rechecking focus. Labels originate in the worker, never in the acknowledgement. |
| `mark`, `notes`, `unmark` | Snapshot the displayed event ID, edit two short local strings, or remove the anchor and attachments. |
| `recall`, `correct` | Read the local snapshot or change a retained event's relationship to the current marker. |
| `preview`, `confirm`, `rules` | Prepare a specific request, consume its single-use ticket or cancel. Local recall stays available. |

After start each operation except reset and a new start requires the issued session, consecutive sequence starting at 1 and current generation. An invalid sequence is rejected. The client clears locally, resynchronizes with an empty reset and requires another explicit start. Requests go directly to the unique owner. Replies from superseded requests cannot repaint. Both engines observe the existing Shell-owner check. Version 1 observation is blocked while version 2 is active.

### Observation scope and startup

The one-click all-apps session sets a temporary flag in the Shell permission object. It uses the existing Companion2 all-apps request for live observation. Saved scope and disk policy remain independent. A reset drops the flag. During all-apps observation, GNOME WindowTracker changes allow a focused window to be sampled again if its verified identity arrives late. While the connected Observation page is visible, Shell coalesces these events over 250 ms and sends a deduplicated, title-free list of up to 128 apps. GTK retains unchanged rows. Pause disconnects the tracker and cancels pending refreshes.

The privacy schema defaults to Approved only and paused startup. Shell reads the startup choice once after the initial confirmed empty reset. The module guards against repeat starts on re-enable. Lock and sleep cancel pending startup. Access changes pause and discard the current session. A Settings request for open apps uses the private pipe and deduplicates verified desktop IDs from window actors without reading titles.

In All apps, a registered ID without an override inherits the scope, capped by surface eligibility and session mode. Explicit overrides take precedence. Only explicit label access permits a PID. The service validates the same rules independently. In Approved only, up to 16 user-selected title matches bind an exact filtered title to a desktop ID and fresh window reference. The extension checks the raw title locally before sending a match. The service rejects matches that conflict with app rules. This is a title filter, not a stable tab identity. No title match is saved to disk.

The timeline computes local suggestions against the marker or latest observation. Local Ollama previews may use a temporary reference when related events exist. Only validated overlaps become recommendations. Neither startup nor focus changes initiate inference.

### From a window to a selected item

1. Shell's WindowTracker must agree with the ID on its Gio desktop entry. The observer reads localized metadata without launching or enumerating applications. The permission map has up to 128 exact IDs. Snap and Flatpak aliases can share parsing rules, never permissions. A stable Mutter sequence or object key maps to a random reference until destruction or reset.
2. Focus and metadata signals immediately invalidate the previous lookup. The 450 ms timer checks the still-focused window. Only title-enabled apps can reach the getter. Shell removes control characters, masks link and path tokens and blocks familiar private patterns. The service repeats policy and payload checks. App-only samples have an empty title. A blocked window sends no identifying fields. Overview or missing focus suspends timing without replacing the last valid sample.
3. The Python adapter keeps app, title, selected label and optional editor hints separate. An individually authorized, eligible non-browser app in title mode can start one accessibility child regardless of adapter. The PID is transient. Its first scan finds a single matching application, one active top-level with a matching title and at most one native tab strip. Without a strip, a single showing document or selected file chooser item can supply a label. The worker can query the document page number. It skips document bodies and entry subtrees. The child binds selection events to this app. New scans are event-driven, limited to 80 nodes, eight container levels and 250 ms with a separate 750 ms startup guard.
4. A private `Ready` signal carries session, generation, window and event references to the Shell owner. Shell rechecks the app, PID, window, permission and title. Python rechecks the pending key before updating the span. A unique nonnumeric accessible ID plus object and strip paths gives a session-scoped digest. Missing identity leaves the tab unknown. A confirmed new tab can split an identical title, while a changed counter on the same confirmed tab can merge back into its span. A title difference alone proves no tab switch.
5. Service wall times include UTC offsets. A monotonic clock counts observed focus between accepted samples and invalidations. The optional Mutter idle watch stops timing after 60 seconds of inactivity. The idle threshold, unavailable monitors and delivery delays make this an estimate. Lock and suspend purge the session.

### Evidence and providers

The service keeps a deque of 100 distinct spans and a separate marker with observation and mark times. Corrections expire with their target or marker. Local matching normalizes Unicode, case and CamelCase, checks project conflicts and requires two terms or the same project plus another term. Explicit corrections win. The Session page shows at most three links with event references. Only an explicit request can speak a label. No inference controls animation or operates an application.

### Phase 3.5 · Model settings and the inference gateway

The Shell panel launches a fixed `/usr/bin/python3 -Bs -m companion.settings` command from the installed application directory. This user-invoked GTK4 and Libadwaita window is a separate process. When launched with `--panel`, it receives the current session snapshot over inherited private pipes and returns limited session actions to Shell. Only the Shell owner calls the observation service. The panel recognizes the helper PID to suspend timing while preserving the last place. Reset clears the session page and disable terminates the helper. A standalone settings launch has no session connection. Its Desktop page binds the appearance schema. Its Observation page manages scope, startup and saved app rules. Its AI Models page handles profiles, discovery, key entry and defaults. GTK is optional for the observer and the Python service.

| Boundary | Decision |
|---|---|
| `configuration.py` | Validate a closed set of fields. Store one profile per provider and one default, or use offline rules. Atomically replace a private JSON file. No key, catalogue, prompt, response or session data is serialized. |
| `credentials.py` | The original libsecret identifier still resolves OpenRouter. A hash of each exact custom HTTPS base scopes that endpoint's key. No secret goes through Shell or Doodle's observation bus. |
| `catalog.py` | Normalize identifiers, context, price and reported capabilities. Exclude router aliases and Ollama remote entries. Search and filters run in memory. |
| `inference.py` | Provider adapters share listing, connection test, capability lookup and generation. The gateway selects one profile for context analysis. Settings performs blocking checks off the GTK thread. The service runs inference in a cancellable child. |
| `summaries.py` and `service.py` | Shell sends a demo flag. Python resolves saved preferences, builds the preview and issues a single-use ticket. A directory monitor invalidates it on a profile change. Confirmation, recall and completion recheck the saved settings. Only one attempt is reserved before launching the worker. |
| `providers.py` | The existing validator checks references and shared topics. Local templates render the result. Provider-reported token totals are transient. |

Ollama receives either fictional events or a user-previewed subset of local topics. For the legacy summary flow, hosted adapters reconstruct the fictional fixture before every request. The OpenRouter trial retains NVIDIA-only routing and a zero price ceiling. Other OpenRouter models default to a zero ceiling and require a separate paid switch for paid routing. The compatible adapter accepts HTTPS API prefixes without query strings, fragments or embedded authority credentials. Neither redirects nor proxies are followed. No layer retries with another provider.

The old Phase 3 preview format remains available for a loaded older panel when no saved AI configuration exists. Its original restrictions apply. A saved default, including Local rules, takes precedence. See [setup and controls](../README.md#optional-summaries).

### Legacy Companion1 contract

The following contract and single-request behavior describe the retained v1 path. The v2 operations above supersede the fixed app list, three-slot limit and title-only identity in the current panel.


Bus name `local.wherewasi.Companion` · object `/local/wherewasi/Companion` · interface `local.wherewasi.Companion1`

The version 1 method is `Step(action, app, title, monitor, workspace) → JSON string`. Its D-Bus input signature is `(sssii)`. The label and title are strings. Display and workspace are one-based integers, with zero for unknown. An observation looks like this after decoding.

```json
{
  "action": "focus",
  "app": "Files",
  "title": "OAuth documentation",
  "monitor": 2,
  "workspace": 1
}
```

The service stamps changes with local ISO timestamps including the UTC offset. Every response contains `mode`, `current`, `previous` and `mark`. Each place is either null or an object with `app`, `title`, `monitor`, `workspace` and `at`. Only the latest outstanding request may repaint the panel.

| Command | Meaning |
|---|---|
| `apps` | Start a fresh session with app labels and location. Titles stay empty. |
| `titles` | Start a fresh session with window titles enabled. |
| `focus` | Update the current place. A changed title within the same focused window can produce a new place. |
| `mark` / `unmark` | Copy the current place into the bookmark or clear just that bookmark. |
| `recall` | Ask for a snapshot. Reading does not advance history. |
| `off` | Stop observation and clear all three places. |

**Rules that prevent misleading recall**

- Only listen to the focused window. An open browser on display two does not prove the user stopped coding on display one.
- Coalesce changes for 450 ms. Identical app and title pairs do not advance history. A monitor or workspace move only updates location.
- A known app with a new title may be a tab switch or a changing page. Call it a title change. Two tabs with identical titles remain indistinguishable.
- An unsupported app ends the current place without sending its name. A momentary lack of focus when a panel opens leaves the last observation intact.
- A work marker is an explicit snapshot. It remains unchanged until replaced, cleared or reset. In app-only mode it cannot distinguish two files in one app.

### One title change, end to end

1. After opt-in, `_track()` samples the focused window and follows `notify::focus-window` on the display. It disconnects the old window before attaching position, monitor, workspace, fullscreen, minimize, window-class and destruction handlers. The overview pauses sampling and resamples on exit. Only title mode attaches `notify::title`.
2. An eligible file manager changes its window title. `_schedule()` immediately blocks Mark, restarts a 450 ms timer and checks focus again when the timer fires. Mark stays blocked until the service replies or the stable observation matches the acknowledged place. A null focus preserves the snapshot and removes any claim about current focus. The current panel and bubble require a stable focused observation for marking.
3. `_observe()` resolves an approved app through agreement between Shell and a registered desktop entry. Window class alone cannot authorize capture. A known unsupported ID cannot be overridden by an allowlisted class. It never calls the title getter for unknown apps or in app-only mode. In title mode it normalizes whitespace, checks private patterns before truncation, replaces explicit HTTP(S) and file links and sends at most 120 Unicode code points. Raw titles over 4096 UTF-16 units are treated as gaps to bound filtering work. A filtered title or unsupported app transitioning from a known place sends only an anonymous `focus` with empty strings and zero coordinates.
4. `_call()` sends an asynchronous `Step` with a two-second timeout. `Service.request()` checks the current Shell owner, method and request size. `Recall.step()` and `observe()` apply the Python rules, including a second title filter. Returning to the same app and title across a gap clears the duplicate Before slot. The three slots cannot reconstruct an older, displaced observation.
5. `_accept()` checks the reply shape and mode. `_render()` formats the snapshot as plain text. The panel chooses the marker first, then Before, then a hint. Only the panel can check live focus, so this wording stays with the renderer. Matching titles establish only matching labels. Times refer to changes in the recorded place, including location. The marker keeps its original time. Unknown locations are omitted. The compact rows expand with standard GNOME keyboard actions to display the retained label, local date and known location. Shell handles submenu scrolling and theme colors.
6. Opening the menu immediately shows the cached answer. If active and idle, it also requests a read-only `recall`. It avoids superseding a pending observation or marker request. Standard Shell menu actions provide keyboard navigation. Their sensitivity and the Mark handler both guard against stale choices.

### Session and failure handling

| Event | Local behavior | Service behavior |
|---|---|---|
| Enable or service appears | Show a paused face and disable starts during reset | Send `off` to the unique owner. Require an empty paused reply before allowing opt-in. |
| Start fresh or change mode | Drop old labels, timers and listeners. Show Starting. | `apps` or `titles` resets all three places. Attach listeners only after a matching empty reply. |
| Pause, lock or prepare for sleep | Stop immediately and show deletion as pending | Request `off`. Only an empty paused response confirms deletion. Unlock and resume leave collection off. |
| Timeout, invalid reply or service loss | Clear the panel, stop observing and report unconfirmed deletion | With an owner, retry only off after 250 ms, 1 s and 4 s. Then offer manual Pause retry. Without an owner wait for a name change. |
| Disable | Disconnect session and service watches and destroy the panel | Best-effort `off` if reachable. A disabled panel cannot confirm success. |
| Shell owner changes or Python restarts | A subsequent paused reply ends any active session | The service resets on both loss and acquisition of the Shell name. A new process starts empty. |

The extension uses the bus connection supplied by its name watch and addresses the unique owner so a replacement cannot inherit an old start request. Duplicate owner callbacks and unchanged focus payloads are skipped. The Python service checks the input signature and size. The extension rejects oversized, malformed or out-of-mode snapshots before rendering them. If a previous request is still outstanding when the timer fires, the panel rechecks the window after another 450 ms. This keeps repeated changes from hiding a timeout and avoids queuing private text. Pause and mode changes can interrupt these waits. A request counter survives disable and re-enable. Local clears also advance it, so delayed replies cannot repaint the menu or attach listeners. Ignoring a reply does not cancel an already sent message, which is why a fresh reset is required.

The [offline checks and live checklist](../README.md) cover different boundaries. Node runs the extension logic with mocked Shell objects, controlled timers and queued replies. The isolated bus runs the actual Python service and, when GJS is available, exercises the extension’s transport with the UI stubbed out. Neither validates Mutter signals, panel layout, keyboard focus, lock timing or monitor hotplug on GNOME 46.

## 4. Animated desktop companion

### Rendering boundary

`extension.js` owns the single existing D-Bus client. It maps a matching, validated service reply to `setMood`, `play` or the end of a pending recall. The renderer has no window tracker, app classifier or activity cache. It reads only the presentation state needed for layout, visibility and interaction. A user click requests the panel answer, sharing an outstanding snapshot when possible. An explicit request flag is cleared before any permission reset. Panel refreshes alone never emit speech.

`character.js` creates two non-focusable pieces of Shell chrome for the sprite and bubble. They reserve no desktop space. The only mouse targets are the central part of the character and the bubble controls and scrollable content. The right-click handler opens the actual panel menu. The original controls own all permission changes. The visual layer is optional. Initialization failures leave a diagnostic in the panel when the imported modules themselves load successfully.

### Playback and transitions

`sprites.js` lazily loads the eight fixed atlas names. GNOME's [native texture slicer](https://raw.githubusercontent.com/GNOME/gnome-shell/46.0/src/st/st-texture-cache.c) separates 128 × 192 cells in row order. Ubuntu's installed typelib exposes additional output-size arguments, so the adapter checks the method arity. The loader uses source resolution and Clutter scales the selected frame. No CSS animation support, adjacent-cell clipping or per-frame file reads are needed. An obsolete asynchronous load cannot select a different pose. Destroying the character destroys its atlas actors.

`player.js` derives frame indices from elapsed monotonic time. The resting mood remains independent of a one-shot preview. Manual previews outrank automatic celebrations, greetings and walks. An accepted reaction can interrupt a walk. Repeated equal events preserve the current phase. The controller uses one GLib playback source at a time, approximately 16 frames/s or 8 during sleep. A still one-shot needs only a completion timeout. Hidden, locked, suspended and overview states stop the clock. Animation disablement and system reduced motion prevent movement and looping playback. The bubble stays open for reading. Word reveals and waiting dots share one temporary timer. Reset and teardown remove animation sources and actors.

### Input, placement and preferences

`interaction.js` uses Clutter’s normal pointer sequence on the character hit area. It never grabs the stage or requests keyboard focus. A pointer threshold separates a click from a drag. Release, cancellation, hide, lock, monitor changes and teardown clear the gesture. A single monotonic timer cancels an abandoned press after five seconds without motion. Motion with the primary button up cancels it immediately. Neither path opens a bubble or saves a position. `movement.js` uses each monitor's work area, including negative origins, and clamps the entire scaled body. Mouse release stores the monitor index and two normalized fractions of the available range. A missing monitor falls back to the primary work area. Indices can be reassigned when displays are rearranged.

Walks use a cosine curve with zero speed at the turn and at rest. Mirroring changes only the image. A 120-second base interval with ±25% variation and a disabled-by-default switch control occasional walks. The playback clock checks the next deadline without a separate polling source. `bubble.js` places a measured native St surface above, below or beside the sprite in the monitor work area. A bounded scroll view keeps navigation and consent controls visible. The fixed charcoal palette lives in `stylesheet.css`. Only the eight visual settings in the extension-local schema persist. No activity is serialized by this layer.

### Conversation and consent

`conversation.js` formats approved structured fields into plain text and keeps the current page, navigation target and in-flight identities. The extension owns the authoritative snapshot. Panel and bubble actions share the focus guards, event IDs, service owner and sequence checks. The Python timeline verifies marker identity before removal and supports older empty removal messages. Only an acknowledged new marker triggers celebration.

Recall prioritizes a live marker and then the previous observation. On explicit recall with neither present, an enabled history store can supply a projected, expiring resume response. This passive read leaves any Settings history preview intact. The response is scoped to the requesting conversation and discarded on navigation, invalidation or reset.

The bubble asks Companion2 to preview with `demo: "auto"`. Only local Ollama can use live topic evidence. Hosted requests use fictional events. Preview never invokes inference. Confirmation consumes the displayed ticket once. Closing or cancelling a review sends the existing rules operation. Focus changes, profile changes and privacy boundaries invalidate outstanding work. A profile file monitor normally detects changes. If unavailable, a one-second check runs only while a ticket exists. Confirmation and completion independently recheck the profile.

The worker validates the entire response. The service checks the returned topic pairs against the exact evidence again and renders a deterministic description with provider, model, fictional status and observation count. Raw provider prose and suggestions are discarded. The UI understands an optional approved summary presentation for compatibility. No current provider can bypass validation by returning such a field.

See the [desktop checklist](manual-tests.md) for the test boundary.

## 5. Future roadmap

Add one capability at a time. Keep the manual recall path working if every optional input is disabled.

```mermaid
flowchart TD
    A["Desktop adapter"] --> D["Allowed observations"]
    B["Optional AT-SPI metadata"] --> D
    C["User-selected screen or window"] --> D
    D --> E["Session builder"]
    E --> F["Optional SQLite history"]
    E --> G["Focus rules"]
    F --> H["Recall and local summarization"]
    G --> I["Companion state"]
    H --> I
    I --> J["Desktop renderer"]
```

| Order | Build | Acceptance test |
|---|---|---|
| 1 · Live checks pending | GNOME focus, title change, face, manual marker and recall | Switch editor → docs → video. The marker stays on the editor and the previous label shows the docs. |
| 2 · Live checks pending | Original floating character using St, Clutter and local sprite frames | The face can move between displays, stops animating when hidden and never steals keyboard focus. |
| 3 · Live checks pending | Approved apps, session recall, optional AT-SPI and optional summaries | Check whether the selected tab label is exposed. If unavailable, return unknown and keep the original title. |
| 4 | Optional persistent history and text search | A user can find yesterday's title, delete a session and verify expired entries stop appearing. |
| 5 | Focus sessions, breaks and gentle reminders | A pinned task survives a detour. Reading related docs or taking a break does not cause a warning. |
| 6 | Local model for questions and suggestions | Every factual claim points to an observation or user note. Uncertain replies say what is missing. The app still works offline with the model stopped. |
| 7 | Optional visual context using the XDG ScreenCast portal and PipeWire | Denying access, revoking a selection or disconnecting a monitor stops visual processing. The metadata path still works. |

### A. Add observations without coupling the core to GNOME

Phase 3 introduces a version 2 observation with a random session ID, event ID, source, observed time, display label, workspace, optional title and an optional session-local window reference. Normalize these at the boundary. Avoid permanent window identifiers. Treat saved monitor and workspace numbers as historical hints, since they can change.

Only request AT-SPI labels for the foreground app that the user approved. Drop delayed responses when the active window changes. Application accessibility support varies. Do not traverse entire documents, collect keystrokes, read password fields or execute accessibility actions. A missing value is a valid result.

Screen observation is separately opt-in. Low confidence must never enable capture automatically. If the user requests visual help, use the system picker and process only approved sources. Start with a single frame, show what will be remembered, and discard raw images. Any OCR or page text is untrusted evidence. It cannot instruct the companion to do anything.

### B. Build memory around evidence

Phase 3 retains a bounded, volatile session. Phase 4.1 implements optional SQLite behind the history bridge. Keep the database under the user's private application data directory and make persistent title storage optional.

| Future table | Minimum fields | Purpose |
|---|---|---|
| sessions | id, started_at, ended_at, user_goal | Group approved activity around an explicit goal. |
| observations | id, session_id, time, app, title, source, display, workspace | Store filtered facts, with an index on session and time. |
| markers | id, session_id, observation_id, user_note | Link user-selected work to its evidence. |
| reminders | id, session_id, shown_at, response, snooze_until | Avoid repetitive nudges. |

Delete related observations, search indexes and derived summaries together. Start with timestamp queries and SQLite FTS5. Add embeddings only if measured search failures justify them. Never retain raw screenshots as a side effect of search.

### C. Decide when to speak

Suggested values for a first experiment are five minutes away from a marked task and a twenty-minute reminder cooldown. These are settings to tune. Time away alone is insufficient evidence of distraction.

1. Ask for a goal or a work marker. Without one, offer recall when asked and keep quiet.
2. Pause reminders while the user is idle, locked, taking a break or presenting. Require reliable state signals before enabling proactive reminders.
3. Group short app switches into the same work session. Keep unknown activity neutral.
4. If a sustained detour looks unrelated, ask once. Offer **Still working**, **Take a break** and **Where was I?**. Use the response to improve the current session.
5. Return one face state and a short message to the renderer. For example, use sleepy when paused, curious when uncertain and cheerful on a confirmed return. Animations stay local and deterministic.

For AI answers, retrieve the marker, relevant recent observations and user notes first. A local model may propose a summary and a clearly labeled next step. Validate its evidence IDs. Use a deterministic answer if the model is unavailable or cites an unknown event. Never infer an exact URL, code change, cursor line or error solely from a title.

## 6. Privacy and portability boundaries

Phase 3 starts paused with default-deny app grants, offline rules and a sender check on the session bus. Only user-invoked listings, connection checks and explicitly confirmed summaries can make HTTP requests. Other GNOME extensions share the Shell process. The sender check cannot isolate this extension from other code inside Shell. Private browsing is not reliably identifiable from window titles. Use app-only mode or pause before sensitive work. Before wider distribution, test lock, unlock, disable, service restart, permission changes, error handling and a second monitor on a real machine.

For Fedora or Debian running GNOME, test the Shell version and packaging first. For KDE, implement the window observer with KWin and a separate renderer. Reuse the Python core and the contract. The existing service trusts the GNOME Shell owner specifically, so give each future adapter its own verified caller policy. Recheck AT-SPI and portal availability on each target.

## 7. Engineering references

- [GNOME Shell 46 porting guide](https://gjs.guide/extensions/upgrading/gnome-shell-46.html) and [extension development](https://gjs.guide/extensions/development/creating.html)
- [Mutter window signals](https://mutter.gnome.org/meta/class.Window.html) and [focused window](https://mutter.gnome.org/meta/method.Display.get_focus_window.html)
- [GNOME popup menus](https://gjs.guide/extensions/topics/popup-menu.html) and [debugging](https://gjs.guide/extensions/development/debugging.html)
- [AT-SPI accessible objects](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/class.Accessible.html)
- [XDG ScreenCast portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html)
- [ActivityWatch's Linux desktop compatibility notes](https://docs.activitywatch.net/en/latest/faq.html) and [KWin scripting](https://develop.kde.org/docs/plasma/kwin/)

### Phase 5.8.4 maintenance

Shell still waits 450 ms for stable focus. Identity, capability and user permission checks precede title access. In ordinary sessions recognized browser windows have an app-only ceiling and positive private signals cause a gap. Window privacy notifications trigger resampling. Invalidation suspends media reads, advances their serial and clears pending labels. A service-side settings signal retires the active timeline immediately, so a queued accessibility callback cannot attach to the next permission revision. The Shell pause remains in place.

A service-acknowledged visit has a monotonic origin and wall anchor. Boundary messages share GLib monotonic microseconds. The tracker subtracts measured delivery delay at millisecond resolution, rounds inward and writes only confirmed time. A checkpoint replaces the end of its own span after identity checks. The schema-3 spans table retains the legacy projection. An optional child row in span_clock holds exact integer bounds and the gap segment, with cascading deletion in the same database. The temporary timed view reads both generations. Old rows retain original precision. Daily and app totals sweep eligible intervals in start order, prioritizing unknown time, then idle time, then earliest foreground. Ask Doodle unions the selected foreground intervals and subtracts blocked time before rounding. Live timing remains volatile.

Broad English questions use the existing batch of permitted distinct labels. The second pass compares singletons to frozen cores. Reciprocal support can resolve an asymmetric triangle when both edges beat outside competition. Conflicting additions cannot recruit one another. Repeated labels restore only compatible visits. Single-word lists without corroboration request clarification. Corrections use revision-checked visit references in the current subject, with one-step Undo. Policy files require grouping revision 3. No calibration is saved by an evaluation run without explicit opt-in.

[Desktop verification](verification.md#installed-desktop-checks)

### Phase 5.8.5 short-title grouping

BGE still supplies one bounded similarity matrix per short search. The service never sends activity to a new provider. For a close call between a candidate and a core pair, the ranker checks whether the candidate prefers an anchor and whether that anchor prefers the candidate over outsiders. The full centroid threshold and a second witness are required. A larger core requires support across every member.

In an English broad search with at most 16 distinct, fully scored visits, the ranker may reconsider one rival per group. It checks for a unique compact run with retained endpoints, independent semantic support, compatible membership and a close group score. It leaves the displaced observation under Possible. It skips repeated labels, tied timestamps and already marked or goal-linked groups. Time alone cannot establish membership. Named and literal searches keep their own paths. Calibration profiles now require grouping revision 4. Previous profiles stay on disk.

When a small, compatible set of permitted observations has no clear winner, the service can populate the existing Why? controls with unconfirmed visits. This state offers no hosted review. Unselected rows contribute zero seconds. Every edit validates the answer revision. Follow-ups recheck scope, identity and permissions before using the selected references. No new database fields, services or dependencies are needed.

## Phase 6.1–6.3 · Local return assistance

The privacy schema stores only the mode. The mode change handler is independent of history grants and clears temporary decisions. The existing registration filter, timeline and AT-SPI worker determine what evidence exists. The current window and verified selected tab must agree with the mark or the single explicitly assigned live goal item. The event ID of a new visit can differ. An unchanged accessible ID with changed content is uncertain. Identifiers are session evidence and cannot establish file identity across restarts.

Service dispatch projects each accepted change into Archive. The pure Returns object in companion/proactive.py holds identifiers, counters and monotonic millisecond boundaries. Invalidation closes an interval once. A sensitive gap clears the run. Pending selection earns no time. Confirmed related activity clears the departure. Repeated equivalent enrichment keeps the deadline. Backing evidence is limited to the live timeline of at most 100 spans. A dropped anchor requires fresh confirmation.

A hint in the accepted reply arms a single Shell timeout. The existing owner-only Companion2 History method carries scoped reminder actions and a separate automatic presentation acknowledgement. The service checks session, generation, surviving event, token, access, goal revision and expiry. Shell verifies actual focus, UI readiness, DND, idle status and sharing indicators. Cancellations remove transient handlers and timers. The same source slot handles the displayed cue lifetime. The character's normal hit actor routes a click within the dot. Review uses an independent conversation page with plain text and no AI ticket.

Automatic login, grouping and resume share one reservation when assistance is active. Successful display commits the real budget of one per 30 minutes and three per observation session. The separate evaluation budget also respects actual displays. Manual actions remain independent. A real prompt can preempt a pending evaluation. The date of an automatic check-in advances only after display. No return decision reads seven-day history, embeds text, calls a provider or writes personal analytics. No database migration is required.

### Return diagnostics and quick timing

Settings uses the existing private panel pipe. The Shell sends quick-start or quick-stop through the owner-only reminder method with session and generation. The service requires title mode, active assistance and no pending erase. It accepts no caller-provided duration. Changing mode, muting, pausing or replacing the session clears quick timing. Settings keeps the chosen assistance mode in GSettings. Quick timing lives only in the running service.

| Timing | Ordinary | Quick test |
| --- | --- | --- |
| Active departure | 10–60 min, default 10 | 15 s |
| Stable return | 5 s | 3 s |
| Cue lifetime | 60 s | 15 s |
| Later | 30 min | 30 s |

Only consecutive quick presentations have a 30-second cooldown. Ordinary prompts retain the shared 30-minute limit. Quick resets cannot replenish the real budget. The Shell receives coded capability, reason, elapsed time and counters with accepted events. A bounded one-second local timer updates only the test panel while counting. It never requests observations or authorizes a cue. Settings takes focus, so diagnostics distinguish the last accepted capability from an active item. Counters and diagnostics contain no app names, labels, IDs or text from work.

The AT-SPI worker recognizes tab headers inside up to three presentation wrappers under a single tab list within the original time and node budget. It skips tab contents. A unique accessible ID and live paths are still required. For a verified tab switch without a window-title change, the reducer closes the departure on the selection event if an ordinary focus invalidation did not already close it. Content changes on the same reference still veto a match.

### Temporary broader observation

The Observation switch sends a panel command with the displayed session and access revision. Shell starts a fresh all-apps title session with an explicit broad flag. The service rejects the flag on narrower starts. The flag lives on Timeline and resets on pause or session replacement. Explicit Ignore and App only limits, storage rules and AI consent still apply. A normal All apps session does not enable window reminders.

When explicitly marking an eligible window without a verified tab, the decision engine can bind its live window reference, application and unmasked title. It checks any available selection label and kind on return. It never converts a verified tab marker to a window marker. Goal-only matches still require a verified tab. A different permitted foreground window can establish departure even at app-only access. No title is read from an explicitly app-only app. The Shell accepts a missing PID only for title-only window reminders with the original focused window, matching app, window reference and title. Review explains the weaker evidence.

Broader observation is the only exception to the ordinary browser and terminal app-name ceiling. Shell and service permit filtered foreground titles for these verified categories without a PID or accessibility lookup. Known private surfaces and blocked title patterns still cause gaps. A private window without a detectable signal can expose its title. The restricted timeline projection removes these titles from recent rows and the marker before computing relationships for model requests and activity groups. The independent history ceiling still limits these apps to app identity and placement.

## Phase 6.4 · Check in while away

The existing foreground pipeline supplies permission-filtered timeline events. The activity book supplies explicit links and a revision. The `Away` reducer in `companion/proactive.py` binds a permitted mark or unambiguous linked goal to a session. A visit choice uses the current event and generation. A pair choice uses two explicit activity IDs. A changed anchor, revision or privacy boundary invalidates continuity. Up to 100 choices live in memory. Similarity scores and search exclusions never authorize interruptions.

Python measures monotonic eligible milliseconds. Invalidation suspends accumulation before a focus change. Only another verified member of the same declared pair can continue the run. The service sends a deadline hint over the existing History operation. Shell owns one cancellable deadline and, if needed, a temporary aggregate idle watch. Shell checks focus, availability and safety before requesting a decision and again before rendering. Normal operation adds no periodic scan.

Archive validates session, generation, event, opaque candidate, permissions and action. The existing return operation keeps its original wire format. Away messages add `kind=away`. A live offer reserves the existing shared budget until acknowledged or cancelled. Evaluation uses a shadow budget. Settings shows current progress, aggregate counts and the last completed outcome without saving an activity log. The panel and existing character own the passive dot, explicit card, accessible actions and dismissal. Review rechecks access before requesting details. No new database, model job or daemon is involved.

See the [6.4 release report](reports/phase-6-4-away-check-in.md) for coverage and limitations.

## Phase 6.5 · Reminder preferences

The privacy schema adds one GSettings key, `reminder-preferences` of type `(uubuu)`. It holds return and away delays in active minutes, a quiet-hours flag, then the start and end in local minutes from midnight. The default is `(10, 10, false, 1320, 420)`. Settings validates both times and saves the tuple together. Normal **Give me longer** advances one delay by one preset. Missing legacy keys use the old defaults. Invalid tuples suppress automatic prompts until repaired. The backend watches this key independently of history and observation access.

The Python service uses monotonic time for eligibility, stability, snooze and cooldowns. It uses local civil time for the half-open quiet interval. The Shell checks the schedule at delivery, keeps at most one quiet boundary timer while configured, and rechecks local time during existing focus health checks. On a boundary, a settings update or a late callback, invalid reservations cannot release a stale prompt. Quiet hours cover the automatic login question, group suggestions and both reminder types. No automatic model inference, new observer or database change is involved.

A valid displayed cue can set one in-memory mute for the current observation session plus an explicit mark ID, or the current goal ID when unmarked. The service uses these opaque references internally. Settings only receives a scope type and a fresh revision for unmuting. Unmute must match the current session, generation and mute revision. Removing or replacing the mark, changing that goal, clearing activity state or ending the session clears the mute. A timing reset only touches the timing key. Real prompt counts, cooldowns and break state remain in force. Quick test keeps its 15-second thresholds and cannot write a longer interval.

The update manager accepts the previous 59-file manifest. It builds the 60-file version 26 package and reconstructs version 25 from a checked reverse delta before compiling the schemas. Version 24 uses the previous delta after that step. Rollback removes only verified package files absent from the selected version.

## STARTER · Everyday assistant (6.6.0 · extension 27)

Stages A–C build on the Phase 6.5 architecture with zero new dependencies, zero schema changes, zero new persistent storage paths and zero new background capture or model calls.

- **Pure reply contract (`companion/replies.py`).** Converts service-owned answer state into a structured `reply` object (`kind`, `message`, `qualification`, `next_step`, `source`, `evidence_refs`, `actions`, `coverage`, `review_required`). The closed `ALLOWED_ACTIONS` allowlist prevents model prose from generating controls, permissions, timestamps or tickets. Existing response fields (`answer`, `facts`, `details`, `members`, `measurement`, `ticket`, `status`) remain intact for compatibility.
- **Persistent inline composer (`gnome/character/bubble.js`).** Separates `headerSlot`, `scroll`/`content`, `composerSlot` and `footerSlot` so ordinary refreshes preserve the `St.Entry` actor, draft text, cursor, selection, IME state and keyboard focus. Privacy resets and `dismiss()` destroy the composer and wipe the draft immediately. Focus returns to the prior actor only if the bubble still owns focus and the original window is still focused and un-minimized.
- **Simplified conversation & panel (`gnome/character/conversation.js`, `gnome/panel.js`, `gnome/extension.js`).** First-use onboarding displays **Hi, I’m Doodle**, stays paused, and offers **Try an example** (local fictional walkthrough) and **Choose what to remember**. `askDoodle()` opens the inline composer when Doodle is active with bubbles enabled outside fullscreen, falling back to GTK Settings otherwise. Inline follow-ups unsubscribe prior `Ready` signals before re-subscribing.

## STARTER stabilization (6.6.1 · extension 28)

6.6.1 preserves the 61-file STARTER architecture with zero new dependencies, schema keys, storage paths or feature stages.

- **Two-step ticketed deletion (`companion/history.py`, `companion/settings.py`, `gnome/panel.js`, `gnome/extension.js`).** The panel replaces one-click erase with **Pause observation**, **Clear current session** and **Delete saved history…** (opens Settings → History). `prepare-forget` resolves scopes (including `session_hash` before reset) and issues a 60-second one-use UUID ticket stored in memory. `confirm-forget` accepts only that ticket, writes a versioned `{"v":2,"id":...,"scope":...}` pending marker, resets live memory and deletes the confirmed scope. Bare `op='forget'` fails safe. Legacy unverifiable `pending-erase` markers are quarantined on startup without auto-deletion while retention purge stays active, and Settings offers **Clear legacy pending deletion**. `hideHistory()` sends `cancel-forget` only when a ticket exists.
- **Truthful observation & history health (`gnome/panel.js`, `gnome/extension.js`).** `observationHealth()` separates live capture states (including Overview, idle, stabilizing, privacy restriction and app approval needed) from `historyState`, hides identity when restricted, and reports **Doodle is paused · live memory reset pending** / **Doodle is paused. Reconnect to try again.** on disconnect.
- **Unified today summary & conversational references (`companion/answers.py`, `companion/hybrid.py`, `gnome/character/conversation.js`).** `Summarize my day` and `Summarize today` share the saved-day scope even with an empty live session; `Summarize my current session` stays live-only; disabled history refuses to fabricate a zero day. UI-only recalls pass a validated `anchorEvent` for `What was I doing right before this?`. Disjoint bare-modifier groups (`len(distinct_core) >= 2`, one unique modifier per title) trigger structured clarification instead of silent combining, and `pending_choices` resolves `Both`, `all [count]`, `the other one` and unique modifiers (deferring `rephrase` until after choice matching, and routing single non-duration picks via `recent_member` while keeping follow-up state intact).
- **Group-first BGE named search (`doodle_hybrid/discovery.py`).** `group_query_cosine()` measures unit-normalized sum cosine against coherent groups discovered under the unchanged `POLICY['bge']` operating point `(0.623, 0.653, 0.055, 0.52)`. `bge_named()` aligns anchored single-group queries (skipping explicit `name.ext` filename queries) and unanchored group contenders, runs `resolve_rivals()` for named queries too, and sorts label batches before calling `matrix()` so ONNX float32 SIMD order cannot flip borderline scores.
- **Grammar & typed provider outcomes (`companion/hybrid_worker.py`, `companion/replies.py`).** Provider results emit machine-readable `outcome` codes (`valid`, `abstained`, `timeout`, `rate_limited`, `auth_error`, `quota_error`, `model_missing`, `transport_error`, `unverified`, `malformed`, `cancelled`, `expired`, `revoked`, `unknown_dispatch`, `local_only`, `review_pending`) instead of guessing errors from warning text. `replies.py` strips verified app suffixes for display, preserves dates when not today, and fixes first-seen and singular/plural phrasing.
- **Packaging (`manage.py`).** `RUNTIME` stays 61 files (`V26` plus `companion/replies.py`). `docs/reports/6.6.0-to-6.5.0.json` stores the SHA-256-verified reverse delta from `fa196d4` (`6.6.1` / extension `28`) back to `7ce2bc2` (`6.5.0` / extension `26`). Because `6.5.0` had legacy one-click panel erase, rollback is documented only as an emergency downgrade with explicit warning.

## Complete Phase 6 everyday assistant (6.7.0 · extension 29)

6.7.0 builds forward from 6.6.1 (extension 28) while stopping strictly before Phase 7 (no document reading, selections, screenshots, OCR, vision, or app automation).

- **One authoritative writer & route policy (`companion/answer_policy.py`).** Resolves `hybrid-reasoning` (`off` / `ollama` / `nvidia` / `openrouter`) independently of retrieval (`hybrid-backend`), never letting legacy `default_provider` override Ask (surfacing a mismatch notice once). Classifies `note_save`, `note_recall`, `general`, `draft`, `unsupported_alarm`, and personal tasks without English magic words (`"why"`, `"explain"`, `"suggest"`). Checks three new opt-in privacy keys (default `false`): `general-cloud-text`, `share-notes-cloud`, and `ollama-auto-local`. Produces typed blockers (`pending_deletion`, `config_unavailable`, `profile_missing`, `sharing_off`, `summaries_off`, `general_cloud_off`, `notes_cloud_off`, `broader_excluded`, `no_eligible_sources`) and a SHA-256 `policy_rev` re-verified before dispatch.
- **Bounded RAM conversation, retry, and session notes (`companion/conversation_state.py`).** Stores session-only manual notes (`16` max, `160` chars each, separate from `History.save_goals` with zero backfill when history is enabled later), working conversation turns (`6` turns / `12 KiB` UTF-8 / `600 s` TTL), and the latest retryable turn (`turn_id`, `attempt_id`, exclusions, `last_valid_message` shown as `"Earlier answer"` on failure). Write actions (`note-save-*`) are never retryable. Independent general chat turns survive unrelated focus switches while live-dependent work still invalidates.
- **Purpose-specific generation contracts (`companion/answer_contracts.py`, `companion/hybrid_worker.py`).** Adds `general`, `draft`, and `personal` prompts and validators via `hybrid_worker.generate()`, preserving byte-identical frozen payloads, `verify_local(model, 'completion')` for Ollama, Keyring validation + bounded 300 s NVIDIA catalogue receipts, and post-catalogue `authorized()` rechecks. Legacy `confirm()` stays intact for title reviews.
- **Unified reply envelope & UI (`companion/replies.py`, `gnome/character/conversation.js`, `gnome/panel.js`, `companion/settings.py`).** Extends `reply` with `turn_id`, `attempt_id`, `state`, `provenance`, `retry_allowed`, `earlier_answer`, and allowed actions (`retry_answer`, `stop_request`, `save_note`, `use_builtin_once`, `change_model`). First-use onboarding keeps observation paused with the inline composer ready for notes. Settings pages organize cleanly as `Answers`, `Memory`, `Reminders & Appearance`, and `Session` (preserving all existing controls and routes). Reminder review cards gain an explicit **Ask about this** action while keeping opening Review zero-AI.
- **Packaging (`manage.py`).** `V28` freezes the 61-file `6.6.1` package; `RUNTIME` adds `companion/answer_policy.py`, `companion/conversation_state.py`, and `companion/answer_contracts.py` (64 files). `docs/reports/6.7.0-to-6.6.1.json` provides a SHA-256-verified reverse delta supporting `rollback-v28` back to `fa196d4` (`6.6.1` / extension `28`), with chained `rollback-v26` / `v25` / `v24` preserved.

## Delivery in 6.7.1

The existing Shell extension and service still own the desktop session. Only the extension uses the authenticated history operation on D-Bus. GTK exchanges bounded JSON snapshots and commands on the panel's private pipe. It displays the same service reply as the character. Opening Settings selects a four-row landing page. A deliberate Ask, History or full-answer action targets its own page.

| Entry | Decision and data | Final surface |
|---|---|---|
| Character composer or panel Ask | Conversation.submitQuestion or the GTK entry sends search to the panel. Hybrid.request checks owner, reset, pending deletion, request shape and current scope. | The panel publishes one revision to the bubble and Settings. GTK is available with the character hidden. |
| Leave or list notes | The service previews note text, waits for a choice and separates session storage from the serialized SQLite writer. An ordered choice selects a specific source. | A receipt follows the write. Both surfaces can save or remove a selected session note. Only a successful commit removes its temporary copy. Saved activities use revision-checked controls. |
| Independent chat or rewrite | The classifier can bypass activity lookup. Authorizations follow sources through follow-ups. A rewrite keeps its source separate from the latest accepted draft. | The service builds a typed reply, with the model credited only after validation. |
| Recall, time and daily summary | The activity planner computes facts from permitted live or saved intervals. It projects a separate eligible title set for the writer. Summaries use both hosted grants. | The fact and supported explanatory prose share a card. Details distinguish search, requested writer and actual writer. |
| Return or away cue | Review is local. An explicit question binds to the reviewed mark or current linked goal. Drafting uses only the reviewed next step with separate note-sharing authority. Stale references fail closed. | The normal Ask flow handles the resulting request. |
| Retry and Stop | A logical turn can have several attempts. Only the latest eligible identity can start another attempt. Each review is a separate single-use grant. | Both interfaces share the pending state. A failed replacement can retain a labeled earlier answer until revoked. |

### Authority and storage

The active writer is the existing hybrid-reasoning preference. The profile file supplies its model and controls. Saved connection defaults and the local search choice are independent. Profile writes are read back. Automatic local use needs the explicit grant and a matching saved tag. Note sources still require review. An opaque credential-revision setting invalidates service plans on key changes. Neither new schema string contains activity or a key.

For a review the service freezes the final serialized body. Confirmation consumes its ticket. The child reconstructs the body, checks local capability or hosted catalogue and rechecks the credential where applicable. It asks the parent for one last decision over its existing private pipes. The parent checks current authorization. The worker checks the configuration and deadline again. Stale callbacks cannot replace a newer result. A stopped operation can have an unknown delivery status.

Conversation state is RAM-only, bounded by six turns and 12 KiB of serialized records. A ten-minute upper bound and earlier source expiry apply. Live reviews are stricter and can expire on an observation generation change. Session notes use a separate collection of at most 16 notes, each up to 160 characters. A standalone persistent note uses a paused, unlinked goal. The writer stages the complete activity book and preserves the selected goal. The saved note is added to any compatible activity Undo snapshot without extending its deadline. This keeps unrelated edits reversible. Undo is invalidated if the snapshot would exceed the 32-goal limit. Stored notes and permitted observations share the existing plaintext SQLite store and 168-hour retention. Reading or retrying does not renew the source.

The introduction of extension 30 leaves the 64-entry package layout intact. The checked reverse delta restores the incoming 6.7.0 runtime before any older reverse delta is applied. See the [verification report](reports/phase-6-delivery.md) and [owner checks](verification.md#phase-6-owner-checks).


## Answer lifetime and local search in 6.7.2

The service maintains separate deadlines for dispatch and reading. The single-use review deadline stays at most 90 seconds. Both the service and the worker check it before transmitting the frozen bytes. The worker has a separate 70-second timeout. A completed send may cross the review deadline while the current turn, settings and evidence must remain valid. Answer expiry is bounded by the original turn and the earliest applicable source expiry. The panel respects that timestamp and caps completed results at ten minutes. The GTK Session entry keeps one editable question in memory with a separate cleanup timer.

The pinned quantized BGE worker encodes distinct titles together and the optional query separately in one CPU session. This removes query-dependent changes to the similarity between the same titles. When two additions compete, the second independent title matters until both have enough support, then contrast with unrelated titles decides. For named searches, two literal anchors can correct a broad cluster. Sharing only part of a multiword query cannot by itself add a title from outside the group. The local and shareable evidence sets continue to be ranked separately.

The two new reply actions route to existing settings through the panel pipe or directly in GTK. They grant no access. The [release report](reports/phase-6-7-2.md) describes the tests and reverse delta.

## Activity reviews and Retry in 6.7.3

Once a search, summary, comparison, duration, time or app answer is rendered, the service can keep the fixed evidence for that turn. It checks the owner, session, archive epoch, goal revision, permissions, configuration and deadlines again on ordinary focus changes. Only the focus generation may advance. Current-window requests, marker and event references, privacy gaps, new sessions and in-flight work retain their cancellation rules.

When the generation advances, the service discards the previous approval. The panel immediately removes the ticket from both renderers. A read-only preview keeps the original expiry. **Refresh review** uses the current turn and attempt to obtain a fresh approval for the same evidence. Retry reuses the reviewed subset. Exclusion and local corrections discard the previous subset before another preview can be made.

A failed or stopped replacement that displays an earlier answer uses the remaining reading time. A review, including one opened by Retry, has at most 90 seconds. Neither focus changes nor retries extend the original turn beyond ten minutes or the evidence expiry.

## Response handling in 6.7.4

The v2 observation call has a six-second timeout. For a typed timeout on a running observation, the Shell makes one read-only recall at the next sequence. The authenticated owner, session, generation, mode and sequence must agree. On success the Shell samples fresh focus. Failure follows the existing paused reset path. No start, mark, provider call or grant is replayed.

History recovery requires successful policy reconciliation and a read from the current writer revision. Older callbacks cannot clear a newer fault. A failed recovery leaves saving paused.

Ask treats the custom writer as hosted. The saved HTTPS prefix determines both the displayed endpoint and the keyring scope. The worker rebuilds the approved bytes, checks configuration and authorization, and dispatches directly to Chat Completions. Model listing is optional. The generic standalone transport retains its fixed destinations. The Ollama warm setting only affects local requests and changing it invalidates pending approvals.

## Screen questions in 6.7.5

The Answer writer is still the user's explicit choice. Direct providers share the existing hosted policy, request budget and validation. `companion/native.py` converts the task contract into Gemini generateContent or Claude Messages before the preview is built. Only the worker resolves the key during an Ask. It regenerates and compares the payload, confirms current configuration and authorization, then sends to a fixed HTTPS origin. Native replies must finish normally. Tool calls and truncated output fail validation. The original evidence checks still apply to activities.

The Session window reads a clipboard texture only on **Paste screenshot**. It scales to at most 1440 pixels on the longer side and encodes at most 160 KiB of JPEG. The selected JPEG is decoded for display. The Shell passes the image to the authenticated service through the existing History method. A larger message allowance applies only to the screen action, with the ordinary 4096-byte envelope limit outside the image.

The service binds the preview to a digest of that JPEG. The GTK review substitutes the displayed image for the Base64 field. GTK checks the digest before showing approval and again on click. The character has no independent image approval button. Unsubmitted images time out after two minutes, and the review has a 90-second deadline. A dispatched image can remain in process memory until the worker finishes. The image is excluded from conversational turns and the database. The validated text goes to both Session and the character when bubbles are enabled.

Explicitly saved screen text uses the existing SQLite note store with the label “Screen excerpt”. It shares the 32-entry activity and note limit, seven-day expiry, export and deletion paths. Search ranks only eligible, labeled excerpts, rechecks the archive revision and expiry before rendering and returns at most three matches. BGE and local MiniLM use the existing isolated inference paths. No embedding index or image collection persists. Ordinary note search can also find these excerpts. The label filters excerpts but cannot verify where the user obtained the text.

## Context across apps in 6.7.6

The panel, Memory page and optional login action start the same title session. The start envelope accepts the boolean `context_all` only with `all_apps`, `broad`, title mode and no exact-window matches. The session identity binds subsequent focus events and Ask reviews. Pause resets all temporary grants. The ordinary All apps and Broader observation modes keep their previous behavior.

The observer accepts an unfamiliar category only with a verified desktop identity in this mode. The Python service independently resolves that entry. Explicit app restrictions, private-window indications, credential exclusions and title filtering run before titles become evidence. A title grant alone does not enable AT-SPI. New categories stay out of saved history. Browser and terminal details are stripped from restricted views.

Live Ask uses the expanded title scope for local ranking and reviewed questions. Doodle checks the current desktop registry again before provider dispatch. Hosted generation still requires the appropriate sharing grant, a current preview and one approval. Dated archive retrieval uses its original registry and individual grants. If a query implicitly selecting today has zero archived candidates, a separate live query can supply today's session-only evidence. Doodle never adds the two durations together.

A current-context question takes the current-window route. A session summary does not depend on a previous subject. When broad retrieval has no supported group, live context can show up to four recent observations in order without asserting a relationship.
