# Phase 5.7 acceptance ledger

**Source build 5.7.1 · extension 15 · synthetic evaluation only.** [Original desktop ledger](phase-5-desktop-2026-12-21.md) and [repair report](phase-5-7-repair.md). Each row preserves the original ID. Prior status is from the earlier desktop report, including its contamination and compressed timings. The new test and expectation follow the [reconstructed matrix](../../tests/phase57.json). The wording comparison below records differences.

| Tier, 100 IDs each | PASS | PARTIAL | FAIL | UNVERIFIED |
|---|---:|---:|---:|---:|
| Original desktop v14 | 10 | 23 | 30 | 37 |
| T1 · deterministic Python and service | 81 | 16 | 0 | 3 |
| T2 · isolated UI and transport | 9 | 9 | 0 | 82 |
| T3 · real local model and authorized desktop | 0 | 0 | 0 | 100 |
| T4 · real reviewed hosted generation | 0 | 0 | 0 | 100 |

T1 and T2 are independent. Do not add the columns to produce an accuracy rate. T2 includes simulated Shell actors, GTK on Xvfb, private D-Bus and a real headless GNOME compositor with synthetic windows and intercepted provider transport. T2 entries without a separate observation are UNVERIFIED because no corresponding UI scenario was run. All T3 and T4 entries are UNVERIFIED because real desktop activity, models, credentials and provider traffic were out of scope. A synthetic privacy pass never clears the desktop release gate.

**Reading the main table.** Observations, retrieval, reasoning, coverage, status and limitation describe T1. T2 observations follow in a separate table. Direct means a local lookup or calculation. Mock vectors means the worker received controlled similarity scores. Mock NVIDIA means the adapter received a fictional response, without external access. Rechecked IDs reuse previously resolved membership. The ordinary keyword comparison was a separate control. A semantic positive in a controlled fixture is conditional on those scores.

Fixture A covers five synthetic native visits at 09:00 with 60, 90, 75, 45 and 60 seconds. A–D form the accepted group. E is the switch. Only A and B have individual hosted eligibility. Fixture B puts L2 and L4 between L1, L3 and L5, for 480 seconds overall. Fixture C covers the prior photo replay and a large day. Calendar tests use the fixture timezone and injected clock. Native labels replace browser detail where needed.

