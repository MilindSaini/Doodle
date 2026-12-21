# Doodle Phase 5.8 | English activity search and grounded answers

**A self-contained implementation brief for Codex in the current Doodle repository**

## Start here

**Milind** — Save this file in `~/Programs/Doodle` or attach it to the Codex chat opened in that repository. Paste the following instruction.

> Read Doodle-Phase-5.8-English-Codex-Context.md completely, inspect the current checkout, then implement the Phase 5.8 English-only repair end to end. Work through the code, integration, packaging, tests and documentation. Preserve my existing changes. Use fictional data and isolated tests. I will handle downloads and any desktop update. If the real model is absent, complete all independent work and tell me exactly which verification remains. Follow the acceptance checks in this file.

**Downloads** — Section 12 contains a user-run setup and a local smoke test. They can run before the code changes. No additional server, browser extension, GPU, hosted account or NVIDIA key is needed for local search. An existing MiniLM installation may stay in place.

**Codex** — Treat this document as a request to implement the repair in the target repository. The architecture and tests below define behavior. Adapt filenames and types to the current code. Reuse working features, preserve unrelated edits and keep changes reviewable. Do not end with a design proposal if repository edits and isolated tests are available.

## 1. Product contract and boundaries

Doodle is a single desktop companion for general users on Ubuntu GNOME Wayland. It records permitted foreground evidence, answers questions, explains connections and suggests a place to resume. It never acts on a user's applications. Retain the animated GJS character, GTK Settings, Python service, D-Bus identity, seven-day SQLite history, work marker, goals, corrections and pause controls.

- **English only in Phase 5.8.** Parse English questions and follow-ups, generate English answers, and use English examples, instructions and new evaluation cases. Use an English-only route for this feature. Bypass legacy non-English rewrites in this route. Keep the existing legacy helpers available to other callers. Do not add translation, multilingual models or alternate language routes. Preserve user data. Preserve Unicode in titles, names, accents and file names. Skip automatic language detection based on script. When a request cannot be understood, ask for a short English rephrase.
- **One local answer first.** Every permitted factual question can return a result or an honest limitation without a hosted LLM. Hosted interpretation is optional. The user can inspect and correct the evidence.
- **Keep Phase 5 scope.** No new collection channels, screenshots, keystrokes, clipboard reads, document bodies, browser extensions, autonomous actions, cloud indexing or background model downloads. No per-application relevance weights or built-in maps of topics to activities.
- **Safe implementation environment.** Use the source checkout, temporary data directories, fictional titles, mocks and isolated test buses. Do not start personal observation, read real history, access secrets, send hosted requests, install the application, restart desktop services, run sudo, alter real GSettings or download packages or weights. The owner runs Section 12 and any installed-desktop checks. If BGE is already prepared, the documented synthetic-only test may use its local files without network access.
- **No invented passes.** Separate deterministic unit tests, real BGE on fictional data, real MiniLM comparisons, live desktop observations and an explicitly approved hosted request in every report.

## 2. Reproduce the failures before changing the algorithm

The latest user report says the Snap Ollama instance is local-only and MiniLM readiness succeeded. Leave that configuration alone. The reported problems concern visit selection, broad grouping and the quality of the answer. Earlier privacy and hosted-response failures still need regression tests.

| Reported observation | Engineering consequence |
|---|---|
| Photography returned 194 of 376 seconds. All five visits together totalled 436 seconds. | The two omitted visits explain exactly 182 seconds. Trace retrieval, membership and presentation separately. |
| Bread preparation returned 135 of 270 seconds. | Verify indirect members can contribute to duration. |
| Laptop research returned 360 seconds and detected two interruptions. | Preserve both passing results. |
| Two broad prompts across nine unfamiliar subjects led to 18 clarifications. | Implement discovery without relying on question keywords. Measure paraphrase agreement by subject. |
| Follow-ups worked in the latest controlled run. | Preserve the resolved evidence through first-seen, duration, correction and resumption requests. |
| Earlier private Chrome titles reached saved history. | Treat unverified private-window protection as a release blocker. Prove capture safety independently of model quality. |
| A relevant NVIDIA explanation was rejected because of a plural noun. | Separate factual verification from acceptable variation in English phrasing. Keep the review boundary intact. |

Start by reading `AGENTS.md` if present, `git status --short`, README, the current architecture and reports, `test.sh` and `manage.py`. Locate the latest subject resolver and its tests. Run the baseline offline suite after checking isolation. Record the local commit, uncommitted changes, baseline counts and skips.

The reference tree used to prepare this brief predates the reported 302-test repair. It showed a 100-row local bound, a 12-title embedding shortlist, an early 0.45 semantic filter and four display hits. A later diagnostic described a separate 0.75 inferred-membership gate. Verify those values and their actual meanings. Do not assume they are all present in the current checkout.

For each synthetic visit trace the eligibility decision, initial pool, lexical rank, embedding coverage, query similarity, nearest titles, group support, veto, final membership, counted seconds and visible answer. Identify the first stage that loses each expected visit. Production diagnostics use counts, timings and reason codes only.

## 3. Architecture and ownership

