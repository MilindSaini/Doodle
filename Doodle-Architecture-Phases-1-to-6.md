# Inside Doodle

A developer’s study guide to Phases 1–6 · Source 5.8.5 · GNOME extension 21

**Start with a question.** You worked on a poster, checked a spreadsheet, then opened a meal plan. When you ask “Where was I?”, which observation should win? When you ask “How long did I work on the poster?”, which seconds count? When you return, should Doodle speak?

Each question needs a different kind of evidence. Recall looks for a specific place. Search tries to find related work. Timing needs measured intervals. A reminder also needs a safe moment and permission to interrupt.

This guide follows the uploaded `Doodle(2).zip`. Phases 1–5 describe the inspected implementation, including older code that remains for compatibility. **Phase 6 is a design proposal.** A source version doesn’t establish which build is running on your machine. All examples use fictional activity.

## 01 · The architecture in one picture

Doodle is a **local desktop application with two main runtime components**. A JavaScript extension runs inside GNOME Shell. A separate Python process runs under your Linux user. The extension owns desktop interactions. Python owns the state, the evidence and the answers. Settings and optional workers run separately when needed.

```mermaid
flowchart TD
  A["GNOME Shell / Mutter"] --> B["GJS extension"]
  B <-->|"Session D-Bus"| C["Python service"]
  B <-->|"Private pipes"| D["GTK settings"]
  C --> E["Live timeline and goals"]
  C <-->|"Optional writer"| F["SQLite history"]
  E --> G["Local question engine"]
  F --> G
  G --> H["Optional local embeddings"]
  G --> I["Local facts and answer"]
  H --> I
  I -->|"Reviewed request only"| J["Optional chat provider"]
  J -->|"Validate evidence"| I
  I -->|"Through service"| B
```

Think about the process boundaries as you read the diagram.

| Component | Runs where | Responsibility | Why separate it |
|---|---|---|---|
| Shell extension | Inside GNOME Shell | Observe permitted desktop events, draw character and bubble, route controls | It has direct access to Shell state. Blocking code here can affect the whole desktop. |
| Service | Per-user Python process | Validate requests, maintain timeline, coordinate history and answer questions | Keeps business logic independently testable. |
| Settings | Separate Python GTK window | Longer forms, permissions, goals, Ask and request review | The character stays light. The Settings window can accept deliberate keyboard input. |
| History writer | Background thread inside the service | Serialize SQLite tasks through a bounded queue | A disk operation need not block the main event loop. |
| Accessibility and search workers | Child processes, when needed | Query permitted accessibility metadata, rank evidence, run optional model work | A slow child can be cancelled. The Shell does not load the embedding runtime. |
| External services | Optional loopback or remote process | Ollama, NVIDIA direct or OpenRouter | Model use depends on the chosen feature, permissions and review. |

A useful analogy if you know web development is a view, a controller, domain logic and storage. The differences matter. The main UI is part of the desktop, the internal transport is D-Bus and Doodle exposes no web server. A background thread shares process memory. A child process has a separate address space and communicates through messages. Neither boundary by itself makes data private.

### Technology map

| Technology | What to learn | Where Doodle uses it |
|---|---|---|
| Ubuntu, Wayland, GNOME Shell, Mutter | A compositor manages windows, display and input. Shell exposes focus and window events to its extension. | `gnome/extension.js`, `gnome/observer.js`. GNOME 46 Wayland is the primary target here. Metadata also declares Shell 50. |
| GJS, JavaScript modules | GJS lets JavaScript use GNOME libraries through introspection. | Extension lifecycle, signals, menus and asynchronous callbacks. |
| GLib, Gio, GObject | Event loops, timers, asynchronous I/O, signals, D-Bus and settings. | Used from both GJS and Python through GNOME bindings. |
| St, Clutter, Shell CSS, PNG sprites | Native widgets, scene actors and timed frames. | `gnome/character/` and `gnome/stylesheet.css`. |
| Python 3, PyGObject, GTK 4, libadwaita | Domain logic and native preferences. | `companion/service.py` and `companion/settings.py`. |
| systemd user service, D-Bus, JSON, GVariant | Start processes, locate services and exchange structured messages. | `systemd/where-was-i.service`, `companion/service.py`. |
| AT-SPI, Gio file monitors, MPRIS | Optional selected labels, file events and media playback metadata. | `companion/accessibility.py`, `companion/sources.py`. |
| SQLite, Python `sqlite3`, GSettings, libsecret | Different stores for activity, choices and credentials. | `doodle_memory/`, `gnome/schemas/`, `companion/credentials.py`. |
| TF-IDF, cosine similarity, rank fusion, clustering | Information retrieval and membership decisions. | `doodle_hybrid/engine.py` and `doodle_hybrid/discovery.py`. |
| ONNX Runtime, NumPy, Tokenizers | Optional CPU embedding inference. | `companion/bge_worker.py`. |
| Python unittest, Node.js, GJS, private D-Bus, disposable GNOME | Test layers independently. | `test.sh` and `tests/`. Node.js runs simulations during testing. GJS runs the desktop extension. |

