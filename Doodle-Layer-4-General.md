# Doodle • Layer 4 for everyday activities

## Codex implementation prompt

Implement Layer 4 as a general desktop capability. Keep all examples in test fixtures only. Never put sample names, subject keywords, app-specific goals or time-of-day assumptions into production classification rules. Reuse the current design and adapt all example text to the actual permitted evidence. Do not copy any sample scenario from earlier prototypes.

1. **4.2 — Application awareness.** Verify foreground app, tab or document evidence. Use capability-based fallback when a program is unfamiliar. Reuse existing AT-SPI worker limits and authorization checks.
2. **4.3 — Files and folders.** Observe only approved folders. Test documents, spreadsheets, images and audio. Keep Git optional and independent. Handle moves, repeated saves, exclusions and revoked paths.
3. **4.4 — Media.** Separate supported playback state from foreground focus. Preserve a reading session while music plays. A paused media tab is insufficient evidence of viewing.
4. **4.5 — Daily goals.** Implement free-text goals, skip, manual switching and correction. Provide a simple local grouping baseline for testing the check-in. Defer advanced semantic grouping and automatic learning to later phases.

Run tests at each checkpoint. For every scenario vary the program name, activity wording and event order where relevant. Include a previously unseen subject generated at test time. Never require remote inference to pass Layer 4.


Read this brief and implement the feature in the current GNOME 46 Wayland app. Start by mapping the existing extension, service, permission system, status controls, accessibility adapters, history, recall, settings, character and tests. Preserve existing user changes. Work in small testable steps. Run offline tests with synthetic input. Leave the real GNOME session, settings, installation, history and API credentials untouched. Report what was actually integrated, what was tested and what requires a live desktop.

- Doodle-Everyday.html is an offline simulator for typed goals, ignored prompts, sample titles, grouping and task switches. Its 15-second timer, fixed examples, click-through controls and simple word matcher are for testing only. Its sample activities do not belong in production.

## 1. Give the user a choice at login

Use the existing character. On the first eligible unlocked login of the local day, wave briefly and ask “What would you like to do today?” Make this an optional setting with a manual “Check in” action. If an unfinished confirmed activity exists, offer to resume it without assuming it is today's priority. Do not ask again on every unlock, service restart or monitor change. A small local date preference can deduplicate the greeting. Never use time of day to predict intent.

Offer “Name a goal”, “Continue something” when there are actual recent goals, “Skip for now” and a pause control. Accept any phrase in the user's language. Allow later rename, finish, switch, split, merge, undo and deletion. A goal can describe something off-screen, like making a gift. A goal is a statement of intent, not proof every subsequent window belongs to it.

If ignored, dismiss the greeting quietly after about 10–15 seconds. An untouched greeting must never capture focus, keyboard input or grant permission. Skip and timeout preserve the current consent settings. If observation is off, remain in manual mode. If observation is already approved, quietly collect only the allowed signals. “Pause observation” must stop collection. “Mute suggestions” must stop proactive questions independently. Keep the daily check-in, permission to observe, history saving and AI sharing as separate settings.

## 2. Separate evidence from purpose

Keep the model open-ended. Do not require a fixed activity category, a particular app, an installed desktop entry, a daily routine, a Git repository or a project folder.

| Concept | Example | Rule |
|---|---|---|
| Observation | A permitted tab label says “Sourdough starter care” | Record source, certainty, start/end and opaque ID. |
| Topic | Sourdough | Extract from several permitted items. It may recur across unrelated goals. |
| Candidate | The recipe and starter care instructions may belong together | Temporary and unconfirmed. It can be discarded freely. |
| Goal | “Prepare a baking workshop” | The user chooses the wording and can edit it. |
| Activity | A set of accepted observations with an optional goal | Keep a stable ID independent of its title, category or application. |
| Context switch | A new group becomes foreground | Keep the earlier activity available to resume. |
| Feedback | “These two items are unrelated” | Scope this to the current items or activity. Never turn it into a universal app rule. |

Maintain observed, suggested and user-confirmed states separately. A confirmed activity can be current, paused or finished. Multiple activities can be paused. Only count a foreground interval once. Background music can overlap as media context, without adding foreground time. If the user is doing several related things, keep that flexibility.

## 3. Extend observation by capability