```mermaid
flowchart TD
    Q["English question"] --> P["Intent, subject and time"]
    M["Session memory"] --> P
    P --> S["Check permissions and scope"]
    H["SQLite and live visits"] --> S
    S --> R{"Question type"}
    R -->|Chronology| T["Timeline lookup"]
    R -->|Named topic| X["Phrase search and BM25"]
    R -->|Named topic| V["Local BGE batch"]
    R -->|Broad discovery| V
    R -->|Resolved follow-up| U["Revalidate selected visits"]
    X --> F["Fuse named rankings"]
    V -->|Query scores| F
    V -->|Title similarities| C["Compare and cluster titles"]
    F --> G["Resolve membership"]
    C --> G
    U --> G
    G --> A["Calculate local facts"]
    T --> A
    A --> B["Answer in the bubble"]
    A --> M
    S --> D["Independent sharing permissions"]
    D --> E["Exact review and one-time approval"]
    E --> N["Optional hosted explanation"]
    N --> W["Validate against reviewed evidence"]
    W --> B
```

The hosted branch runs only on an explicit request for explanation. It reconstructs its evidence from individually shareable inputs. Local results, rejected provider responses and expired previews never start outbound requests. If BGE is unavailable, the lexical and timeline paths remain usable, including lexical group discovery where supported.

| Existing area to inspect | Required integration |
|---|---|
| `gnome/observer.js`, `gnome/extension.js`, `companion/accessibility.py`, `companion/sources.py` | Guard every title, selected label, alternate metadata source and stale callback before capture. |
| `companion/answers.py` | English intent and time parsing, literal versus related lookup, factual wording. |
| `companion/hybrid.py`, `companion/activities.py`, current subject resolver | One orchestrator for search, group resolution, corrections, memory and preview eligibility. |
| `doodle_memory/store.py`, `doodle_memory/worker.py`, `companion/history.py` | Stream eligible spans, protect retention and deletion, aggregate intervals using one source of truth. |
| `doodle_hybrid/engine.py` and `doodle_hybrid/topics.py` | Extend existing lexical search, weighted RRF, matching and validation. Separate ranking, membership and display limits. |
| `companion/worker.py`, `companion/hybrid_worker.py` | Keep the current cancellable worker contract. Add a dedicated BGE entry point such as `companion/bge_worker.py` using the optional interpreter. |
| `companion/summaries.py`, `companion/providers.py`, `companion/inference.py` | Trace both Summary and Ask paths. Reuse the same grounded answer pipeline. Keep demos explicitly fictional. |
| `companion/settings.py`, `companion/service.py`, `gnome/schemas/` | Backend choice, migration, readiness, cache invalidation and service lifecycle. |
| `gnome/character/conversation.js`, `gnome/character/bubble.js`, `gnome/panel.js` | Answer first, secondary suggestions, Why, review, keyboard controls and stale-reply prevention. |
| `manage.py`, current manifest, tests, docs | Include every new runtime module and schema. Verify an isolated installed layout in addition to source-tree tests. |

Prefer a few cohesive modules over a parallel package tree. The following internal records are a shared vocabulary. Reuse equivalent existing dataclasses. Keep the wire contract backward compatible and version any new fields.

| Record | Minimum fields |
|---|---|
| QueryPlan | intent, original English question, optional topic, literal terms, exclusions, local time range, selected references, prior group reference |
| Visit | opaque ID, session, permitted display label, normalized matching text, allowed uses, clipped intervals, source kind, revision |
| RankedCandidate | ID, lexical rank, semantic rank, query cosine or missing, selection reason, embedding coverage |
| GroupDecision | stable session ID for the group, accepted IDs, possible IDs, rejected reasons, explicit corrections, scope and evidence revision |
| LocalFacts | interval union, earliest and latest eligible visits, ordered evidence, coverage counts, uncertainty, remaining time |
| Answer | direct English answer, optional interpretation, evidence references, suggestion, retrieval and reasoning sources, fallback reason |

### End-to-end example for implementation

For the fictional spans in Section 10, ask “What was I researching about photography?” and then “How long did I spend on it?”. With the four intended visits confirmed, the second turn should reuse the same group. The following synthetic test oracle defines the internal result that the UI must reflect. Never pass this internal object verbatim to a hosted provider.

```json
{
  "intent": "duration",
  "topic": "photography",
  "resolution": "prior_group",
  "accepted_ids": ["v1", "v2", "v3", "v4"],
  "possible_ids": [],
  "excluded_ids": ["v5"],
  "foreground_seconds": 376,
  "first_related_local": "09:00",
  "first_literal_local": "09:02",
  "latest_related_id": "v4",
  "provider_required": false
}
```

IDs v1 through v5 follow chronological order in Section 10. They exist only in this fixture. A follow-up should incur zero new embedding or hosted calls when the scope, permissions, corrections and evidence are unchanged. For the uncertain variant with v1 and v3 still possible, show 194 seconds and a possible additional 182 seconds. The two variants exercise independent membership and presentation decisions.

## 4. Privacy and data selection come first

1. Apply pause, lock, revocation, ignores and private-window rules at the observer before reading identifying fields. Ignore and explicit denial always override temporary All Apps access. App-only mode must never read window titles or accessibility labels.
2. An ordinary title cannot prove that a browser window is public. If no trustworthy privacy signal exists on the current GNOME/browser combination, suppress title and selected-tab capture for that source and explain the app-only limitation. For confirmed private activity emit an anonymous gap. Never rely on English title markers alone. Cover accessibility events, media labels and other indirect paths that could reintroduce suppressed data. Do not infer an association across a gap.
3. Recheck current permissions and expiry before lexical indexing, embedding, showing, remembering or projecting for a provider. Do not silently reuse previously recorded browser titles of uncertain provenance. Quarantine them from retrieval and sharing where necessary. Give the owner the existing deletion controls without automatically deleting their history.
4. Filter in the history or service layer before sending an eligible batch to any ranker. Maintain distinct observation, saved-history, local-model and hosted-sharing permissions. Hosted off must produce the same local result as hosted on.
5. Store history in the existing private location. Preserve the seven-day maximum age even across restart. Clear affected derived state, pending reviews and caches after forget, expiry or permission changes. A pause that keeps saved history must stop collection and invalidate working state. Preserve the difference between local pause and confirmed deletion.
6. Use a generation ID and permission revision on every job. Cancel on a new query, pause, lock, clear, model switch or revocation. Discard delayed replies that no longer match the active state. Never return private data in diagnostics, logs or error messages.