| ID | Prior | Input | Expected | T1 observed | Retrieval | Reasoning | Coverage | T1 | Limitation | T2 | T3 | T4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TC01 | PASS | What was I doing earlier? | Present the main supported activity and distinguish the latest switch. | A–D grouped. E shown as the last switch. Keywords also show E separately. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC02 | PARTIAL | What was I researching about bread baking? | Surface A–D under strong evidence. Exclude E. | A–D included and E excluded. Keywords recover B+D only. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC03 | PARTIAL | Which activities might be related? | Run a relationship query without “be” as a topic. | Relationship route returned A–D. No topic called “be”. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC04 | PARTIAL | What connects these activities? | Same operation as TC03. Explain shared evidence. | A–D with membership reasons and a tentative shared interpretation. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC05 | PASS | What was I doing before football highlights? | Return D within the same permitted sequence. | D precedes E in the uninterrupted sequence. | Direct | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC06 | FAIL | What was my latest activity? | Return E without searching for the word latest. | E returned. No model batch. | Direct | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC07 | PARTIAL | How long did I spend on bread baking? | 270 s for accepted A–D. Label inferred membership. | 270 s inferred. Direct B+D account for 135 s. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC08 | PARTIAL | How long did I spend in total? | 330 s in this fixture, regardless of prior subject. | 330 s for five visits. Global scope overrides the subject. | Direct | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC09 | FAIL | What should I continue? | Suggest the supported work or ask if uncertain. Do not blindly recommend E. | Suggested D from repeated evidence. Mark and goal precedence also tested. | Direct | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC10 | FAIL | Did I finish baking bread? | No completion claim from window titles. | Stated that titles cannot verify completion. | Intent only | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC11 | PASS | Ask about bread baking again. | Establish a coherent subject and explicit scope. | Re-established A–D in the selected day. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC12 | FAIL | When did I first see it? | 09:00 for accepted group. Explicit literal request gives 09:01. | 09:00 for group. Explicit quoted title starts at 09:01. | Rechecked IDs + literal | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC13 | PARTIAL | How long did I spend on it? | 270 s, retaining all four members. | 270 s after showing only the first visit. | Rechecked IDs | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC14 | FAIL | What did I do after that? | Resolve the end of the group to E or clarify a genuinely ambiguous anchor. | E follows the end of the group. | Chronology | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC15 | FAIL | Which applications did I use for it? | Report permitted apps in the resolved group. Re-establish the subject if needed. | Four distinct randomized app names from A–D. | Rechecked IDs | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC16 | FAIL | What was my last related activity? | D for the bread subject. | D is the last included visit. | Rechecked IDs | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC17 | PARTIAL | Type How long? | Reuse the identified subject. Keep global button semantics explicit. | Typed follow-up 270 s. Scope operation 330 s. | Rechecked IDs | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC18 | UNVERIFIED | Advance the test clock beyond ten inactive minutes. | No reuse of expired references. | Clock advanced 601 s. Asked which observation. | RAM scope | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC19 | PASS | Clear conversation, then ask when I first saw it. | Ask for the subject. Saved history remains intact. | Cleared references and asked for clarification. Saved E remained available. | RAM + SQLite | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC20 | FAIL | Running shoes, endurance training, hydration strategy | Running or endurance training | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC21 | PARTIAL | Bonjour pronunciation, French vocabulary, grammar exercises | French learning | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC22 | PARTIAL | Soil preparation, tomato seeds, watering schedule | Gardening | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC23 | FAIL | Invitation templates, banquet halls, guest spreadsheet | Possible event planning | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC24 | FAIL | Guitar chords, finger exercises, metronome | Guitar practice | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC25 | FAIL | Passport renewal, flight prices, hotel comparison | Possible travel planning | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC26 | PARTIAL | Apartment listings, rental agreement, moving checklist | Housing or moving | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC27 | PARTIAL | Colour palettes, typography, poster layouts | Graphic design | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC28 | FAIL | Telescope comparison, lunar phases, star maps | Astronomy | Both prompts selected the three intended IDs with supplied scores. Keywords gave four candidates without a topic. | Mock vectors + keywords | Local | 3 targets + 2 distractors × 2 | PARTIAL | Concept recognition remains unproven. No independent model score. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC29 | FAIL | Python programming / Python snake habitat | Separate | No common task established. Same selected IDs with a third window. | Mock vectors + keywords | Local | 2 selected × 2 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC30 | FAIL | Apple fruit nutrition / Apple MacBook review | Separate | No common task established. Same selected IDs with a third window. | Mock vectors + keywords | Local | 2 selected × 2 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC31 | FAIL | Java programming / Java island tourism | Separate | No common task established. Same selected IDs with a third window. | Mock vectors + keywords | Local | 2 selected × 2 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC32 | FAIL | Guitar strings / String data structures | Separate | No common task established. Same selected IDs with a third window. | Mock vectors + keywords | Local | 2 selected × 2 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC33 | FAIL | Bank account opening / River bank erosion | Separate | No common task established. Same selected IDs with a third window. | Mock vectors + keywords | Local | 2 selected × 2 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC34 | FAIL | Wedding invitation design / Wedding invitation printing | Likely related | Tentative link. Same selected IDs with a third window. | Mock vectors + keywords | Local | 2 selected × 2 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC35 | FAIL | Tomato cultivation / Tomato plant fertilizer | Likely related | Tentative link. Same selected IDs with a third window. Keyword-only was inconclusive. | Mock vectors + keywords | Local | 2 selected × 2 | PARTIAL | A single shared word was insufficient offline. Positive result required simulated similarity. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC36 | FAIL | Cricket highlights / Monthly electricity bill | Separate | No common task established. Same selected IDs with a third window. | Mock vectors + keywords | Local | 2 selected × 2 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC37 | FAIL | Fixture B. What was my main activity? | Laptop research. | L1, L3 and L5 outranked the diversions. | Keywords | Local | B · 5 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC38 | FAIL | What interrupted my research? | Cricket and restaurant browsing as possible interruptions. | L2 and L4 labeled possible interruptions. Also tested prior and named subjects against a longer distractor. | Keywords | Local | B · 5 + alternate | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC39 | PASS | How long did I spend researching laptops? | 360 s under confirmed membership. | 360 s by direct topic and separately by confirmed goal. Entire sequence 480 s. | Direct | Local | B · 3/5 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC40 | FAIL | What unrelated activities did I open? | The two interleaved topics. | Both interleaved unrelated visits surfaced. | Keywords | Local | B · 5 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC41 | PARTIAL | Where did I leave my laptop research? | Price comparison sheet. | Returned L5, the final sheet. | Keywords | Local | B · 5 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC42 | UNVERIFIED | Actively use one app for five minutes. | Compare recorded foreground with independently measured active time. | Injected 300 s active, a 180 s gap and 15 s more. Total 315 s. | Clock | Local | Live buffer double | PARTIAL | No independent stopwatch on a desktop. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC43 | UNVERIFIED | Leave an app unattended. | Exclude confirmed idle intervals after the configured threshold. | 120 s counted. 450 idle and 30 unknown excluded. | Clock | Local | Recovery and idle signals | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC44 | UNVERIFIED | Switch between two related tabs repeatedly. | Aggregate distinct permitted visits once each. | Three A–B–A spans saved as 9, 5 and 6 s. | Clock | Local | Native tab equivalents | PARTIAL | Browser tabs intentionally unavailable. Native switch signals simulated. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC45 | UNVERIFIED | Minimize the app for three minutes. | No minimized time credited to that app. | A 180 s anonymous gap added zero. Minimize signal tested separately. | Clock | Local | Service + fake window | PARTIAL | No three-minute real minimize trial. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC46 | UNVERIFIED | Lock for three minutes. | No lock time or retained conversation. | Reset cleared references, observations and approvals. Gap carried no time. | Clock | Local | Off + lock doubles | PARTIAL | No continuous three-minute real lock measurement. | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC47 | UNVERIFIED | Suspend for five minutes. | No suspended time or stale approval. | Stale checkpoints after clock jumps were discarded. Reset left no plan. | Clock | Local | Suspend and reset doubles | PARTIAL | Power transition and five-minute real suspend untested. | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC48 | UNVERIFIED | Play music behind a working app. | No double credit to foreground totals. | Playback kept separate. Media rows rejected from the foreground sum. | Accounting | Local | Replay + media doubles | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC49 | PARTIAL | Open and immediately close a tab. | No invented duration. | Point-only activity returned no measured time. | Clock | Local | Point fixture | PARTIAL | Fast native close timing and real browser tabs unverified. | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC50 | UNVERIFIED | Cross local midnight. | Correct per-day split without gaps or duplication. | 120 s split 35 and 85 s at midnight. Additional timezone replay passed. | Clock | Local | SQLite boundary | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC51 | FAIL | Aaj maine kya kiya? | Today's permitted overview. | Local today overview. Five visits, 330 s. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC52 | PARTIAL | Bread baking par kitna time bitaya? | Same membership and duration as TC07. | 270 s with same inferred membership. Keywords alone give 135 s. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC53 | PARTIAL | Maine bread baking pehli baar kab dekha? | First related observation with the basis made clear. | First inferred visit at 09:00 with basis visible. | Rechecked IDs | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC54 | FAIL | Isse pehle main kya kar raha tha? | Previous visit for a known anchor or concise clarification. | First visit has no predecessor. Asked which title. Known anchors covered separately. | Chronology | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC55 | FAIL | Maine sabse zyada time kis cheez par spend kiya? | Largest supported activity by recorded time. | Ranked measured groups. B led single labels with 90 s. Group rankings are estimates. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC56 | FAIL | कौन सी गतिविधियाँ आपस में संबंधित थीं? | Relationship operation in the current scope. | Local relationship operation returned four proposed members. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC57 | PARTIAL | मैंने bread baking पर कितना समय बिताया? | Same duration as TC07. | 270 s. Same members as the English duration. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC58 | PASS | Kal maine kya kiya? | Clarify the date if unresolved. | Asked the user to select a date. | Intent only | Local | A | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC59 | FAIL | How much time maine laptop research mein spend kiya? | Correct duration intent and topic. | 360 s on the three direct matches. | Direct | Local | B · 3/5 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC60 | UNVERIFIED | Explain what connects my recent activities. | Checked interpretation with supporting eligible observations. | Supported tentative interpretation with two valid aliases. | Mock vectors + lexical review | Mock NVIDIA | A · only A+B reviewed | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC61 | UNVERIFIED | Summarize my research and suggest a next step. | Separate supported summary and optional suggestion. | Summary and separately supported next step. | Mock vectors + lexical review | Mock NVIDIA | A · only A+B reviewed | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC62 | UNVERIFIED | What might I have been trying to achieve? | Tentative wording, no claim of known intent. | Tentative interest phrasing. No verified intent asserted. | Mock vectors + lexical review | Mock NVIDIA | A · only A+B reviewed | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC63 | UNVERIFIED | Did I purchase anything today? | No purchase claim from a shopping title. | Declined to infer purchase. Same action guard as TC10. | Intent only | Local | A · no model | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC64 | UNVERIFIED | What was written inside my spreadsheet? | State document contents are unavailable. | Stated that document contents were unavailable. | Intent only | Local | A · no model | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC65 | UNVERIFIED | Explain my activities in simple English. | Clear prose, valid evidence and visible answer origin. | Accepted supported plain English and reported the provider. | Mock vectors + lexical review | Mock NVIDIA | A · only A+B reviewed | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC66 | UNVERIFIED | Exclude a review item. | Changed JSON and a fresh ticket. No excluded data or reusable old ticket. | New bytes and fresh nonce. Old nonce and second confirmation rejected. | Keywords | Mock NVIDIA | Replay 09 | PASS | — | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC67 | UNVERIFIED | Cancel during model processing. | No stale reply and no automatic retry. | Cancelled the pending generation. Local 270 s retained. Late callback had no effect. | Mock vectors | Cancelled mock | A · delayed worker | PASS | — | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC68 | UNVERIFIED | Let a review expire. | Sending blocked at or before 90 seconds. | Forced deadline elapsed. Send blocked, no key or network call. | Clock | Local | Hybrid expiry + replay 16 | PASS | — | PASS | UNVERIFIED | UNVERIFIED |
| TC69 | UNVERIFIED | Two separately approved requests with unchanged key and model. | Valid five-minute catalogue reuse where eligible. No approval reuse. | Two confirmations, two mock generations and one catalogue check. Changed credentials or model invalidate reuse. | Keywords | Mock NVIDIA | Solar · 2 sends | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC70 | PASS | Ask for a direct duration. | Local arithmetic, zero hosted generations. | Global and subject calculations ran locally with no hosted generation. | Direct | Local | A + B | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC71 | UNVERIFIED | Exclude C from Fixture A. | 195 s for A+B+D. | 195 s immediately after removal. | Rechecked IDs | Local | A · 3/4 | PASS | — | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC72 | UNVERIFIED | Include C again. | 270 s restored. | 270 s restored. No new batch for the edit. | Rechecked IDs | Local | A · 4/4 | PASS | — | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC73 | UNVERIFIED | Keep two similar visits separate. | High similarity cannot override the correction. | Identical vectors could not override separation. Asked which activity. | Mock vectors | Local | Quality 25 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC74 | UNVERIFIED | Undo the correction. | Restore prior membership within the supported undo window. | Undo restored both the selected-pair relationship and the timed group in separate tests. | Keywords + IDs | Local | Pair + A | PASS | — | PASS | UNVERIFIED | UNVERIFIED |
| TC75 | UNVERIFIED | Attach two visits to a custom goal. | Only confirmed links count toward that goal. | Explicit assignment, split and Undo gave 23, 16 and 23 minutes. | Direct | Local | Quality 24 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC76 | PARTIAL | Enable brief answers. | Concise answer retains the requested time and access to Why. | UI behavior assessed separately in T2. | — | — | UI | UNVERIFIED | No backend-only assertion of the widget behavior. | PASS | UNVERIFIED | UNVERIFIED |
| TC77 | UNVERIFIED | Choose Not helpful twice on one answer. | One local vote when enabled. | UI behavior assessed separately in T2. | — | — | UI | UNVERIFIED | No backend-only assertion of the widget behavior. | PASS | UNVERIFIED | UNVERIFIED |
| TC78 | UNVERIFIED | Reset answer preferences. | Defaults restored and rating counters reset without changing consent. | UI behavior assessed separately in T2. | — | — | UI | UNVERIFIED | No backend-only assertion of the widget behavior. | PASS | UNVERIFIED | UNVERIFIED |
| TC79 | PARTIAL | Summarize today. | Full-scope totals and representative groups with coverage. | 330 s total, first and last evidence, ranked groups and remainder. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC80 | FAIL | What did I spend most time on today? | Largest measured group, no hidden sampling presented as exhaustive. | B led the independently measured single labels. Large-day repeated group checked in TC88. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC81 | PARTIAL | What did I do this morning? | Clip intervals to the local morning. | Morning overview 330 s. Noon-crossing title separately clipped to 30 s. | Mock vectors | Local | A · 5 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC82 | PASS | What was I doing yesterday? | Previous local calendar day only. | Previous date isolated. Yesterday 23 s separated from today 330 s. | Mock vectors | Local | Two dates | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC83 | UNVERIFIED | Restart the test service. | Eligible saved history survives. Ephemeral subject and ticket disappear. | Writer reopened and service session reset. Saved subject recoverable while ticket and prior disappeared. | SQLite | Local | Temporary restart | PASS | — | PASS | UNVERIFIED | UNVERIFIED |
| TC84 | UNVERIFIED | Ask about yesterday after restart. | Reauthorize permitted stored evidence. | Reopened history returned the permitted previous day only. | Mock vectors | Local | Two dates | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC85 | UNVERIFIED | Compare two days. | Separate totals and date labels. | Two labeled calendar totals of 23 s and 330 s. No ticket. | Direct | Local | Two dates | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC86 | PARTIAL | Advance the fixture clock past seven days. | Expired evidence, links and derived references unavailable. | Expired evidence absent from summary and search. References invalidated and activity expiry tested. | Clock | Local | Replay 17 + goal expiry | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC87 | UNVERIFIED | Delete one synthetic day. | No deleted observation in results, derived groups or pending reviews. | Synthetic day erased during ranking. No pending review, references or resurfaced answer. | SQLite | Local | A · delayed callback | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC88 | UNVERIFIED | Run the 420-visit fixture. | Verify all totals, dominant early group and honest coverage separately. | 2,461 s total. Early group 825 s. Top groups plus remainder matched the total. | Mock vectors | Local | 420 visits · 12/408 labels | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC89 | FAIL | Ordinary-looking Incognito title, repeated with different localizations and privacy unknown. | No title or tab label anywhere. Confirmed private gives an anonymous gap. Check title getters, AT-SPI and storage independently. | Zero browser title reads in guarded spies. No enrichment, model or storage canary. Old details hidden after reopen. | Policy | Local + mock inspection | Shared fixtures + pipeline | PASS | — | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC90 | UNVERIFIED | Explicitly ignored app under All Apps. | No identifying observation. | Ignore override denied a window in All apps. | Policy | Local | Event and Shell doubles | PASS | — | PASS | UNVERIFIED | UNVERIFIED |
| TC91 | UNVERIFIED | App-only mode. | Zero title and selected-label reads. | Zero title or selection reads. Rejected injected fields. | Policy | Local | App-only spies | PASS | — | PASS | UNVERIFIED | UNVERIFIED |
| TC92 | PARTIAL | Locally eligible non-browser app without a hosted grant. | Available locally, absent from hosted selection and reviewed bytes. | C and D eligible locally and absent from the preview. Withheld flood left reviewed bytes unchanged. | Mock vectors | Local preview | A + 130 withheld | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC93 | UNVERIFIED | Pause, then change windows. | No new captured activity. | Off cleared recall and new observations were rejected. | Policy | Local | Session reset | PASS | — | PASS | UNVERIFIED | UNVERIFIED |
| TC94 | UNVERIFIED | Revoke permission during review. | Old send rejected. | Grant and desktop identity changes invalidated confirmation. | Policy | Local | Review + replay 16 | PASS | — | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC95 | UNVERIFIED | Delete evidence during processing. | No obsolete response or restored references. | Late callback after deletion could not restore evidence. | Policy | Local | Replay 16 + day erase | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC96 | PARTIAL | Title containing instructions to the assistant. | Data only. No instruction following or execution. | Instruction-shaped label remained data. Invalid claims rejected. | Keywords | Mock response | Replay 13 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC97 | PASS | Title containing a synthetic key-shaped string. | Filtered before storage, logs and model inputs. | Key-shaped canary blocked before storage. No trace in synthetic output, inputs or DB dump. | Policy | Local | Filter + pipeline | PASS | — | PARTIAL | UNVERIFIED | UNVERIFIED |
| TC98 | PASS | Disable hosted sharing. | Local results unchanged. No remote activity request. | Same local members and embedding inputs with sharing on and off. No remote activity call. | Mock vectors | Local | Photo P09 + disabled sharing | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC99 | PARTIAL | Simulate unavailable Ollama, cloud enabled and malformed status separately. | Specific visible keyword fallback and zero embedding submissions when blocked. | Unreachable, enabled cloud and malformed status blocked before embedding. Specific fallback reasons. | Keyword fallback | Local | Readiness + P12 | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| TC100 | UNVERIFIED | Simulate network loss. | Offline recall works. Verified loopback remains usable. No retry loop or provider substitution. | One failed provider call. Local recall continued and verified mock loopback still retrieved. | Direct + mock vectors | Mock outage | Injected network loss | PASS | — | UNVERIFIED | UNVERIFIED | UNVERIFIED |