## 02 · Login, consent and message passing

### What starts when you log in?

1. The enabled user unit `where-was-i.service` is associated with the graphical session. It starts `/usr/bin/python3 -Bs -m companion.service` in the installed backend directory.
2. The backend exports an object on the session bus and acquires the bus name `local.wherewasi.Companion`. With `Type=dbus`, owning this name signals readiness to systemd.
3. GNOME loads the enabled extension `where-was-i@companion.local`. The extension watches for the service. The service watches for the current owner of `org.gnome.Shell`. Either can appear first.
4. Shell and service establish a clean session boundary. A fresh installation defaults to observation off. A user can explicitly configure an automatic startup mode. Observation, history and AI choices are separate.
5. After a permitted start, the backend returns a new session ID. Only then should observations under that session count.

**Why your earlier panel could say “service unavailable” while the extension was ACTIVE.** GNOME can draw the character when the backend is missing. A running service can also have observation paused. Even a valid live session can have saving disabled. Check all three states before blaming the search model.

### The D-Bus contract

D-Bus routes a message to a named process. A service name selects the recipient, an object path selects an object and an interface describes its methods. A method returns a reply. A signal announces a change. Doodle’s v2 methods carry a JSON string inside a typed GVariant message.

| Part | Actual value or role |
|---|---|
| Bus name | `local.wherewasi.Companion` |
| Object path | `/local/wherewasi/Companion` |
| Current interface | `local.wherewasi.Companion2` |
| `Dispatch` | Start, invalidate, focus, gap, mark, notes, enrich or recall. Request limit 32 KiB including framing. |
| `History` | Storage operations, activities, health and hybrid questions. Request limit 4 KiB. Its name covers more than persisted history. |
| `Ready` | A signal that tells the Shell a background result is available for an identified context. |
| Compatibility | `local.wherewasi.Companion1.Step` serves older clients. Study the v2 path for current development. |

The service checks the unique sender against the current GNOME Shell owner. That limits arbitrary bus callers. Other extensions can share the Shell process, so it is not an isolation guarantee between extensions. Settings normally uses line-delimited JSON through private pipes to the Shell. Shell forwards allowed actions.

## 03 · Phase 1 — Remember where you were

Start with `companion/core.py`. The original `Recall` object stores a current place, a previous place and a mark. A place has approved display data, a monitor, a workspace and a timestamp. You can understand the original idea without a database or AI.

| User action | Now | Before | Marked work |
|---|---|---|---|
| Open poster in an approved editor | Community poster | — | — |
| Mark this place | Community poster | — | Community poster |
| Switch to a spreadsheet | Print budget | Community poster | Community poster |
| Open another document | Meal plan | Print budget | Community poster |
| Remove the mark | Meal plan | Print budget | — |

With the mark, “Where was I?” prioritizes the poster. Without it, the previous observation is the budget. A mark is an explicit instruction about what matters. The previous place is a chronological fact. Neither proves what the user was thinking.

In v21, follow `companion/timeline.py` and `gnome/character/conversation.js` for the richer path. If live context is unavailable, an explicit request can fall back to an eligible saved recovery record. The app keeps that record separate from the live marker.

**Study principle — state reduction.** Given the old state and an accepted event, determine the next state. The service can test this with a fake clock. It never needs a real GNOME window to prove that removing a mark restores the correct fallback.

## 04 · Phase 2 — Bring the answer to the desktop

The character visualizes application state. An accepted mark can cause a celebration. A pending question can show a thinking pose. The appearance alone cannot establish that a database write succeeded.

| Module under `gnome/character/` | Responsibility |
|---|---|
| `character.js` | Creates and coordinates Shell actors and visual preferences. |
| `player.js` | Selects resting mood or temporary pose, resolves priority and computes the frame. |
| `sprites.js` | Loads the requested transparent PNG sheet and selects a cell. |
| `interaction.js` and `movement.js` | Click versus drag, lost-pointer recovery and monitor-aware placement. |
| `bubble.js` and `conversation.js` | Lay out text, route buttons, display evidence and manage review pages. |

The eight poses are focus, curious, welcome, sleep, think, pout, celebrate and walk. Each sheet is 1,024 × 768 pixels, arranged as eight columns and four rows of 128 × 192 cells. At normal speed, most poses use 32 frames over two seconds. Sleep takes four seconds.

```python
# Equivalent timing math for a normal two-second pose
frame = int(((elapsed_ms % 2000) / 2000) * 32)
column, row = frame % 8, frame // 8
```

At 750 ms the sprite is frame 12, column 4, row 1, counting from zero. Using elapsed time lets a late callback catch up. The player can choose a one-time reaction over a walk and resume the resting mood after it ends. Visibility, lock state and reduced motion affect playback. The character and Settings share actions, while the user deliberately focuses Settings for typing.

<!--lab:sprite-->

**Test yourself.** A service response from an old session says “mark saved”. Should Doodle celebrate? No. Validate the reply and current session before triggering the one-time visual effect.


## 05 · Phase 3 — Observe many applications safely

### Follow one window switch

