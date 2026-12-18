# Doodle Phase 5.1 — Make Ask Doodle useful

## Task for Codex

Implement these changes in the current Doodle checkout. Start with a failing regression test for the example below. Finish the code, tests, and documentation. Treat the implementation report as a lead and verify the current code paths. Preserve unrelated user changes. Do not install, update, or enable Doodle on the real desktop, read personal history, access keys, or contact live providers while implementing. Use temporary storage, an isolated session bus and simulated transports.

**Target user experience** — A question should get a short, helpful answer even when offline. A person can expand the answer to see what Doodle observed, how it reached its conclusion, and which processing mode was actually used.

## Reproduction

Use these fictional foreground title events in the same local day and timezone. They are point observations with no known end time. All three are locally permitted. No hosted access by default.

| Local time | App | Tab title |
|---|---|---|
| 15:37 | Google Chrome | python tutorial - Google Search - Google Chrome |
| 15:44 | Google Chrome | Python Tutorial - Google Chrome |
| 15:46 | Google Chrome | Cinema listings - Google Chrome |

For “What was I learning earlier?” a good response is

> Looks like you were exploring a Python tutorial. I saw a matching search at 3:37 PM and a tutorial page at 3:44 PM.
>
> Want to return to the tutorial?

The question at the end is a suggestion. It must never activate a tab. Do not say the person studied for seven minutes, finished the lesson, or stopped at a particular exercise. To “Which tab did I see last?” answer “Cinema listings” with local observation time, regardless of the inferred topic. If the title source is only a window title, describe a window, not a verified tab.

## 1. Find the cause before replacing any logic

Trace from the GJS Ask Doodle bubble through D-Bus, query routing, permissions, memory, ranking, provider request, response parsing and rendering. Look for the equivalents of `companion/hybrid.py`, `companion/hybrid_worker.py`, `sorted(common)[:2]`, and the string that displays selected evidence IDs. Distinguish term selection for explanations from candidate ranking. Check whether the worker intentionally strips model prose and why. Preserve the trust boundary.

Run the example through the actual app path with a fake clock, then with mocked local embeddings and mocked NVIDIA. Compare what reaches each step using synthetic assertions. Verify the installed service resolves the same settings as the UI. The standalone demo and the integrated service have different execution paths.

## 2. Deliver a useful answer before touching the model

- Use a small typed answer object in the existing backend with local facts, optional tentative interpretation, optional suggestion, evidence references, actual retrieval mode, actual reasoning mode and optional fallback reason. Keep existing clients working. Reuse the existing character, theme and translations.
- Draw the primary answer first in plain text, ideally two sentences. “Why?” opens permitted evidence in chronological order, with local times. Put provider, retrieval mode, latency, and sanitized failure reasons under Details. IDs are internal. Keep review and cancellation explicit. Preserve keyboard access, quiet animation and focus behavior.
- Compose the first answer locally from permitted observations, whether or not an LLM is configured. For example, if two permitted titles share a distinctive phrase, show it in context. When intent is ambiguous, show evidence or ask a short clarifying question.
- Preserve original permitted display labels. Create a separate matching view. Strip only confidently identified trailing application or search UI decorations using app metadata and title delimiters. Preserve content like “Chrome extension tutorial”, “Google Sheets course”, and “How to update Chrome”. Keep application lookup independent.
- Prefer a shared content phrase in the original reading order. Rank shared words or short phrases by query match, distinctiveness across eligible titles, and occurrence across supporting records. Reuse existing term weights if available. One lightweight option is IDF = 1 + log((N+1)/(df+1)), where N counts distinct eligible content labels and df counts labels containing a term. Use original position for ties. Two records alone often give identical weights, so handle title decorations first. Suppress weak explanations when only app metadata overlaps. Never force two keywords.
- Keep the solution general. No hardcoded Python, pottery, subject lists, or guesses about the user's profession or time of day.

## 3. Route the question before ranking