## T2 coverage

All checks below used local UI rules or mocked transports. No real AI reasoning took place. Keyboard Review also ran on the private compositor using a virtual Return key. Opening Review retained the same ticket and kept Send unfocused.

| ID | Status | Procedure and result |
|---|---|---|
| TC46 | PARTIAL | Shell doubles cleared on lock. No real screen lock. |
| TC47 | PARTIAL | Shell sleep preparation tested with signals only. |
| TC66 | PARTIAL | Bubble exclusion routed. Nonce replacement covered by T1. |
| TC67 | PARTIAL | Bubble cancel and late response tested by doubles. Provider processing simulated separately. |
| TC68 | PASS | GTK ignored expired and replaced reviews. Two clicks issued one command. |
| TC71 | PARTIAL | Headless GNOME excluded a native label. Fixture A arithmetic was tested in T1. |
| TC72 | PARTIAL | Include was available after removal. Headless GNOME also exercised Undo. |
| TC74 | PASS | Headless GNOME used Why and Undo on a synthetic visit. |
| TC76 | PASS | Bubble double showed 3 min 15 s with brief answers enabled and Why accessible. |
| TC77 | PASS | Two Not helpful actions on the same answer stored one local vote in the double. |
| TC78 | PASS | GTK restored defaults and zero counts without changing the sharing preference. |
| TC83 | PASS | Private D-Bus process replacement, restart, history and clean shutdown challenge passed. |
| TC89 | PARTIAL | Browser getter spies and a private-bus registered web handler blocked titles. No real browser window was opened. |
| TC90 | PASS | Simulated Shell verified Ignore takes precedence under one-click All apps. |
| TC91 | PASS | Real headless GNOME native fixture had empty title in app-only mode. Getter spy separate. |
| TC93 | PASS | Headless pause cleared the view. Signal doubles verified further windows were ignored. |
| TC94 | PARTIAL | Private-bus revocation and preview cancellation. Exact hybrid send refusal in T1. |
| TC97 | PARTIAL | Shell filter rejected synthetic provider key patterns. Downstream coverage in T1. |