Open `gnome/extension.js` and search for `_track`, `_invalidate`, `_schedule`, `_observe`, `_call` and `_accept`. These functions describe the path from a changing desktop to a stable observation.

```mermaid
sequenceDiagram
  participant G as GNOME
  participant S as Shell extension
  participant P as Python service
  participant W as AT-SPI worker
  G->>S: Focus changes
  S->>P: Invalidate previous generation
  S->>S: Wait 450 ms and verify current window
  alt Unknown or blocked window
    S->>P: Anonymous gap
  else Permitted observation
    S->>P: Focus with allowed fields
    P->>P: Recheck identity and normalize
    P-->>S: Current timeline view
    opt Selected label allowed and available
      P->>W: Bounded accessibility lookup
      W-->>P: Selected item result
      P-->>S: Ready for current key
      S->>P: Enrich if focus is still current
      P-->>S: Updated timeline view
    end
  end
```

1. **Invalidate immediately.** When the focus changes, close the old timing interval. Stop using previous pending results.
2. **Debounce.** Wait about 450 ms for focus to settle. During rapid Alt-Tab switching, many transient windows disappear before Doodle reads them. A five-second visit can therefore contribute less than five recorded seconds.
3. **Check identity and permission.** Look up the app’s desktop identity and category. Apply the platform’s maximum allowed detail plus user settings before reading a title. A title is untrusted text.
4. **Normalize.** Send an approved observation or a gap. Python rechecks registered application details and validates the input in `companion/events.py`. It can reject a sample even if Shell submitted it.
5. **Optionally enrich.** Some allowed apps expose a selected tab or document through the accessibility tree. A worker looks for a narrow selection. It avoids reading the document body. An unsupported application can supply no useful reference.
6. **Apply the result only if still fresh.** A late response about tab A must not overwrite tab B. The Shell uses the service’s accepted view to refresh the panel and the character.

### How can this work across hundreds of apps?

Use the same evidence format for every application. A registered desktop entry supplies identity and category hints. A generic adapter handles the common case. Additional adapters recognize specific title conventions. AT-SPI can expose an accessible object when the application implements it. None of these mechanisms reveals a person’s full intent.

| Situation in the inspected build | Safe evidence |
|---|---|
| Ignored or positively identified sensitive window | No identifying observation. A gap breaks continuity. |
| Recognized browser or terminal | At most the app name when permitted. Browser page titles and URLs are outside the current collection policy. |
| Approved editor with title access | A filtered title. It can often suggest a filename. |
| Approved editor with selected-label access | A selected label and sometimes a stable tab reference, subject to successful verification. |
| Unknown or unsupported identity | Usually abstain. A special temporary anonymous window grant can provide a limited generic observation. |

This explains a frequent misunderstanding. Earlier screenshots showed Chrome page titles. The newer 5.8.5 policy deliberately caps recognized browsers at app-only. “All apps and titles” still respects that ceiling. A stronger language model cannot recover an unrecorded webpage.

<!--lab:policy-->

### The identifiers you should memorize

| Identifier | Question it answers |
|---|---|
| `session` | Which authorized observation run owns this request? |
| `seq` | Is this the next expected operation in that session? |
| `generation` | Has focus been invalidated since this work started? |
| `segment` | Was there a gap that breaks continuity between observations? |
| `event_id` | Which observed visit is being selected, marked or corrected? |
| `window_ref` | Is this the same live window? One window may contain several documents. |
| `tab_ref` | Did the app expose the same verified selected tab in that window? This field may be absent. |

`Timeline.key()` combines the session, generation, current window reference and event ID. It protects pending work. A return to a previously selected tab can create a different event ID. The two visits can refer to the same object. A document-only accessibility result can have a label but no `tab_ref`. Even a matching tab reference needs checks for changed content.

**Race condition to understand.** At generation 12 the worker starts reading the poster’s selected label. You switch to the meal plan. The extension invalidates generation 12. If the old reply arrives at generation 13, discard it. Reading the data correctly was only half the job. Applying it to the correct point in time matters just as much.

## 06 · Phase 4 — History, context and user intent

### 4.1 · What survives a restart?

| Information | Storage and lifetime |
|---|---|
| Latest visits, current live mark and corrections | A bounded Python timeline, normally up to 100 spans. Reset on session boundaries. |
| Saved observations | Optional SQLite database with rolling seven-day retention. |
| Saved goal and next step | Depend on their separate saving permissions and expiry. |
| Character and observation preferences | Separate GSettings schemas. Provider profiles use local configuration. |
| Saved provider key | Optional Secret Service storage through libsecret, separate from the history database. |
| Follow-up subject | Temporary references for up to ten minutes, with earlier invalidation possible. |
| BGE vectors | Computed during local ranking. The inspected path has no persistent embedding index. |

The usual database path is `~/.local/share/doodle/history/history.sqlite3`. If `XDG_DATA_HOME` is configured, it replaces `~/.local/share`. The database is local plaintext with restricted filesystem permissions. Other programs running as the same account may still read it.