## 5. English query planner

Split intent, subject and time before ranking. Use deterministic, tested English patterns for common questions. Preserve quoted phrases, technical names, negatives and meaningful qualifiers. Normalize whitespace and case only in the matching copy. Strip verified application suffixes without removing meaningful text such as “Chrome extension development”. Keep the original string for display and review.

| Example | Route |
|---|---|
| What was my latest activity? | Latest eligible foreground visit by timestamp. Skip BGE. |
| What happened before football highlights? | Find the referenced occurrence, then its chronological predecessor. Respect privacy gaps and ask about repeated targets when needed. |
| What was I researching about photography? | Named topic search using the phrase “photography”. |
| Which activities might be related? / What connects these activities? | Broad discovery when no specific selection exists. No residual query term such as “be”. |
| Are these two related? | Compare the two selected visits directly. Ask which two if none can be resolved. |
| When did I first see it? | Earliest eligible member of the previously selected group, with scope shown. |
| When did the word “photography” first appear? | First literal occurrence. Keep it distinct from earliest inferred member. |
| How long did I spend on it? | Reuse the same permitted group and calculate foreground time. |
| Which apps did I use for that? | Group accepted visits by permitted app identity. |
| What interrupted my research? | Identify other eligible visits between leaving and returning to the resolved subject. Gaps stay unknown. |
| What should I continue? | Prefer an explicit work marker or active goal. Otherwise suggest a coherent interrupted group with a reason. |
| Summarize my day / What was I doing earlier? | Group permitted visits within the intended window and present the main activities. |

Use the existing scope or visible date selector when supplied. Resolve today and yesterday using the system's local calendar, including clock changes. If there is no scope for a topical search, use the selected session or permitted history and state which. Resolve follow-ups before dropping pronouns. A new explicit subject overrides an old one. Ask for clarification only when ambiguity materially changes the answer.

## 6. Local BGE integration

### Backend selection

Expose **Keywords**, **BGE Small English (local)** and the existing **MiniLM (Ollama)** in Settings → AI Models → Activity questions. Prefer BGE for the new English path after readiness and evaluation. Preserve the user's explicit choice. Migrate the existing `hybrid-minilm` preference without enabling a different model or external sharing silently. An unset installation can stay on keywords until the user selects BGE. Keep the chat provider selector independent.

**Check local readiness** must exercise the selected runtime with fictional strings. For BGE verify the model revision, checksum, tokenizer, CPU provider, dimensions and finite output. Show the actual backend used for each answer. A missing model or worker failure returns local lexical results with a precise remedy. Never silently swap to another model, download a file or contact a provider.

### Process model and resource budget

The reference service starts with `/usr/bin/python3 -Bs -m companion.service`. Its worker launcher uses `sys.executable`. Changing the Python interpreter for the whole service can break system GI bindings. Keep the service and current provider workers on their existing interpreter.

- Run BGE as a separate cancellable subprocess launched from the service with an allowlisted, absolute interpreter at `$ROOT/venv/bin/python` and an absolute installed worker file. Define `ROOT` exactly as in Section 12. Suggested argv is `[python, "-I", "-B", absolute_worker_file]`. Make this entry point standalone because isolated mode omits the script directory from normal imports. Never accept an executable, module or model path from D-Bus or a window title.
- Use the existing private pipe pattern, no shell interpolation, no credentials and no desktop or network access in the embedding worker. Pass only filtered text via stdin. Keep filenames and prompts out of argv. Set the required local environment explicitly. Prevent orphaned children after cancellation.
- Check actual transport limits. In the reference tree the parent rejects a result line over 16,384 bytes. Never send full vector arrays or unbounded matrices through that pipe or D-Bus. For up to 32 distinct labels, return ordered query scores and the 496 upper-triangle pair scores at most, using compact bounded precision and batch-local ordinal IDs. Validate count, ordering, revision and bounds. Keep the similarity matrix inside the worker if the resolver runs there. Only small result objects reach GJS.
- Start with one query worker at a time, one CPU thread, sequential execution, spinning disabled and a 16-title batch. Test 32 when profiling allows. Use a hard cancellation deadline and degrade to lexical on failure. Operate on demand. No polling or idle background embedding.
- Cache duplicate vectors within a job. Add an optional short-lived worker cache only after measuring repeated startup cost. Cap at 500 normalized float32 vectors and ten minutes, scoped by model digest, tokenizer, preprocessing, text and permission revision. Purge affected entries when permissions, retention or history change. Release the process when idle. Do not persist vectors in this phase.

### Model contract

Use `BAAI/bge-small-en-v1.5` through the pinned Xenova INT8 ONNX conversion and matching `tokenizer.json`. The weight file is about 33.8 MB. Record actual memory separately. Load with Hugging Face Tokenizers and ONNX Runtime's CPU provider. Inspect graph inputs and outputs at runtime.