Use the existing GNOME observer and trusted Python service. Add capabilities in this order. Each new source must pass its own permission check before reading data. A Linux application category is an optional hint. Never hardcode a productivity score for an app.

1. Approved focused app, window identity, focus duration and permitted title. Unknown apps work at this basic level.
2. When allowed and available, use existing bounded AT-SPI lookup to identify selected tabs, current documents, exposed page numbers or selected filenames. Fail gracefully for custom canvases and inaccessible controls. Preserve app-only restrictions.
3. Where supported and approved, use MPRIS for media playback and optional permitted titles. Playback alone does not establish attention or entertainment.
4. Use opt-in folder event metadata for documents, images, designs and other file types. A file change is evidence about a file. The source could be a background program. Keep Git an optional technology-specific adapter.
5. Later, offer “Understand this window” as a separate one-time user action for unsupported contexts. Require the user's chosen window, explicit permission and review. Do not add continuous capture to this milestone.

Feed a small, versioned event format into the existing activity pipeline. Suggested fields are event_id, observed_at, end_at, source, object_kind, approved_label, opaque_object_ref, focus_state, origin_app, permission_generation and eligibility. Keep raw handles session-local. Do not read private text, passwords, message bodies, URLs, forms, keystrokes or file contents. Treat every permitted label as untrusted text. Preserve existing restrictions for excluded, sensitive and private contexts. Do not merge across an unobserved gap just because titles match.

## 4. Decide when to ask

Start with an explainable offline rule. Tune on synthetic replays and real opt-in user feedback. These are proposed defaults, not calibrated confidence scores.

1. On stable changes and existing interval checkpoints, update a bounded recent buffer. Use the latest 30 distinct eligible observations across roughly 15 active minutes. No full-week scan or model call on each focus change.
2. Collapse repeated checkpoints, app-name suffixes, duplicate page loads and tiny switches. Use Unicode normalization, language-aware segmentation where available and safe fallback for unsupported languages. Preserve original user-facing text. Exclude generic app names, file extensions, UI boilerplate, common words and purely numeric tokens. Never rely on an English stop-word list as a universal language model.
3. Compare observations with the current goal, paused activities and unassigned observations. Strong supporting evidence includes an explicitly selected activity, a deliberate user mapping, or a return to an already confirmed object with corroborating context. Distinctive topic overlap, related document names and transitions are useful supporting signals. The same application, clock time, file type, broad category or brief proximity alone is insufficient.
4. For an unassigned cluster require at least two distinct context items, a meaningful shared topic or relationship, and around two minutes of eligible foreground time in that cluster before considering a question. Repeated snapshots of a single tab do not qualify. If overlapping candidates are ambiguous or the evidence is sensitive, stay quiet. Offer manual grouping when asked.
5. Time measures continuity and helps control interruptions. It must never decide the activity. A trigger is allowed at any hour after enough evidence. The same evidence shifted to another hour should yield the same candidate.
6. Recheck permission, lock, idle, meeting/presentation suppression if available, fullscreen, notification settings and focus generation. Ask at a suitable transition or display a quiet badge. Never intercept typing. Start with at most one proactive question per 30 minutes, three per session, and one per evidence group. Let people reduce or disable prompts. User-requested recall bypasses prompt cooldowns, never permission checks.
7. Phrase the question to match the evidence. With only shared topic words, ask “Keep these sourdough items together?” If supported, offer “Preparing a baking workshop?” as a tentative suggestion. Never claim the user baked anything. Explain the two actual clues on demand.
8. If the current activity has a new, strongly different cluster, ask “Is this part of your current goal?” Offer “Keep together”, “Start a separate activity” or “Decide later”. A brief switch or a single unrelated video is insufficient. Do not label it a distraction.
9. If a paused confirmed task becomes a strong match, provisionally surface the prior goal with a one-click resume option. Offer optional automatic grouping only for reliable user-approved matches, with visible Undo. Avoid automatically switching a user's explicitly chosen goal or marking it complete.

### Expected decisions

| Choice | Result |
|---|---|
| Yes | Create or update a confirmed activity with the selected evidence only. |
| Something else | Allow an existing goal or arbitrary new wording. Keep the confirmed correction scoped to that activity. |
| Keep separate | Drop this proposed relationship. Suppress another prompt for the same evidence. |
| Not now | Leave the items unassigned. Keep an optional review action for this session. Do not count this as rejection. |
| No response | Dismiss quietly. No confirmation and no repeat for the same evidence. |
| Why this guess? | Display only currently permitted supporting items. Allow removal before accepting. |
| Pause, lock or revoke | Invalidate outstanding requests and UI callbacks. Clear previews and stop affected sources. |