Open `doodle_memory/store.py` to see the schema. `spans` contains start/end, app, permitted detail, activity state and marking information. `span_clock` adds higher-precision timing and segment information where available. `goals` and `memberships` link saved activity. `policy` helps reconcile privacy changes. Day and expiry indexes support the common read and cleanup paths.

### Why a ten-minute window needs more than one focus event

Imagine you open one editor and never switch windows for ten minutes. A tracker that saves only when focus changes could lose the entire visit if the machine shuts down. Doodle adds periodic confirmation to its event-driven design.

- While saving, the Shell checks the focused window and activity state about every three seconds. It sends a compact pulse. With saving disabled, the existing health and focus recovery check runs less frequently.
- `companion/history.py` joins the pulse to the approved live row. `doodle_memory/tracker.py` checks whether the same identity and timing state are still valid. An early confirmation can save the first interval. The normal checkpoint period is about 30 seconds.
- `doodle_memory/worker.py` sends writes through a queue of up to 128 jobs to a single background thread. A checkpoint extends the current span. Ten minutes of uninterrupted work need not create a new row every three seconds.
- Idle, unknown, midnight, a focus switch and privacy boundaries can split intervals. If the process crashes, the unconfirmed tail can be lost. Shutdown must never create apparent work until the next login.

**Three clocks to distinguish.** Wall time answers “Was that yesterday at 8 pm?” Monotonic elapsed time measures a duration without relying on changes to the system clock. Activity state records whether that elapsed interval is foreground, idle or unknown. Suspend and resume need explicit handling. A timer firing is never proof that the user worked.

The fictional reboot demo produced this breakdown.

| Interval | Visible | Foreground | Idle |
|---|---:|---:|---:|
| Editor | 10 min | 10 min | 0 min |
| Browser | 10 min | 2 min | 8 min |
| Shutdown overnight | 0 min | 0 min | 0 min |
| Total | **20 min** | **12 min** | **8 min** |

Quiet reading can count as idle after about 60 seconds. “Foreground” is a measurement based on the available signals. It cannot establish how closely someone was reading.

**Seven days means 168 hours.** Expiry is based on the start of each segment. Local calendar views can straddle eight dates. A powered-off machine cannot execute cleanup. Expired data is handled when the store runs again. Turning off saving leaves prior records to expire. Use the explicit erase flow for immediate deletion and wait for confirmation. A cleared RAM session alone proves nothing about disk deletion.

### 4.2–4.5 · Add context without counting it twice

| Capability | Implementation and limits |
|---|---|
| 4.2 · Application awareness | Combine desktop metadata, filtered titles and optional selection evidence. The foreground window remains the authority for time. |
| 4.3 · File events | Gio monitors approved directories for direct changes. It can retain a permitted basename. A save event does not prove the person edited that file for ten minutes. No general document reader or Git history analysis runs in this path. |
| 4.4 · Media | MPRIS is a D-Bus interface for media players. Approved players can supply playback state and authorized track metadata. Playback can overlap foreground activity. |
| 4.5 · Goals | Daily check-in, named activities, manual assignment, pause, finish, separation, merge and undo use `companion/activities.py`. A user-confirmed relationship carries more weight than a suggested one. |

The folder and media paths share a bounded, volatile buffer of up to 30 auxiliary records. They do not create their own foreground history or model corpus. If music plays for ten minutes while the editor stays focused for ten minutes, the user has ten minutes of wall-clock activity.

Phase 4 already has proactive group suggestions. A short recent view considers up to 30 eligible foreground visits across 900 active seconds. The rule looks for corroboration across distinct labels and at least 120 combined seconds, with further exclusions. A candidate can be proposed to the user. Confirmation controls assignment. The check-in and these group suggestions have separate opt-ins. Phase 6 adds a different decision about a verified return.


## 07 · Phase 5 — How Doodle answers a question

Try “How long did I spend on photography?” This is partly a language problem, partly a search problem and partly an accounting problem. Keep these responsibilities separate when debugging.

```mermaid
flowchart TD
  A["Ask Doodle in Settings"] --> B["Parse intent, topic and scope"]
  B --> C["Select allowed live or saved evidence"]
  C --> D{"Question type"}
  D -->|"Direct lookup"| E["Local chronological facts"]
  D -->|"Named topic"| F["Keyword and optional semantic ranks"]
  D -->|"Broad discovery"| G["Pairwise grouping"]
  F --> H["Accepted and possible visits"]
  G --> H
  H --> I["Local time and facts"]
  E --> J["Answer with Why and Details"]
  I --> J
  J -->|"Optional Review"| K["Separate provider-eligible records"]
  K -->|"Send once"| L["Reasoning and evidence checks"]
  L --> J
```

### Step 1 · Understand the request

`companion/answers.py` constructs a `Query` from the user’s question and selected scope. The English planner uses explicit rules, phrase handling, normalized words and dates. A local planner makes common questions fast even if every model is unavailable.