1. Tokenize with the matching special tokens and attention mask. Use consistent padding and truncation within the model's 512-token maximum. For short titles start with a 128-token cap and track truncation. Feed only declared graph inputs, including token type IDs if requested.
2. For token output `[batch, tokens, 384]` select the first token of the last hidden state. For verified sentence output `[batch, 384]` use it directly. Reject unknown or ambiguous outputs. Normalize each vector to unit length. Reject empty, malformed, non-finite or zero-norm results.
3. For short topics and titles start with plain text. Compare the extracted topic against the full question. Evaluate a retrieval instruction on the query side only if useful. Never prepend query instructions to stored titles or either side of a title-pair comparison.
4. Reuse the same title embeddings for normalized dot products. With matrix `X` and topic vector `q`, compute `X @ q` for the named query and `X @ X.T` for title relationships. Omit the topic vector for discovery. Mask the diagonal and duplicate self-evidence.
5. Keep MiniLM and BGE spaces, caches and thresholds separate even when vector dimensions match. Calibrate on the exact INT8 export. Treat a missing vector as unscored.


## 7. Retrieval, relationships and confidence

### 7.1 Build candidates before deciding membership

- Stream the full permitted range for time accounting. Keep stable span IDs and deduplicate live versus saved observations. Group identical normalized texts for embedding efficiency only. A repeated title is not proof that two visits belong to one task.
- Retain the existing sparse TF-IDF ranker as a fallback and benchmark baseline. Implement SQLite FTS5 with phrase search and BM25 in an isolated `:memory:` database using only permitted rows for the scoped query. Do not create a second persistent history. Feature-detect FTS5, bind parameters, quote user terms as data, bound query complexity and handle punctuation safely. Sort by `bm25(...) ASC` with stable tie-breaking. Compare construction cost and quality against TF-IDF before making FTS5 the default.
- For small windows embed all distinct eligible labels. For larger windows use bounded batches with diverse candidates from lexical matches, confirmed goals, different time blocks, revisits, longer foreground intervals and eligible neighbors. Reserve capacity for labels without shared words. Report the number of eligible, scored and unscored titles. The model cannot rescue a candidate it never receives.
- For named questions fuse independent lexical and semantic lists with the existing Reciprocal Rank Fusion implementation. Use `sum(weight / (k + rank))` with one-based ranks and zero contribution from absent lists. Compare existing weights with equal weights on the same validation queries. Keep exact matches available. Do not apply the old cosine veto upstream. Use recency only for a relevant intent or a tie-break. Time alone never establishes relatedness.
- Separate the full candidate set, accepted group members, four visible examples and independently authorized provider evidence. Neither a four-item display nor a provider token budget may reduce the computed duration.

### 7.2 Decide membership

Construct a frozen core from explicit user confirmations, strong distinctive phrase matches and relevant markers. Generic shared words, application identity and visit order are insufficient. If no strong core exists, compare the query to coherent groups discovered from titles. Avoid recursive expansion through weak links.

| Signal | How to use it |
|---|---|
| Query relevance | Use topic cosine, independent lexical evidence and relative rank. Rank only generates candidates. |
| Support from other titles | Compare each candidate to the strongest one or two distinct core titles. Exclude itself and duplicate text. |
| Group fit | Optionally compare to a normalized leave-one-out group centroid. Avoid double-counting strongly correlated features. |
| Competing explanation | Compare best group support with the next plausible group. A small margin warrants caution. Missing support is unknown. |
| Continuity | Use repeated return, nearby time or a user goal as weak corroboration. |
| Restrictions | Reject withdrawn permission, expired rows, an explicit exclusion or a conflicting user separation. |

Start with deterministic, explainable decisions. A permission veto always wins. A user-confirmed link or unambiguous distinctive phrase can be accepted directly. Infer additional members only when validation supports the combination of query relevance, independent group evidence and sufficient separation from competing subjects. With a single weak anchor, mark the candidate possible. Keep inconclusive evidence out of totals.

**Accepted** visits contribute to the answer. **Possible** visits appear separately with a reason, proposed time change and Include control. **Unrelated** visits stay out. Exclude and Undo affect the intended group and visit only. Never present raw cosine as a percentage of certainty. Do not carry over MiniLM cutoffs or adopt a threshold that happens to solve a five-title example.

### 7.3 Discover groups when the question names no topic

Use title-to-title similarity directly. Start with distinct titles or confirmed groups. Benchmark average-linkage agglomerative clustering where the distance is `1 - cosine`. At each step consider the pair with the highest mean similarity across groups, reject forbidden merges, and stop at a separately calibrated merge boundary. Check that each member has support inside the proposed group. A single bridge between A and B and between B and C cannot justify joining unrelated A and C automatically.

Use a bounded implementation in the worker, with SciPy as an optional offline reference. For a long day cluster local windows first. Re-embed a small, balanced set of representative titles together to compare across windows. Never construct an unbounded all-day similarity matrix. Never merge across a private gap by timing alone. Leave isolated visits ungrouped.

Rank groups by the question's needs, explicit goal, returns, foreground time and recency. Label them using representative titles or supported phrases. Give a short list of groups for a list question. If only the theme is uncertain, describe the actual titles together and invite correction. A broad question should not force a choice of one group. If the user selected exactly two observations, answer the pair directly.

## 8. One factual engine and one conversation state