## 5. Preserve the desktop experience

Use the current Doodle anchored bubble, charcoal-purple surface, lavender primary button and original character. Wave on check-in, look curious on a question, think during review and celebrate briefly after a successful save. Respect reduced motion. Apply focus only when the user explicitly opens an input. Use a native text entry with IME support or the existing settings dialog if input cannot be handled safely. Wrap long goal names. Keep the placement inside the current monitor's work area with enough top margin. Keep the Figma wallpaper and demo navigation out of the production extension.

Keep the existing More actions available. Add “Current activity”, “Switch activity” and “Why this guess?” in context. “Where was I?” should show the most recent confirmed activity, the last permitted place, and a user-saved next step if present. Show confirmed and tentative information distinctly. Preserve the ability to recover an older paused activity even if the current activity is unrelated.

## 6. Keep memory small and inference optional

Inspect what is actually integrated. If Phase 4.1 history is present, reuse its single SQLite worker, migrations, idle accounting, 30-second checkpointing and seven-day cutoff. Otherwise retain the same interface in memory and document the missing storage integration. Avoid a second database. Keep unconfirmed candidates in session memory. Store confirmed goals, activity memberships and corrections only when permitted. Reference existing evidence by ID. Do not copy full window histories into summaries or prompts.

Expire derived links when their supporting records expire. Independently expire saved manual notes from their original save time unless the user intentionally edits them. Honor day, app, session, activity and global deletion. Do not turn yesterday's guess into a fresh observation on login. Bound CPU usage and avoid background network access.

For a later semantic step, an approved model may suggest a short goal, supporting IDs, alternatives or “unknown”. Never invent missing events, treat labels as instructions or give the model authority to change state. Verify references, current permissions and user review before display or sharing. Existing hosted-model restrictions remain unchanged. Local rule-based grouping must work offline. Ordinary suggestions do not authorize remote inference.

## 7. Acceptance replays

- Same recipe and starter instructions, different goals. One person chooses “Bake my first loaf”, another chooses “Teach a workshop”. Preserve their wording and scope corrections to the selected activity.
- Shopping. A headset comparison and headset review may belong together. Do not link an unrelated invoice or claim a purchase.
- School. A diagram and biology worksheet share a topic. Ask before inferring whether the person is studying or preparing a lesson.
- Creative work. An invitation design and its exported PDF may be related. An unrelated recent download remains separate.
- Ambiguous word. “Python habitat” and “Python package manager” share a term. A neutral grouping question is acceptable. Never automatically merge or claim either purpose.
- No pattern. A news article, a calculator and a music player alone must not trigger a goal.
- Unseen subject. Generate a fresh distinctive word and place it in two different titles. Verify the grouping question can cite those titles without a new category or code change. Substitute a new app name and shift the time. The result should remain consistent.
- Same app, different activities. A video lecture and a later comedy clip remain separable. Background music cannot hijack a reading task.
- One task across unrelated apps. A recipe, a shopping list and an ingredient calculator can be linked manually when there is insufficient text overlap. The same feature handles a new hobby without new code.
- Unusual hours. Shift the identical event stream by 10 hours and preserve the proposed topic. A habitual app at a familiar hour alone creates no suggestion.
- Unknown application, absent category and app-only permission. No fabricated detail. Unknown language, mixed scripts, emoji and long filenames render safely.
- Skip with observation off yields zero reads. An ignored prompt with observation on retains only original permissions. Dismissed prompts stay dismissed. Closing a pending response cannot resurrect it.
- Ten minutes with one open tab and many checkpoints counts once. A short detour causes no automatic switch. A confirmed second activity preserves the return point of the first.
- Offline restart, expiration, permission revocation, lock and deletion leave no stale evidence, old suggestions or unapproved AI payloads.
- Report test results, separately identify live GNOME checks, and measure false prompts, missed groupings, corrections, successful resumptions and resource cost. Avoid assuming a useful assistant must always guess.

Recommended delivery order is manual check-in and switching, then quiet grouping with evidence and corrections, followed by optional additional observers and semantic reasoning. Ship each stage behind existing preference controls.