| English input tested with `plan()` | Actual intent | What happens next |
|---|---|---|
| How long did I spend on photography? | `duration` | Resolve the subject and total accepted foreground intervals. |
| How long on "photography"? | `duration` with a literal phrase | Restrict matching to the phrase. A camera-only label may be left out. |
| When did I first see it? | `when` with a referent | Resolve “it” against the previous valid subject. |
| What was my latest activity? | `last` | Look up chronology directly. |
| Which activities might be related? | `relationship`, broad | Compare observations with each other. There is no specific search topic. |
| Summarize my activities today | `summary` | Aggregate permitted activity for the selected day. |

### Step 2 · Define the evidence pool

`Hybrid.request()` coordinates the request. `live_rows()` projects recent visits. A saved scope uses the history path. `permitted()` rechecks app access, allowed fields, saved detail consent, masked content and the selected goal. A title may be eligible for local analysis yet excluded from provider review. A saved day may have hundreds of rows even though the live timeline holds 100.

Three different counts can all be correct. A summary might sweep 420 permitted visits, a single BGE batch might compare 16 distinct labels and the answer card might show four examples. The full-day sweep supports accounting. It does not mean all 420 labels were semantically analyzed. Look at coverage in **Why? → Details**.

### Step 3 · Search for exact and related terms

**Keyword search** is the default. `doodle_hybrid/engine.py → lexical()` creates a set of normalized terms per label. Terms are counted as present or absent. Less frequent words receive larger inverse document frequency weights. The implementation uses a smoothed IDF and a cosine-like normalized overlap.

```text
idf(term) = 1 + ln((N + 1) / (document_frequency + 1))
```

For four labels, a word in every label has IDF 1. A word in just one has IDF about 1.92. The code squares that weight for the vector dot product. There is no need to assign special importance to a particular app. The same term can become more or less useful as the candidate set changes. SQLite FTS5/BM25 is a comparison option in this build. TF-IDF is the default sparse ranker.

**An embedding** is a list of numbers representing a piece of text. Similar meanings can produce vectors that point in similar directions, even if the words differ. A fixed-size vector gives Doodle a way to compare “camera lens comparison” and “photography exposure” without programming a photography vocabulary.

| Local search option | Computation | Trade-off |
|---|---|---|
| Keywords | Python term matching and TF-IDF | No model files. Indirect relationships are easy to miss. |
| BGE Small English v1.5 | Pinned Xenova ONNX INT8 conversion of BAAI’s English model, executed locally in a dedicated Python environment | Up to 16 distinct eligible labels per batch. Extra process startup and memory. |
| MiniLM | `all-minilm:22m` through a verified local Ollama instance | Up to 12 eligible labels per batch. Requires the existing local runtime and successful local-only checks. |

A larger BGE discovery request can compare two time windows and a representative batch. Failure or missing model assets can yield a visible fallback to keywords. BGE does not require Ollama. NVIDIA is a separate reasoning choice.

### Step 4 · Follow BGE through the code

In `companion/bge_worker.py → infer()`, the short-lived worker performs the following operations.

1. Deduplicate input strings and tokenize the permitted text. The Doodle worker caps input at 128 tokens and pads the batch.
2. Prepare token IDs and attention masks. ONNX Runtime runs the quantized model using the CPU execution provider. Sequential execution, one-thread settings and disabled thread spinning limit ongoing CPU demand.
3. Obtain a 384-number representation per input. When the model returns token-level hidden states, the worker uses the first token vector. When the model returns a sentence embedding, it uses that output directly.
4. Check dimensions and finite values. Divide each vector by its length. The dot product of two unit vectors equals cosine similarity.
5. Return compact question-to-label scores when there is a named topic, plus pairwise label-to-label scores. The ranking process receives the scores. Doodle does not write a persistent vector index.

**Why compare labels with each other?** A broad question like “Which activities might be related?” gives no specific topic to embed. Pairwise scores reveal which permitted observations may form a group. For 16 distinct labels there are 16 × 15 ÷ 2 = 120 unique pairs. This quadratic growth is one reason the batch is bounded.

**Similarity is not probability.** A score of 0.65 does not mean there is a 65% chance you worked on a task. Model choice, wording, competing titles and truncation affect the scores. Calibrate using real model outputs and unseen examples.

### Step 5 · Fuse rankings, then decide membership

Named search can combine lexical and semantic rankings. Doodle’s weighted reciprocal rank fusion function uses one-based positions. With its default weight, a record gets the following contributions only from lists where it appears.

```text
score = 1 / (1 + lexical_rank) + 1.15 / (1 + semantic_rank)
```

| Record | Keyword position | Semantic position | Fused score |
|---|---:|---:|---:|
| A | 1 | 3 | 0.7875 |
| B | 2 | 1 | 0.9083 |
| C | Absent | 2 | 0.3833 |

The code returns **B, A, C**. This is Doodle’s implementation choice. A missing ranking contributes zero. A high rank gets a record considered. A separate decision determines whether to count its seconds.

`doodle_hybrid/discovery.py` compares candidate groups, starts with compatible evidence and checks whether another group explains a candidate better. With average linkage, the score between two groups uses supporting similarities across members. The v21 BGE path also tests reciprocal support, competition and a second witness for difficult additions. A guess should not automatically recruit a chain of weaker guesses. An explicit separation or contradictory goal can veto grouping.