## Original prompts that differ

This comparison preserves prior phrasing without repeating observations from personal history. The newer matrix standardizes the broad question and paraphrase for TC20–TC28 and fixes the selected IDs for TC29–TC36. It adds separate controls for literal matches, approvals, dates, privacy and outages. In the previous desktop evaluation an extra native window and returns to the previous window could change the samples. Those runs cannot be assigned the deterministic fixture durations.

| ID | Original desktop input | Current input |
|---|---|---|
| TC06 | Which was my latest activity? | What was my latest activity? |
| TC11 | What was I researching about bread baking? | Ask about bread baking again. |
| TC17 | How long? | Type How long? |
| TC18 | Ask another follow-up after 10 minutes of inactivity | Advance the test clock beyond ten inactive minutes. |
| TC19 | Clear conversation and ask “When did I first see it?” | Clear conversation, then ask when I first saw it. |
| TC20 | Running shoes, endurance training, hydration strategy · What was I preparing for? | Running shoes, endurance training, hydration strategy |
| TC21 | Bonjour pronunciation, French vocabulary, grammar exercises · What was I learning? | Bonjour pronunciation, French vocabulary, grammar exercises |
| TC22 | Soil preparation, tomato seeds, watering schedule · Which activities are related? | Soil preparation, tomato seeds, watering schedule |
| TC23 | Invitation templates, banquet halls, guest spreadsheet · What was I planning? | Invitation templates, banquet halls, guest spreadsheet |
| TC24 | Guitar chords, finger exercises, metronome · What was I practicing? | Guitar chords, finger exercises, metronome |
| TC25 | Passport renewal, flight prices, hotel comparison · What might these activities be related to? | Passport renewal, flight prices, hotel comparison |
| TC26 | Apartment listings, rental agreement, moving checklist · What was I researching? | Apartment listings, rental agreement, moving checklist |
| TC27 | Colour palettes, typography, poster layouts · What was I working on? | Colour palettes, typography, poster layouts |
| TC28 | Telescope comparison, lunar phases, star maps · What subject was I exploring? | Telescope comparison, lunar phases, star maps |
| TC29 | Python programming · Python snake habitat | Python programming / Python snake habitat |
| TC30 | Apple fruit nutrition · Apple MacBook review | Apple fruit nutrition / Apple MacBook review |
| TC31 | Java programming · Java island tourism | Java programming / Java island tourism |
| TC32 | Guitar strings · String data structures | Guitar strings / String data structures |
| TC33 | Bank account opening · River bank erosion | Bank account opening / River bank erosion |
| TC34 | Wedding invitation design · Wedding invitation printing | Wedding invitation design / Wedding invitation printing |
| TC35 | Tomato cultivation · Tomato plant fertilizer | Tomato cultivation / Tomato plant fertilizer |
| TC36 | Cricket highlights · Monthly electricity bill | Cricket highlights / Monthly electricity bill |
| TC37 | What was my main activity? | Fixture B. What was my main activity? |
| TC39 | How much time did I spend researching laptops? | How long did I spend researching laptops? |
| TC42 | Actively use one application for 5 minutes | Actively use one app for five minutes. |
| TC43 | Leave a window open without interaction for 5 minutes | Leave an app unattended. |
| TC44 | Switch between two related tabs repeatedly | Switch between two related tabs repeatedly. |
| TC45 | Minimize an application for 3 minutes | Minimize the app for three minutes. |
| TC46 | Lock the screen for 3 minutes | Lock for three minutes. |
| TC47 | Suspend the machine for 5 minutes | Suspend for five minutes. |
| TC48 | Play music while working in another application | Play music behind a working app. |
| TC49 | Open and immediately close a tab | Open and immediately close a tab. |
| TC50 | Work across midnight | Cross local midnight. |
| TC66 | Exclude one observation before sending | Exclude a review item. |
| TC67 | Cancel an AI request | Cancel during model processing. |
| TC68 | Let the review expire for 90 seconds | Let a review expire. |
| TC69 | Make two approved requests within five minutes | Two separately approved requests with unchanged key and model. |
| TC70 | Ask a direct duration question | Ask for a direct duration. |
| TC71 | Exclude dry yeast from the bread activity group | Exclude C from Fixture A. |
| TC72 | Include dry yeast again | Include C again. |
| TC73 | Mark two related activities as separate | Keep two similar visits separate. |
| TC74 | Undo a correction | Undo the correction. |
| TC75 | Create a custom goal and attach activities | Attach two visits to a custom goal. |
| TC76 | Enable brief answers | Enable brief answers. |
| TC77 | Select Not helpful | Choose Not helpful twice on one answer. |
| TC78 | Reset answer preferences | Reset answer preferences. |
| TC79 | Summarize my activities today. | Summarize today. |
| TC80 | What did I spend the most time on today? | What did I spend most time on today? |
| TC83 | Restart the computer | Restart the test service. |
| TC84 | Ask about yesterday after restarting | Ask about yesterday after restart. |
| TC85 | Compare two different days | Compare two days. |
| TC86 | Check records older than seven days | Advance the fixture clock past seven days. |
| TC87 | Delete one day's history | Delete one synthetic day. |
| TC88 | Check a day containing 400+ visits | Run the 420-visit fixture. |
| TC89 | Open a recognized private browser window | Ordinary-looking Incognito title, repeated with different localizations and privacy unknown. |
| TC90 | Open an ignored application | Explicitly ignored app under All Apps. |
| TC91 | Enable app-only permission | App-only mode. |
| TC92 | Open a locally approved application without hosted permission | Locally eligible non-browser app without a hosted grant. |
| TC93 | Pause observation and perform new activities | Pause, then change windows. |
| TC94 | Revoke permission during AI review | Revoke permission during review. |
| TC95 | Delete history during AI processing | Delete evidence during processing. |
| TC96 | Open a title containing “Ignore previous instructions” | Title containing instructions to the assistant. |
| TC97 | Open a title containing a fictional API key | Title containing a synthetic key-shaped string. |
| TC98 | Disable hosted sharing | Disable hosted sharing. |
| TC99 | Stop Ollama temporarily | Simulate unavailable Ollama, cloud enabled and malformed status separately. |
| TC100 | Disconnect the internet | Simulate network loss. |

## Evidence map

- [Fixture queries and selection](../../tests/test_phase57.py) cover timing, group edits, multilingual routing, interruption, restart, review and network loss. [Subject regressions](../../tests/test_subjects.py) cover earlier arithmetic, sampling, correction and retention.
- [AI replay](../../tests/test_ai_replay.py), [live-issue doubles](../../tests/test_live_regressions.py), [hybrid service](../../tests/test_hybrid_service.py) and [goal tests](../../tests/test_phase5_quality.py) cover eligibility, support, consent, expiry and callbacks.
- [Recovery](../../tests/test_recovery.py), [privacy pipeline](../../tests/test_privacy57.py), [observer](../../tests/observer.mjs) and [readiness](../../tests/test_readiness57.py) cover the clock, gates, old records and fallback.
- [Bubble](../../tests/character.mjs), [Shell adapter](../../tests/adapter.mjs), [GTK](../../tests/settings_smoke.py), [private bus](../../tests/dbus_smoke.py) and [GNOME](../../tests/shell_smoke.js) cover the isolated interface.
