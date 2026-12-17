# Doodle • Animated speech and actions

## Request for Codex

Implement this feature end to end in the current Doodle repository. Read this entire brief, inspect the actual code and make the changes. Run the existing test suites and add regression coverage. Preserve unrelated edits. Leave my installed extension and running GNOME session unchanged during development. At the end, tell me how to update and verify it locally.

Use the attached Doodle-Motion.mp4 for choreography and Doodle-Bubble.html as an interactive design reference if available. The specification below is complete on its own. The starry background, hills, website header, offline label and replay controls are for presentation only. On Linux draw only the existing animated character and the attached speech bubble over the user's actual desktop. Keep the character's current scale, my chosen position and theme settings. Do not bundle a browser, HTML preview, new model, sample activity or another companion process into the product.

## The experience

When I click Doodle, a charcoal-purple speech bubble should pop open above the character. Show “Where was I?” as the heading, then reveal a natural sentence in short groups of words. Keep the time and secondary location information on a separate, quieter line. Keep More inside the same rounded surface. The character stays still on the desktop while the bubble expands, changes content or closes. The face, eyes and poses continue animating.

For example, replace a clipped string such as “Visual Studio Code ‘manage.py - Doodle - profile_li…’” with “You were looking at manage.py in the Doodle project in VS Code.” Show “Last seen at 16:45” under it. Only use the filename and project if the approved fields actually support them. If only the app is known say “You were last in VS Code.” When titles are ambiguous, show the permitted title in wrapping text. Never complete a truncated filename by guessing. Do not infer an edit or accomplishment from focus alone.

Clicking More expands this same surface upwards and reveals exactly six actions in this order. A small back arrow returns to the previous answer. A close control hides the whole bubble. Selecting an action replaces the menu contents in place. Avoid cascading desktop menus, simultaneous popups and duplicate messages.

| Action | Required behavior | Pose |
|---|---|---|
| Last observed place | Reuse the existing last-observed action's semantics. Show the permitted app, tab or file, observed time and available display or workspace. Respect privacy gaps. | curious |
| Marked work | Show the saved marker, time, goal and next step when available. If empty, say so and offer Mark work only if the focused observation is eligible. | focus |
| Where was I? | Use the existing recall engine and priority rules. Explain whether the answer came from marked work, previous activity or earlier history. Never invent a task. | welcome |
| Mark work or Remove work | Show only the action currently valid in the existing app. Disable it while focus is unstable or a request is pending. Verify the event identity again in the service. Celebrate only after successful marking. Removing the marker leaves normal history intact. | celebrate once, then return to base mood |
| AI summary | Display a previously validated summary for the current permitted context. If absent, show a short explanation and a Review button. Opening this action never calls a model. | curious or welcome |
| Review AI summary… | Open the existing exact request-review flow directly inside the bubble. Provide a clear way back and an explicit, one-time confirmation. | focus, then think only while processing |

Maintain one source of truth for the panel and bubble. Keep the panel as an accessible alternative. Actions on either surface must update both and use the same guard checks. Avoid clearing a work marker simply because the user dismissed a bubble.

## Inspect before editing

1. Read the repo instructions, project context, architecture, phase reports and privacy docs. Locate the current GNOME extension entry, panel, companion or sprite player, observer, settings, stylesheet, Python service, recall formatter, AI validator, D-Bus contract, installer and tests. Search for the actual six labels, the string “Previously observed”, and preview and confirm handlers.
2. Identify where labels are clipped. Check for early string slicing in Python, D-Bus view models, JavaScript formatters and single-line Pango labels. Preserve intentional privacy redaction and payload size limits. Fix presentation truncation using actual permitted structured data, wrapping and scrolling.
3. Reuse the working GJS and St implementation on GNOME 46 Wayland. The known architecture uses a Python service, versioned Companion1/Companion2 operations, an existing character with eight sprite poses and optionally seven-day history. Confirm what is installed in source. Keep history optional. Avoid any required change to observation, retention or provider settings.
4. Keep the existing adapters and service handlers. If UI logic is mixed into the panel, extract shared action dispatch and a small presentation model. Suggested responsibilities are a pure state reducer, a native bubble view and a thin controller that connects actions, timers and character moods. Use existing project conventions for file names. Preserve older clients if the service response needs an optional field.