The result may contain accepted visits, possible visits, manually selectable candidates and exclusions. A direct phrase match, explicit goal and user correction have different roles. Two identical titles are weak evidence for two independent objects. A vague list of one-word labels can justify asking for clarification.

### Step 6 · Calculate duration from evidence

Consider three synthetic saved intervals, measured in seconds from the same origin. This deliberately introduces overlap to test the accounting code.

| Visit | Interval | Decision |
|---|---|---|
| A · Photography exposure | 0–120 | Direct |
| B · Lens comparison | 90–180 | Accepted as related |
| C · Equipment budget | 200–240 | Possible |
| Blocked time | 100–110 | Idle or unknown |

Adding A and B naively gives 210 seconds. Their overlap is 30 seconds, so the union is 180 seconds. Subtract 10 blocked seconds and the answer is **170 seconds, or 2 min 50 s**. The literal-only visit A contributes 110 usable seconds. If you confirm C, the total becomes 210 seconds, or 3 min 30 s.

<!--lab:time-->

This example was verified against `companion/intelligence.py → measure()` with saved intervals. The live path starts with the foreground measurements already accumulated in the timeline. On the saved path, union and blocked-time removal prevent double counting. Rounding comes after aggregation. You can get correct math for the wrong group, which explains why earlier retrieval failures looked like clock bugs.

Your earlier photography example illustrates a different failure. The four recorded foreground values were 51 + 75 + 131 + 119 = **376 seconds**. Selecting only the two explicit photography titles yields 75 + 119 = **194 seconds**. The missing 182 seconds come from omitted visits. No change to the clock can restore omitted evidence.

### Step 7 · Follow-ups and summaries

The active subject is a temporary set of references, scope, corrections and expiry. It can outlive the four examples visible on a card. For “When did I first see it?”, the engine revalidates the same subject and finds the earliest accepted observation. The first *literal mention* may occur later. A new session, revocation, expiry, ambiguous topic or change in scope can invalidate the subject.

The **Why?** controls let you Include, Exclude or Undo a membership decision. The current total changes. The original saved activity stays intact. Excluding a record from a provider review has a separate meaning. It changes what may be sent.

For a day, `Day` sweeps permitted intervals, prevents duplicate totals and presents leading groups and remaining activity. Group selection and semantic coverage have their own limits. For an interruption, look for a detour between relevant visits in a compatible segment. A detour provides chronology. It does not establish that the user lost focus.

## 08 · Optional AI reasoning and consent

**Retrieval chooses evidence. Reasoning explains evidence.** In your preferred setup, BGE runs locally for English similarity. NVIDIA can explain eligible results after review. Keywords plus local calculations can answer many questions without any chat model.

| Configuration | Effect |
|---|---|
| Keywords + reasoning off | Lightest path for recent place, exact topics, timing and summaries. |
| BGE + reasoning off | Adds local semantic comparisons. No remote chat request. |
| BGE + local Ollama | Local retrieval and optional reviewed model explanation. The Ollama runtime has its own model memory costs. |
| BGE + NVIDIA direct or OpenRouter | Local retrieval followed by an optional separately approved remote explanation. |

`companion/hybrid.py` and `doodle_hybrid/engine.py` maintain separate local and provider-eligible evidence. A hosted provider can receive fewer labels than the local answer uses. The current hybrid review supports up to four projected records. It requires individual field eligibility and reviewed sharing. Hosted summaries have an additional switch.

The following is an illustrative inner message. The complete request shown before sending also includes its model, instructions and generation settings.

```json
{
  "question": "What connects these activities?",
  "observations": [
    {"id": "e1", "label": "Photography exposure tutorial"},
    {"id": "e2", "label": "Camera lens comparison"}
  ]
}
```

1. Doodle prepares the candidate request. Local results remain available.
2. Review shows the destination, selected model, exact body and eligible records. The question itself may contain private information. Examine it too.
3. **Send once** consumes a short-lived ticket, valid for at most 90 seconds on this path. Exclusion, edits, expiry or changes of authority invalidate the old request. Current access is checked again.
4. `companion/hybrid_worker.py` handles provider work. The repository includes a NVIDIA Nemotron default for this path. The active saved profile determines the real selection. Key storage is separate from the activity database.
5. `doodle_hybrid/topics.py` checks response structure, cited aliases and evidence support. A response can be rejected or abstain. Local facts remain available. Evidence validation reduces unsupported output but cannot guarantee a true interpretation.

The main Ask and AI summary experience uses local-first retrieval. A separate fictional test checks connectivity. The older History-page Ollama topic preview has its own local-only flow. Read the action and method being used before drawing conclusions from an older report.

**Engineering trade-off.** Local BGE saves remote embedding traffic but needs a temporary worker. The repository’s 5.8.5 report measured 448 ms median initial query, 11.5 ms follow-up, 131.65 MiB peak child memory and about 38 MiB staged service memory. These came from controlled runs, not your current desktop. A model’s download size, idle service memory and peak inference memory measure different things.