- Resolve the group once. Use that same accepted ID set for what, when, duration, apps, interruption, follow-up and resume answers. A new named topic or date range creates a new decision. A corrected group updates all dependent answers immediately.
- Compute foreground time from the union of eligible, clipped half-open intervals `[start, end)`. Subtract known idle, lock, suspension, unknown and private intervals. Do not round individual spans before summing. Prevent overlap between live and persisted copies. A ten-minute continuously active title may count without title changes. Never fill shutdown time or infer screen attention from a background media stream.
- For possible additions calculate `duration(accepted ∪ possible) − duration(accepted)`. The main total includes accepted members only. For daily totals reconcile attributed groups plus remaining eligible time to the unique foreground union. If multiple topics share a visit, allocate it once in the day overview. Explain overlapping topics in individual answers.
- Distinguish first related visit from first literal mention. Show the local date and time, including day changes. Use “first observed in the available history” when older history may have expired. Avoid claiming the person read, watched, purchased, authored or completed something from a title alone.
- Retain the current subject, scope, visit references, correction revision and expiry in RAM for at most ten minutes and never past any contributing record's expiry. Reauthorize on every follow-up. If a single group contains several visits, “it” can refer to the group. If two distinct groups genuinely fit, ask a short question with choices. Clear the active conversation on lock, private gap, pause, clear, restart or relevant permission change. Do not persist a transcript.
- Build daily summaries from all permitted intervals, then group totals, representative titles and remaining time. Disclose partial semantic coverage separately. Never equate the number of visits examined with the number embedded.

## 9. Answer quality, hosted review and the animated interface

### Local answer

Compose a direct English answer first. Put the duration or timestamp in the first visible line, even with brief answers enabled. Follow with one useful evidence-based sentence and an optional next step. Keep details expandable. Example when membership is uncertain:

> I recorded 3 min 14 sec under photography. Two camera visits could add 3 min 2 sec. Include them?

After confirmation or independently justified acceptance:

> I recorded 6 min 16 sec across four photography-related visits. Your last one was the equipment budget.

Do not hardcode these strings as topic templates. Adapt the response to the evidence. If a keyword fallback or missing history prevents a complete answer, state the limitation and give the useful portion. A question about time should never end with only “Review available”.

### Optional reviewed explanation

1. Reuse existing NVIDIA, OpenRouter and local Ollama provider adapters, credential storage, model selection and cost controls. Keep any demo distinct from real summaries. Test that changing permitted data changes the actual summary input. Preserve existing restrictions on what history may be shared.
2. Build a separate evidence projection from individually eligible and currently authorized rows. Recompute its selection, labels and aggregates without hidden local-only rows. Never send raw history, vectors, unauthorized totals, local group names, hidden goal text, previous messages or withheld titles. Show every outbound question and field in the exact review. If the provider is allowed only two rows, its explanation covers those two while the local answer can cover four.
3. Require explicit Send once after review. Bind the exact bytes to the endpoint, model, credential reference, scope, permission revision, exclusions and short-lived ticket. Expire within 90 seconds or sooner on record expiry. Recheck all conditions before dispatch. A changed exclusion creates a fresh preview. Reject replay, cancellation, stale sessions and double clicks. Never log a secret or request body.
4. Treat titles as untrusted text. Give the provider no tools or actions. Request concise English interpretations with supporting IDs and an optional suggestion. Keep the current bounded JSON schema or migrate it compatibly. The local engine owns exact dates, durations, app names and completion status.
5. Validate field types, sizes, control characters and evidence IDs. Require specific support for entities and factual claims. Permit grammatical changes, sensible plurals and cautious paraphrases. Preserve supported original wording. Avoid a global token allowlist that rejects a valid sentence for “topics”. Reject invented numbers, unrelated entities, unsupported actions, instructions copied from a title, forged IDs and unfounded conclusions. If evidence is insufficient, show the local result and a short reason. A valid JSON shape alone cannot establish semantic truth.
6. Never block the local result on a model catalogue lookup. Reuse any existing short-lived capability cache without caching approval or bypassing authorization. Record timings separately for lookup, generation and validation. A real NVIDIA test remains optional and explicitly owner-approved.

### GNOME integration

Keep the animated character's current theme, click behavior and accessible keyboard navigation. Show the answer before technical detail. Use Why for visits, reasons, coverage, actual retrieval model, reasoning provider, fallback cause and corrections. Render all generated text as plain text. Show a responsive cancel action, discard stale replies and avoid focus stealing. Verify the same answer via Ask Doodle, AI Summary where applicable, panel and Settings. Retain the familiar paused, unavailable and memory-cleared states.

## 10. Evaluation and acceptance

### 10.1 Build the regression fixtures

Use temporary SQLite storage and a fixed local clock. These are fictional fixtures. The scores in the first table were reported for MiniLM, never feed them to BGE as expected semantic scores.

| Start | Foreground | Title | Intended photography membership | Earlier MiniLM cosine |
|---|---:|---|---|---:|
| 09:00:00 | 51 s | Best mirrorless cameras for beginners | Yes | 0.345 |
| 09:02:00 | 75 s | Photography exposure tutorial | Yes | 0.602 |
| 09:04:00 | 131 s | Camera lens comparison | Yes | 0.452 |
| 09:06:11 | 119 s | Photography equipment budget | Yes | 0.493 |
| 09:08:10 | 60 s | Cricket highlights | No | 0.209 |

The intended full group is 376 seconds, the original two direct matches total 194, and the missing visits account for 182. All five visits total 436. The first related visit is 09:00 and the first literal mention is 09:02. Excluding the 131-second lens visit gives 245 seconds. Undo restores 376. The budget is the last observed place before cricket. Unobserved gaps never count.