## Native visual spec

| Element | Treatment |
|---|---|
| Speech surface | Solid #302D43 or subtle #37334D to #302D43 if supported. 1 px #514C65 border. Soft shadow and 18–22 px corner radius. Small matching triangular or rounded tail aimed at Doodle. |
| Text | #FCFAFF with #D9CCFF heading and #C0BAD3 metadata. Use the system UI typeface at the user's text scale. Aim for 15–16 px heading semibold, 14–15 px body, 12–13 px metadata at normal scale. |
| Size | Start around 300–324 logical px wide, allow 280–360 when space permits. Keep 14–16 px horizontal padding and 8–12 px gaps. Allow the review view to grow to about 400 px if available. Follow actual measured content. |
| Buttons | Full-width lavender #D9CCFF More button with #292638 text and an upward chevron. Target 34–38 px tall. Show a smaller secondary button beside a primary action when needed. |
| Menu | Six left-aligned native buttons, about 38–42 px high. Use consistent symbolic line icons, muted trailing arrows, a fine separator before the AI actions, warm gold #FFDB86 for work and mint #96E6CD for AI. Give hover, keyboard focus, pressed and disabled states distinct treatments. |
| AI result | A readable short summary, gold-accented “Suggested next step” only when supported, and a source line with actual provider and observation count when known. Give longer replies a single scrollable text area. Keep controls reachable. |

Use the existing sprite artwork. Freeze wandering only, so the bubble remains attached to the character. Do not reposition the character to make the animation. Reuse the existing animation-speed and reduced-motion preferences. Restore the current base mood when dismissed, including any changes that happened under the temporary reaction.

## Motion and input

- Open from the edge nearest Doodle. Ease opacity from 0 to 255 and scale from 0.96 to 1 over roughly 180–220 ms. A 6–10 px upward movement is enough. Reverse in 100–140 ms on close. Keep the anchor fixed when content height changes.
- Expand More in about 180 ms. Stagger the six rows by 20–28 ms with a 4–6 px reveal. Keep buttons accessible during the transition. Avoid bouncing the whole character or shifting the menu under the pointer.
- Animate short answers after validation. Group words using Unicode-safe boundaries, roughly 50–70 ms per group, and cap total reveal at 1.5 seconds. For long replies reveal by sentence or show the full text. Measure the final wrapped layout once and keep its height stable. Prefer a single short-lived timer. Never animate by splitting UTF-16 surrogate pairs, combining characters, emoji or Indic scripts. If safe segmentation is unavailable, fade the whole paragraph.
- Clicking the answer or intentionally pressing Space or Enter on it reveals everything immediately. The accessible description contains the full answer once, without a per-word screen-reader announcement. Exact AI previews, errors and privacy warnings should appear immediately.
- While an approved AI request is pending, play think with three muted pulsing dots and a Cancel button. Avoid artificial delays in production. Stop the animation on completion, cancellation, timeout, lock or destruction. Reduced motion shows static poses and full text immediately. Keep loading status readable without animation.
- Use St.Label with multiline wrapping and ellipsizing disabled for the answer. Use Pango word-or-character wrapping for long filenames. Use a bounded St.ScrollView when needed. Keep header, close and footer fixed. Use plain text setters for every dynamic string. Never interpolate app titles or model output into Pango markup, CSS, shell commands or executable links.
- Use the monitor containing the character and its actual work area. Clamp all edges with at least 10–12 logical px padding. Try above, then below or beside Doodle if necessary. Reposition the tail to match the attachment. Adapt to fractional scaling, panel edges, multiple displays, dragging, resolution and text scale changes. Recompute after allocation and avoid recursive layout loops.
- Only interactive controls should intercept clicks. No fullscreen input overlay, OS-wide key capture or keyboard focus theft from the editor. Keep ordinary clicks and drag gestures distinct. Tab and Shift+Tab, arrows in the menu, Enter and Escape must work when explicitly focused. Escape backs out of the menu or review, cancels pending work or closes the answer. Keep the bubble open while reading or reviewing. Do not cover typing with background AI replies.