## 09 · Phase 6 — Decide when to offer help

**Proposed next build.** Version 21 already has check-ins, group suggestions and a cosmetic welcome reaction. The proposed Phase 6 feature adds a stricter decision about when the same confirmed work item returns. A welcome animation alone does not prove that decision happened.

| Stage | Question | Proposed implementation |
|---|---|---|
| 6.1 · Context state | Where is the user relative to the confirmed object? | Pure Python state machine in a proposed `companion/proactive.py`. Use accepted events and an injectable monotonic clock. |
| 6.2 · Continuity | Did a meaningful eligible departure and return actually happen? | Integrate with the existing service and Shell signals. Test silently with aggregate reason counts in RAM. |
| 6.3 · Return help | Is it appropriate to surface a cue now? | Recheck focus and permissions, reserve a shared prompt slot and show a small stationary dot. |
| 6.4–6.8 · Later | What should expand after a useful return is demonstrated? | Optional away check-ins, explicit user preferences, expressive feedback, deliberate Ask integration and sustained evaluation. |

### What the state machine remembers

An **anchor** means the one marked or explicitly linked work item you want to recognize. The proposed state stores references to the confirmed object, current session and focus key, active time away, return deadline and a single pending cue. Keep sensitive text in the already authorized source. Read it again only during an approved Review.

```mermaid
stateDiagram-v2
  [*] --> Observing
  Observing --> AtAnchor: Confirmed object
  AtAnchor --> Related: Explicitly linked reference
  Related --> AtAnchor: Same work
  AtAnchor --> Away: Different permitted place
  Related --> Away: Different permitted place
  Away --> AtAnchor: Short return
  Away --> Returning: Same object after 600 active seconds
  Returning --> Offered: Stable 5 seconds and safe
  Returning --> Observing: Veto or change
  Offered --> AtAnchor: Review or close
  Away --> Observing: Hard gap
```

A related reference does not count as an unrelated departure. An ordinary window switch closes the last interval and excludes the transition. A sensitive gap, lock, sleep or lost permission clears pending continuity. A new return must use the current session and current permissions. The five-second deadline is checked after the identity is confirmed. It is separate from the earlier 450 ms observation debounce.

### A complete example

1. You mark the Community poster tab and save “Check the date before exporting.”
2. You move to a different approved task and accumulate ten active minutes there. No reminder appears while away.
3. You return to the original verified tab. A new visit ID is fine. A matching title in another window is insufficient.
4. The selection remains stable for five seconds. The service verifies eligibility. The Shell independently checks current focus, DND, fullscreen, lock, current UI and mute.
5. In **Off**, nothing extra runs. In **Test quietly**, an aggregate counter can record a hypothetical offer. In **Show a quiet reminder**, the character can display a dot.
6. You deliberately open it and choose Review, Later or Dismiss. Review retrieves the currently permitted marker and note. Later snoozes for 30 minutes and still requires a new valid return. Dismiss closes this return.

<!--lab:return-->

**Proposed limits.** One shared automatic prompt per 30 minutes, at most three per observation session and one per return. Reserve the slot, check the live Shell state, then count only a displayed prompt. If the Shell rejects it, release the reservation. An explicit question remains available independently of this budget.

Recognized browsers are app-only in v21. Many document editors expose a title without a durable selection identifier. Those are important limits on automatic reminders. The safe fallback is manual recall. Keep all models off the automatic decision path. The user can ask for deeper interpretation afterward.

## 10 · Practice on the real code

### Reading order for a week

| Session | Open these files in order | Exercise |
|---|---|---|
| 1 · State | `companion/demo.py` → `companion/core.py` → `companion/timeline.py` | Draw the three-place table after each event. Explain what survives a switch. |
| 2 · Desktop | `gnome/extension.js` → `gnome/observer.js` → `companion/service.py` → `companion/events.py` | Trace one switch from invalidation to accepted view. Identify the protections against a late reply. |
| 3 · Presentation | `gnome/character/player.js` → `sprites.js` → `conversation.js` → `gnome/panel.js` | Work out the selected sprite cell at 750 ms and follow a button back to Python. |
| 4 · Memory | `companion/history.py` → `doodle_memory/tracker.py` → `worker.py` → `store.py` | Explain why an idle interval can remain visible without increasing foreground time. |
| 5 · Evidence | `companion/accessibility.py` → `companion/sources.py` → `companion/activities.py` | Compare an approved tab, a folder save and a background song. Identify which affects foreground time. |
| 6 · Intelligence | `companion/answers.py` → `companion/hybrid.py` → `doodle_hybrid/discovery.py` → `companion/intelligence.py` | Predict which records will be counted before asking a provider. Check the actual inclusion reasons. |
| 7 · Model and policy | `companion/bge_worker.py` → `doodle_hybrid/engine.py` → `doodle_hybrid/topics.py` → Phase 6 proposal | Separate similarity, evidence support and safe display. Write the 599-second negative test before implementing reminders. |

### Run the offline examples