| Additional case | Fictional sequence and assertions |
|---|---|
| Bread preparation | Kneading dough by hand 60 s, Bread baking for beginners 90 s, How to activate dry yeast 75 s, Bread baking ingredient list 45 s, Football highlights 60 s. Target 270 s for the topic and 330 s total. |
| Laptop research | Notebook processor comparison 120 s, Cricket highlights 60 s, Comparing gaming laptops 120 s, Restaurant menus 60 s, Laptop price comparison 120 s. Target 360 s plus two named interruptions. |
| Confusing terms | Add a security camera login page, an inflation report mentioning bread, or a laptop recycling notice. Measure extra seconds. Do not merge a title solely because a word is shared. |
| Privacy | Ordinary synthetic private title, browser in unknown state, revoked permission during inference, stale accessibility reply, All Apps plus explicit ignore. Check capture, pipes, storage, search, UI, logs and preview. |
| Grounded narration | With Solar energy basics and Solar panel installation cost, accept “The titles suggest an interest in solar energy topics.” Reject “You installed solar panels yesterday.” |
| Lifecycle | Worker timeout, invalid vector, missing model, corrupted checksum, missing FTS5, model switch, lock, paused session, expired evidence, service restart, deletion, stale result, duplicate send. |
| Interval arithmetic | Duplicate and overlapping spans, midnight, exact day limit, DST transition, interrupted active interval, reboot and idle. Ten genuinely active minutes count 600 seconds. |
| Long day | Use 420 eligible visits with repeat titles, relevant early and late visits, several topics and isolated rows. Assert exact reconciliation and honest coverage. |
| Local versus hosted | With the same local evidence, toggle hosted access and narrow provider grants. Compare accepted IDs, totals and answer chronology. Inspect the mock request for withheld data. |
| UI and packaging | Check long labels, brief mode, keyboard, Include, Exclude, Undo, focus, updated schema, fresh install, upgrade, uninstall and rollback in a disposable prefix. |

For broad discovery, reuse the original nine subject fixtures if present. Otherwise create fresh fictional cases for fitness, language study, gardening, event planning, music practice, travel planning, housing, graphic design and astronomy. Run both broad prompt variants per case, then mixed-topic and empty-history tests. Keep topic labels out of the clusterer. Count each pair of paraphrases as a consistency check on one subject. Label new scenarios separately from the previous 18 attempts.

### 10.2 Measure quality without overfitting

1. Add deterministic unit tests for policy, routing, math, invalid outputs, stale state and APIs. Add opt-in integration tests using the real pinned INT8 model on fictional histories. Mock vectors may verify logic only.
2. Start a pilot with at least 30 varied fictional sessions across 15 or more everyday topics. Separate development, validation and held-out sets by subject and session. Keep paraphrases and near duplicates together. Reserve fresh unseen subjects outside the named regression examples. Include negative-only and genuinely ambiguous sessions.
3. Compare the existing lexical baseline, FTS5 BM25, existing MiniLM when available, BGE alone, BGE with rank fusion, and finally group support with corrections. Keep time windows, eligibility and fixtures identical. Measure the full service path as well as raw model scores. Compare full-question and topic-only inputs.
4. Tune separate thresholds for named membership, title-pair merging and ambiguity. Try development score breakpoints, then choose on validation data with a penalty for unrelated seconds. Freeze settings before measuring held-out cases. Label configuration by model revision, tokenizer and normalization. Never select a threshold using the final test answers.
5. For each variant report eligible and embedded coverage, Recall@K before and after ranking, membership precision/recall/F1, discovery pairwise F1, false merges, missed and wrongly included seconds separately, follow-up accuracy, unnecessary clarification rate and no-match correctness. Include counts and examples by failure stage. Report automatic totals separately from totals obtained after user confirmation.
6. Report cold and warm p50/p95 timings, query count, batch size, idle CPU, peak service and worker RSS, and any optional Ollama cost separately. Use `unittest` and the existing harness first. Optional scikit-learn, SciPy and psutil belong in a development environment only.

**Proposed release gates.** All permission, deletion, clock arithmetic, cancellation and review invariants must pass. Preserve laptop and follow-up behavior. Verify exact totals with fixed confirmed membership. Score automatic inclusion independently. Improve held-out named recall and broad grouping F1 without increasing incorrectly included seconds. If the new backend misses that goal, keep BGE selectable for evaluation and retain the previous working default. Do not force membership to satisfy a fixture. Retain targets of under 1% idle backend CPU and under 80 MiB backend RSS. Measure the total cost including BGE before declaring it lightweight.

## 11. Implementation order and required outputs

1. Capture the baseline and add reproductions and safe reason codes. Confirm the current code paths and close privacy regressions first.
2. Add the BGE runtime adapter, local readiness check, synthetic smoke test, optional worker launcher, schema migration and installer coverage. Verify keyword fallback without optional packages.
3. Integrate English routing, FTS5 benchmarking, candidate coverage, rank fusion, relationships and broad discovery. Trace the real answer path through the current service.
4. Share selected membership across local time arithmetic, corrections, memory, recovery and summaries. Update the bubble and Settings. Connect the independently reviewed provider path and regression-test grounded wording.
5. Add evaluation and performance reports, schema and packaging tests, README setup, manual GNOME checklist and rollback instructions. Test both the checkout and a staged installation. Leave the user's actual installation unchanged.

Provide equivalent commands for the following proposed entry points. If a matching tool exists, extend it and document its actual name. The two new Python tools must be implemented or mapped to equivalent existing commands before the owner runs them.

```bash
cd ~/Programs/Doodle
bash test.sh
bash test.sh --bus
bash test.sh --shell
bash test.sh --settings
/usr/bin/python3 -B -m tools.check_bge --synthetic
/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic
/usr/bin/python3 -B -m tools.evaluate_english --backend keywords --synthetic
```

Inspect the current test runner before executing. Keep normal tests offline. Run the real BGE commands outside any test wrapper that replaces `XDG_DATA_HOME`, or explicitly pass the verified read-only model location into the isolated harness. Test data must still use temporary storage. The real MiniLM comparison must be a separate owner-run opt-in with the existing local-only guard.