## Real replies inside Doodle

The current report says the renderer can discard free-form generated explanations and keep only validated relationships. Trace that path before changing it. Reuse existing validation. If approved structured summary text is actually available, pass it through an optional safe view model to the bubble. If only relationships were validated, render a deterministic sentence from approved evidence and label it accurately. Do not simply expose raw provider output. Never claim a model wrote a local fallback.

1. Selecting Review asks the existing backend to prepare a preview. Display the actual provider, model, local or remote destination, and exact pending payload in a scrollable view. Never show authorization headers, API keys or tokens. Do not silently summarize or shorten the review. Preserve any existing removal or exclusion controls. Changing context, model or selection invalidates the old preview and requires a new review.
2. Cancel returns without inference. Only a deliberate confirm sends the exact approved request once. Prevent repeated clicks. Keep provider policy unchanged, including fictional-only restrictions for hosted providers wherever those apply. Never upload SQLite history or desktop data as part of this feature. No HTML demo calls in production.
3. While awaiting a result, show a cancelable pending state. Do not show raw streamed model tokens. Validate the complete response in the service before animating it. Enforce the current schema, permitted evidence references, supported claims, length bounds, current permissions, session freshness and retention. A valid ID alone does not establish that a claim is true. Distinguish user-saved next steps from model suggestions. Never execute a suggestion.
4. Put the approved result in this same bubble. Use “AI summary” for a model summary, “Related activity” for verified links alone, and “Local recall” for deterministic fallback. If no AI is configured, offer local recall. For timeout, invalid response, cancelled operation, stale context, offline provider, missing evidence and permission denial, show specific short states with safe recovery buttons. Keep the user’s work visible.
5. Invalidate the request generation on close, back from a pending view, cancellation, new request, permission or observation change, service owner change, hide, pause, reset, screen lock, suspend and extension disable. Drop stale callbacks even if the provider cannot abort. Clear sensitive labels, pending request data and cached results on privacy boundaries. Never reopen a dismissed bubble because a late response arrived. Remove timers, animations, signal handlers, key grabs and chrome actors on teardown.

A possible internal presentation model, independent of the wire protocol, is below.

```json
{
  "view": "answer",
  "source": "local_recall",
  "heading": "Where was I?",
  "body": "You were looking at manage.py in the Doodle project in VS Code.",
  "observedAt": "16:45",
  "nextStep": null,
  "mood": "welcome",
  "actions": ["more", "close"]
}
```

Keep request IDs and generations internal. Use the real observation time in the user's locale. Never hardcode these sample values. No new persistent copy of AI conversations or activity.

## Acceptance tests and delivery

Run the project's existing tests and add deterministic coverage for all six actions, switching Mark to Remove, stale acknowledgements, empty states, an unusually long filename, Hindi and emoji text, markup-like titles, exact review text, double confirmation, cancellation, delayed results after closing, service restart, privacy clearing, reduced motion and extension teardown. Verify that opening the bubble, More or AI summary makes zero inference calls. A confirmed request makes at most one. Verify the renderer handles both approved summaries and relationship-only responses.

Check the actual GNOME implementation manually on an intentionally installed test desktop when available. Verify the work-area edges, both monitor arrangements, 100% and 200% scale, drag versus click, long review scrolling, focus preservation while typing, lock and unlock, fullscreen, overview and repeated enable and disable. Validate the installed staging tree includes all new GJS, styles and icon assets. Do not report simulated tests as live desktop verification.

Finish with the changed files, test outcomes, remaining live checks and concise local update instructions. Do not stop at a design proposal. Implement the feature in the repository.