| Question type | Evidence and execution |
|---|---|
| Last, previous, before X, marked work | Ordered local events, actual focus identity, marks and privacy boundaries. No AI calls. |
| When, how long, daily totals | Query the full permitted time interval locally. Respect timezone, date boundaries, idle, lock, pause, sleep and unknown intervals. Union overlapping foreground intervals. Count background media separately. |
| Broad topic, e.g. “What was I learning?” | Pull eligible recent activity groups or a small representative sample across the requested day even if there are zero keyword hits. Use permitted goal or topic cues and optional local semantic ranking. If ambiguous, offer options. |
| Specific topic or comparison | Search within scope, combine relevant lexical and semantic candidates, then retrieve supporting neighbors when appropriate. |
| “What should I continue?” | Prefer explicit next steps and confirmed marks. Offer other likely candidates as suggestions only. |

- Apply time, source and permission constraints before candidate limits. An early morning event should still be findable after 100 recent events. Use existing indexed SQLite queries or bounded pagination for a specific scope. Do not introduce a second database. Avoid expensive scans on every desktop event.
- Reuse existing Phase 4 activity grouping and corrections. Goal matches, time proximity and duration can help rank plausible candidates. None alone proves a relationship. Keep repeated visits for chronology, even when embedding a title only once. Keep gaps, denied sources, app-only mode and uncertain identities intact.
- Start with the existing 12-label embedding budget. Mix keyword matches, representatives of distinct groups, and recent items. Ensure zero lexical overlap can reach the semantic stage. For topical queries compare current ranking to merging independent term and semantic ranks. Reject weak matches before combining rankings. Tune on synthetic held-out examples, not the reproduction alone.
- Distinguish configured retrieval from actual retrieval. If local MiniLM was requested but unavailable, show “Keyword search used · local model unavailable” or a more precise safe reason. Distinguish disabled, policy blocked, missing model, timeout, bad response and no eligible evidence. Exact lookups should show “Local history”. Cloud reasoning can run after keyword retrieval, so show reasoning separately.
- Use a trusted loopback Ollama service only with local embeddings enabled and verified. Batch the question and permitted labels. Do not use cloud embedding fallback. Keep work off the GNOME main thread. Preserve the low-memory unload policy initially. Measure before adding a persistent process, cache or longer keep-alive.

## 4. Make model input and output useful without weakening review

For complex questions only, reuse the existing providers. Start within the existing four-record limit. Select evidence by relevance, present it in chronological order, and include only necessary reviewed fields. Relative order is often sufficient. Keep timestamps and durations local by default. Use short session representatives for broad summaries. Clearly disclose partial coverage. Never send the entire day.

Preserve all existing restrictions, including any demo-only gate. With authorized sharing, allow the user to see the exact destination, model, question, fields, labels and final request before sending. Rebuild the request and invalidate prior approval on any edit or exclusion. Recompute supporting groups after exclusion. Respect the current 90-second expiry, one-use confirmation, revalidation, cancellation and stale-response checks. No automatic provider switching or retries.

Use a constrained model decision and render natural sentences from verified fields. Example for a two-record reviewed request, with aliases assigned only for that request

```json
{
  "relation": "same_topic",
  "evidence": ["e1", "e2"],
  "topic_source": "e2",
  "next_step": "review_last"
}
```

- Allow only known relations such as same_topic, unclear, unrelated, and next steps such as review_last, ask_clarification, none. Accept an empty evidence list for insufficient evidence with no topic or next step. Require two distinct valid supporting observations for same_topic. Validate types, size, enum values, evidence membership, and topic source membership. Reject extraneous fields, tool calls, unauthorized IDs and arbitrary markup. Validate again before rendering.
- A valid ID is not proof of a claim. Require independent supporting signals for a relation. An apparent shared topic is tentative. Derive the display topic from permitted content or a user-confirmed goal. Derive times, exact names and durations from local records. A wrong relation supported only by shared browser metadata must be rejected even if both IDs exist.
- Use schema-constrained generation only when supported by the configured provider and model. Otherwise request the same JSON and strictly parse it locally. Test template rendering for every allowed decision. Never show raw model output or logs in place of a user-facing answer. If an existing authorized mode supports model prose, keep it separate from verified facts and preserve its safety checks.
- Treat all titles and generated content as untrusted. No desktop commands, links, code execution, automatic marking or access changes. Display validated content as plain text. On provider failure, show local facts and optional details. On lock, revocation or deletion, discard stale content entirely.