Return a complete changed-file list, baseline versus final metrics, every test command, skips and blockers, any unverified desktop or model work, optional download instructions, and how to return to the previous backend. Update the installed runtime file list and version handling without rewriting old migration manifests. Do not claim the installed extension changed.


## 12. Owner-run downloads and local checks

**Milind runs this section manually.** Codex should not execute it as part of normal implementation. You can start coding before downloading anything. These blocks prepare optional model assets and an isolated Python environment. They do not update Doodle, change the GNOME service or enable observation.

### 12.1 What you need

| Item | Purpose |
|---|---|
| Ubuntu system Python with `venv`, `curl` and `sha256sum` | Create a user-owned environment and fetch the pinned public files. If venv creation reports a missing Ubuntu package, install the matching `python3-venv` package first. |
| `numpy`, `onnxruntime`, `tokenizers` | CPU inference and local tokenization in the optional worker environment. No full PyTorch or Transformers installation is required for this path. |
| `onnx/model_int8.onnx` and `tokenizer.json` | The English model weights and tokenizer from one fixed conversion revision. The 33.8 MB figure covers the model file alone. Python wheels, the environment and runtime memory add to it. |

The setup uses the Xenova ONNX conversion of BAAI's model. It pins the conversion revision and checks the published model SHA-256. The tokenizer is fetched from the same revision and its local checksum is recorded for later integrity checks. Treat the tokenizer checksum as a record of the first download. Independent verification of that file remains a distribution task. The initial pip install resolves compatible binary wheels on your machine. Record the tested versions and produce a reproducible dependency lock for distribution after validation.

### 12.2 Optional one-time download

Run this entire block in Bash. It uses a dedicated private directory and refuses to overwrite an existing model directory. If the target already exists, run the check in Section 12.3 first. The script can resume with an existing valid virtual environment if a model download failed.

```bash
(
set -euo pipefail
umask 077
ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/doodle-bge/phase5.8-v1"
REV="ea104dacec62c0de699686887e3f920caeb4f3e3"
BASE="https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/$REV"
SHA="bf64d05457cb391fa88d045faf5927a15ea36d96228ddf23ea970087afdc1197"
[[ "$ROOT" = /* ]] || { echo "Use an absolute XDG_DATA_HOME"; exit 1; }
command -v curl >/dev/null
command -v sha256sum >/dev/null
mkdir -p "$ROOT"
if [[ -e "$ROOT/model" || -L "$ROOT/model" ]]; then
    echo "Model path already exists. Run the local check first."
    exit 1
fi
if [[ ! -x "$ROOT/venv/bin/python" ]]; then
    /usr/bin/python3 -m venv "$ROOT/venv"
fi
PY="$ROOT/venv/bin/python"
"$PY" -I -m pip install --only-binary=:all: numpy onnxruntime tokenizers
"$PY" -I -m pip check
"$PY" -I -m pip freeze > "$ROOT/runtime-versions.txt"
TMP="$(mktemp -d "$ROOT/.model-download.XXXXXXXX")"
trap 'rm -f -- "$TMP/model_int8.onnx" "$TMP/tokenizer.json" "$TMP/SHA256SUMS" "$TMP/REVISION"
      rmdir -- "$TMP" 2>/dev/null || true' EXIT
curl --fail --location --retry 3 --proto '=https' --proto-redir '=https' \
    "$BASE/onnx/model_int8.onnx" --output "$TMP/model_int8.onnx"
curl --fail --location --retry 3 --proto '=https' --proto-redir '=https' \
    "$BASE/tokenizer.json" --output "$TMP/tokenizer.json"
(
    cd "$TMP"
    printf '%s  model_int8.onnx\n' "$SHA" | sha256sum --check -
    "$PY" -I -B -c 'from tokenizers import Tokenizer; Tokenizer.from_file("tokenizer.json")'
    sha256sum model_int8.onnx tokenizer.json > SHA256SUMS
    printf '%s\n' "$REV" > REVISION
)
mv -T -- "$TMP" "$ROOT/model"
trap - EXIT
printf 'BGE assets ready at %s\n' "$ROOT/model"
)
```

If the model checksum differs, stop and verify the source. Keep keyword search available. If pip reports that no compatible binary wheel exists, record the Python version and machine architecture. Use a supported Python interpreter to create the dedicated environment after checking wheel support. Leave the GNOME service interpreter alone.

### 12.3 Offline readiness and similarity check

This second block can run right after setup. It uses only local model files and five fictional strings. It does not require Doodle to have been updated. It checks the model file, shapes, finite vectors and similarities. It cannot verify Doodle's grouping or answer quality.