These commands assume the project is at `~/Programs/Doodle`. Use your checkout path if different. They use synthetic data. The first demo illustrates the legacy recall engine. The reboot demo uses disposable history.

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -B -m companion.demo
/usr/bin/python3 -B -m doodle_memory reboot-demo
/usr/bin/python3 -B -m unittest tests.test_core tests.test_timeline tests.test_activities tests.test_accessibility tests.test_answers tests.test_subjects tests.test_short_groups
```

When preparing this guide, both demos ran and these **91 selected tests passed** on the extracted v21 source. This was an isolated subset. It did not exercise a live GNOME session, the real BGE runtime, a hosted model or an implemented Phase 6.

### Read a real planner decision

```bash
/usr/bin/python3 -B - <<'PY'
from companion.answers import plan
from doodle_hybrid.engine import fuse

for q in ['How long did I spend on photography?',
          'When did I first see it?',
          'Which activities might be related?']:
    p = plan(q, 'search', {'englishVersion': 1})
    print(q, p.intent, sorted(p.topic), p.referent)
print('Fused order', fuse(['A', 'B'], ['B', 'C', 'A']))
PY
```

Expect `duration` with photography, `when` with a referent, `relationship` without a named topic and the fused order B, A, C. The planner identifies that “it” needs a subject. The previous conversation supplies that subject later.

### Reproduce the duration experiment

```bash
/usr/bin/python3 -B - <<'PY'
from types import SimpleNamespace as Row
from companion.intelligence import Subject, measure

visits = [('A', 0, 120), ('B', 90, 180), ('C', 200, 240)]
rows = [Row(ref=k, at=a, seconds=b-a, label=k) for k, a, b in visits]
subject = Subject(reasons={'A':'direct', 'B':'linked', 'C':'possible'},
                  seeds={'A'}, possible={'C'})
for include in (False, True):
    if include:
        subject.possible.clear()
    _, stats = measure(rows, [(100, 110)], subject, saved=True)
    print(include, stats['seconds'], stats['possible'])
PY
```

Expected output is `False 170 40` and `True 210 0`. This small exercise isolates accounting from embedding accuracy. The real app validates edits before updating the active subject.

### Choose the right test for the claim

| Claim | Best evidence | What a pass leaves open |
|---|---|---|
| The reducer behaves correctly | Unit tests with a fake clock | Actual focus signals and accessibility support |
| The bus contract works | `bash test.sh --bus`, on a private bus | Installed session availability |
| The UI responds correctly | `bash test.sh --settings` and `bash test.sh --shell` in supported test environments | Real multi-monitor, input, lock and suspend behavior |
| The local model is ready | `/usr/bin/python3 -B -m tools.check_bge --synthetic` with an existing local model | Quality of related-visit selection |
| Grouping is useful | `/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic` plus manually labeled, previously unseen scenarios | Real-world generalization and privacy |
| A reminder helps | A separately approved, real return test and voluntary user feedback | Whether different users want the same timing |

The bundled v21 report achieved 9/9 default discovery groups and 14/18 exact short-title answers in its controlled suite. A separate negative test incorrectly linked seating charts, a day planner and tide charts. These can all be true. Test positive matches, false inclusions, missed seconds and appropriate abstentions separately.

### Debug upstream first

| Symptom | First place to inspect |
|---|---|
| Character visible, service unavailable | Compare extension state, systemd service state and D-Bus ownership. |
| App visible, no visit | Check active mode, permissions, effective privacy ceiling, debounce and accepted observation counts. |
| Live visit present, history empty | Check separate saved grants, history switch, confirmed pulses and writer status. |
| Wrong answer time | Inspect accepted visit IDs before checking overlap and idle subtraction. |
| BGE ready, generic answer | Inspect actual retrieval backend, candidate coverage and possible matches. |
| NVIDIA configured, no review | Check whether the question needed reasoning, eligible projected titles, sharing options and ticket state. |
| Same name, no Phase 6 cue | In a future implementation, check strong identity, active departure time, stable return and suppression reason. |

### Further reading

- [GNOME extension anatomy](https://gjs.guide/extensions/overview/anatomy.html) for Shell lifecycle and integration.
- [D-Bus tutorial](https://dbus.freedesktop.org/doc/dbus-tutorial.html) for service names, methods and signals.
- [AT-SPI library](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/) and [MPRIS specification](https://specifications.freedesktop.org/mpris/latest/) for the two optional desktop interfaces.
- [Appropriate uses of SQLite](https://www.sqlite.org/whentouse.html) for local embedded storage.
- [BGE Small English v1.5 model card](https://huggingface.co/BAAI/bge-small-en-v1.5) and [ONNX Runtime threading](https://onnxruntime.ai/docs/performance/tune-performance/threading.html) for model behavior and CPU trade-offs.

**Repository references.** Read `README.md`, `docs/architecture.md`, `docs/bge-setup.md`, `docs/verification.md` and `docs/reports/phase-5-8-5.md` alongside the current code. The existing `Doodle-Phase-6-Codex-Context.md` is the separate implementation brief. Historical design notes may describe earlier behavior. For a disputed feature, trace the current action from the UI into the actual handler.