## 5. Regression suite

Automate these 16 checks using the existing test harness. Assert meaning and supported sources rather than exact wording except for required UI labels. Generate different topics and app names to expose overfitting.

| # | Scenario | Required outcome |
|---|---|---|
| 1 | Reproduction in keyword-only mode | A useful Python tutorial match from recent activity groups, no cinema grouping or browser-brand explanation. |
| 2 | Same timestamps, question about duration | No seven-minute duration inferred from two points. |
| 3 | “How to update Chrome” and “Google Sheets course” | Content remains searchable and unrelated topics stay separate. |
| 4 | “Which browser was active?” | Local application lookup still returns the correct browser. |
| 5 | “Equipment for shaping clay” and “Pottery wheel guide” with mocked strong semantic match | Candidate reaches MiniLM without lexical overlap. Real-model quality reported separately. |
| 6 | MiniLM requested, mocked timeout, NVIDIA selected | Keyword fallback visible independently from provider choice. Zero hosted requests before approval. |
| 7 | Morning target followed by 120 unrelated events | Explicit morning query retrieves target before truncation. |
| 8 | Window A, window B, return to A | “Before I returned to A” gives B. Retain both A visits. |
| 9 | Foreground intervals 10:00–10:08 and 10:05–10:10, idle 10:06–10:07 | Nine active minutes. Background music does not add time. |
| 10 | A denied or private app between two allowed records | No private data in ranking, prompts, labels, logs or UI. No fabricated continuity. |
| 11 | Legitimate IDs with unsupported relation, invented completion or wrong time | No unsupported assertions displayed. Use local evidence. |
| 12 | Title with instructions or markup, response with tool call or unknown ID | Plain safe rendering or rejection. No action, no unexpected network call. |
| 13 | Exclusion, changed question, replay, expiry, permission revoked mid-request | Old approval is unusable. No late answer after revocation. |
| 14 | No evidence, empty model evidence, or several equally plausible topics | Admit uncertainty or offer choices. Never fill in a task. |
| 15 | Two similar names across unrelated tasks and previously unseen applications | Preserve explicit separation and user corrections. |
| 16 | “Kal shaam kya dekh raha tha?” and equivalent Hindi and English questions | Verify intended date and scope or ask for clarification. Record actual language limitations. |

## 6. Delivery and follow-up

Run existing Python, GJS, isolated D-Bus and available headless tests. Report failures, skips, and untested live behavior. Record baseline versus updated top-four retrieval recall on labeled fixtures, false groupings, unsupported claims, restricted disclosures, provider calls and response latency. Report cold and warm model tests separately from mocked tests. Measure both the Python process and Ollama when doing later opt-in live tests. No new always-on model, vector store or external analytics.

Provide changed files, before/after output, exact offline test commands and a short live manual checklist. Include an integrated settings test for keyword-only, local MiniLM, missing Ollama, and a separately approved fictional NVIDIA request. Do not claim live verification from mocks.

After this release, add session-scoped follow-ups such as “When did I start?” using short-lived, permission-checked references to the previous answer. Clear on timeout, pause, lock, reset, deletion or permission change. Defer persistent personalization, proactive reminders and background inference until answer quality is measured.

## Engineering references

- [Stanford IR book — inverse document frequency](https://nlp.stanford.edu/IR-book/html/htmledition/inverse-document-frequency-1.html)
- [Ollama — embedding batch and timing fields](https://docs.ollama.com/api/embed)
- [Ollama — local structured responses](https://docs.ollama.com/capabilities/structured-outputs)
- [NVIDIA — Nemotron 3.5 Lightning endpoint](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-5-lightning-30b-a3b-infer)
- [OWASP — handling untrusted content and model outputs](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