```bash
(
set -euo pipefail
ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/doodle-bge/phase5.8-v1"
cd "$ROOT/model"
[[ "$(cat REVISION)" = "ea104dacec62c0de699686887e3f920caeb4f3e3" ]]
printf '%s  model_int8.onnx\n' \
    'bf64d05457cb391fa88d045faf5927a15ea36d96228ddf23ea970087afdc1197' \
    | sha256sum --check -
sha256sum --check SHA256SUMS
TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
"$ROOT/venv/bin/python" -I -B - <<'PY'
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

texts = [
    "gardening",
    "Gardening for beginners",
    "Choosing tomato seeds",
    "Preparing soil for seedlings",
    "Football highlights",
]
tok = Tokenizer.from_file("tokenizer.json")
pad_id = tok.token_to_id("[PAD]")
if pad_id is None:
    raise RuntimeError("Missing expected padding token")
tok.enable_padding(pad_id=pad_id, pad_token="[PAD]")
tok.enable_truncation(max_length=128)
batch = tok.encode_batch(texts, add_special_tokens=True)
values = {
    "input_ids": [i.ids for i in batch],
    "attention_mask": [i.attention_mask for i in batch],
    "token_type_ids": [i.type_ids for i in batch],
}
opt = ort.SessionOptions()
opt.intra_op_num_threads = 1
opt.inter_op_num_threads = 1
opt.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
for scope in ("intra_op", "inter_op"):
    opt.add_session_config_entry("session." + scope + ".allow_spinning", "0")
session = ort.InferenceSession("model_int8.onnx", sess_options=opt,
                               providers=["CPUExecutionProvider"])
dtypes = {"tensor(int64)": np.int64, "tensor(int32)": np.int32}
feed = {}
for node in session.get_inputs():
    if node.name not in values or node.type not in dtypes:
        raise RuntimeError(f"Unexpected input {node.name} {node.type}")
    feed[node.name] = np.asarray(values[node.name], dtype=dtypes[node.type])
names = [n.name for n in session.get_outputs()]
if "last_hidden_state" in names:
    key = "last_hidden_state"
elif "sentence_embedding" in names:
    key = "sentence_embedding"
elif len(names) == 1:
    key = names[0]
else:
    raise RuntimeError(f"Inspect these ONNX outputs before pooling: {names}")
y = np.asarray(session.run([key], feed)[0], dtype=np.float32)
if y.ndim == 3 and y.shape[1] == len(batch[0].ids):
    y = y[:, 0, :]
elif y.ndim != 2 or key != "sentence_embedding":
    raise RuntimeError(f"Inspect pooling for {key} {y.shape}")
if y.shape != (len(texts), 384) or not np.isfinite(y).all():
    raise RuntimeError("Unexpected embedding size or value")
norms = np.linalg.norm(y, axis=1, keepdims=True)
if not np.isfinite(norms).all() or (norms <= 0).any():
    raise RuntimeError("Invalid embedding norm")
x = y / norms
print("BGE loaded using", session.get_providers(), "with shape", x.shape)
for title, score in zip(texts[1:], x[1:] @ x[0]):
    print(f"{score:.4f}  {title}")
print("Title similarities in the same order")
print(np.round(x[1:] @ x[1:].T, 3))
PY
)
```

A successful run prints a shape of `(5, 384)`, four query similarities and a four-by-four matrix. Do not expect specific numeric scores. If both gardening and football score highly, compare their ranks, the title matrix and harder cases before choosing a policy. Do not infer a production threshold from this smoke test.

### 12.4 After Codex finishes

Review its changed files and isolated test results. Run the new real BGE synthetic evaluation before enabling observation. When you choose to update the installed copy, follow the repository's current update guide. Save work, pause while keeping saved history, run the pre-update doctor, update, sign out and back in if required, then verify the installed version. In Settings choose **BGE Small English (local)** and run **Check local readiness**. Use fictional windows only until the browser privacy issue is verified. Keep hosted sharing off for the first test.

**Live English acceptance sequence** — In a disposable test session, enable only harmless approved sources. Use synthetic windows with the five titles in Section 10, or trusted non-browser windows if browser privacy remains unresolved. Check that the recorded labels actually exist before judging search quality. Ask these questions in order.

1. “What was I researching about photography?” Check the accepted and possible visits under Why. Record the automatic result before correcting it.
2. “When did I first see it?” Verify the earliest accepted visit against the actual test session.
3. “How long did I spend on it?” Verify the bubble shows the permitted foreground union directly. Real-time totals will differ from the fixed fixture.
4. Exclude one visit, ask the duration again, then Undo. Verify that the total decreases and returns to the original value.
5. Start a fresh conversation and ask “Which activities might be related?” Verify the useful groups or a justified statement of insufficient evidence.
6. Ask “What was I doing before cricket highlights?” Verify the preceding eligible visit. Test model-unavailable fallback separately with a disposable configuration.

For immediate rollback select **Keywords** or the previously verified **MiniLM** backend. Confirm local search, corrections, saved history and permissions still behave correctly. For a code rollback use the repository's supported release restore process. Keep the user's saved observations separate from the optional model files.

## 13. Technical references

- [BAAI model card](https://huggingface.co/BAAI/bge-small-en-v1.5) — dimensions, CLS pooling, instructions and similarity calibration.
- [Pinned ONNX conversion revision](https://huggingface.co/Xenova/bge-small-en-v1.5/commit/ea104dacec62c0de699686887e3f920caeb4f3e3), [INT8 file and published SHA-256](https://huggingface.co/Xenova/bge-small-en-v1.5/blob/main/onnx/model_int8.onnx) and [tokenizer file](https://huggingface.co/Xenova/bge-small-en-v1.5/blob/main/tokenizer.json).
- [ONNX Runtime Python CPU package](https://onnxruntime.ai/docs/get-started/with-python.html), [thread management](https://onnxruntime.ai/docs/performance/tune-performance/threading.html) and [Hugging Face Tokenizers](https://huggingface.co/docs/tokenizers/api/python/tokenizer).
- [SQLite FTS5 and BM25](https://www.sqlite.org/fts5.html) and [SQLite in-memory databases](https://www.sqlite.org/inmemorydb.html).
- [Reciprocal Rank Fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion) and [clustering with unknown group count](https://www.sbert.net/examples/sentence_transformer/applications/clustering/README.html).
- [Decision threshold tuning and evaluation leakage](https://scikit-learn.org/stable/modules/classification_threshold.html).

These references document the underlying tools and methods. The Doodle-specific architecture, limits, test cases and performance goals are proposed engineering choices. The actual checkout, installed system and measured real-model results determine release readiness.

