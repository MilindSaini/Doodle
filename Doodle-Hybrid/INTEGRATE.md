# Implementation request for Codex in the current Doodle repository

Inspect the latest checkout, reports, existing code, permissions, settings, observation reducer, seven-day history, credentials, provider adapters, preview and confirm protocol, test runner and packaging. Integrate the Doodle-Hybrid reference module into the existing service. Make and test the code changes. Leave my installed GNOME desktop, real activity and credentials alone. Use fictional data and isolated tests.

## Integration order

1. Reuse existing providers and request-review logic. Do not add a second service, duplicate provider settings, separate database, new desktop observer or second tray icon. Identify how Version 11 differs from the supplied Phase 4.1 format. Include the package in staging, update scripts and installation tests.
2. Offer independent settings for retrieval (keywords or local MiniLM) and reasoning (off, local Ollama, NVIDIA direct, existing OpenRouter). Default to offline keyword search. Show readiness and the actual mode used. Offer the low-memory hybrid combination of local MiniLM and direct NVIDIA. Never install models automatically. Before enabling local semantics disclose which approved labels go to the resident process and require opt-in. Enforce a trusted local-only Ollama configuration, reject remote-backed aliases and never silently use hosted embeddings. If unverified, keep keyword search available.
3. Keep ordinary recall, timers, goals, switching, marks, grouping and durations deterministic. Route direct questions such as “Where was I?” and “How long?” to existing queries. Run semantic matching on explicit user questions or requested activity comparisons. No model work per focus change, file notification, checkpoint or animation. Scope to the activity, date range and allowed sources before ranking. Never send whole seven-day history.
4. Run retrieval and inference in a bounded background worker outside both GNOME and the database writer. No unbounded jobs. One active request, cancellation, bounded timeout and no automatic network retries. Return via GLib.idle_add with generation checks. Discard late replies on session change. Serialize operations on each Engine. On cancellation immediately bump the service generation and revoke the review even if a socket is still blocked. Cancelling cannot retract a request already transmitted.
5. Use the existing user keyring for provider-specific credentials. The terminal prompt is for the fictional CLI only. Never distribute a developer key. Do not send credentials to the Shell UI, model prompt, history or logs. Bind model selection to the correct provider. NVIDIA direct uses nvidia/nemotron-3.5-lightning-30b-a3b as an example chat model. Verify access via the current provider catalog and a separate user-initiated fictional test.
6. Preserve Doodle's existing restriction on real hosted activity. Implement a distinct opt-in reviewed sharing feature behind its own disabled-by-default setting. Until that feature is enabled and the existing policy authorizes it, NVIDIA and OpenRouter may only see reconstructed fictional evidence. “All apps”, saving history and holding an API key do not grant model-sharing permissions. No provider fallback. Always filter excluded, sensitive, app-only, title, folder, media and selected-label data according to current settings. Labels and user questions must both be reviewed. Do not rely on regex filtering for privacy.
7. For real requests, the trusted backend creates the allowed projection and keeps private identifiers. Preview the exact destination, model, question and JSON body in the Doodle bubble. Let the user exclude records, edit the question or cancel. Any change requires a new preview. Bind each nonce to the authenticated caller, observation generation, provider, model, review body and expiry. Reject replay, denied permissions and stale evidence. Never accept a caller-provided policy flag over D-Bus. Recheck before sending and displaying. Use a timer to call engine.invalidate() and clear the UI when a review expires after 90 seconds.
8. Keep structured validation in the existing backend. Verify evidence IDs and supported relationships. Raw model text is untrusted. Present facts from stored observations, label AI suggestions separately, show “Why?” and never execute an action. Preserve confidentiality on lock and reset. Do not log prompts or persist generated text. Invalidate caches and previews when source history expires, is forgotten or loses permission.

## API sketch

The following is pseudocode for trusted backend integration. Supply the functions from the real service. The CLI contains deliberately fictional data and must not be used as the source of real history.

```python
from doodle_hybrid import Engine, Preview
from doodle_hybrid.history import project, Permission

engine = Engine()
# Worker A. Fetch a limited policy-filtered set from the existing memory layer.
rows = fetch_candidates(question, day, activity_id, limit=100)
# effective_policy(row) -> Permission(local=..., cloud=..., title=..., selection=...)
# Resolve all rights in backend code. Missing permission means deny.
records = list(project(rows, effective_policy))
if reasoning == "off":
    result = engine.retrieve(question, records, semantic=local_embedding_enabled)
    show_local_if_fresh(result)
else:
    plan = engine.preview(question, records, provider=reasoning, model=model_id,
                          semantic=local_embedding_enabled,
                          cloud_enabled=server_policy_allows_this_request())
    if isinstance(plan, Preview):
        show_review(plan.provider, plan.endpoint, plan.model, plan.payload.decode())
    else:
        show_local_if_fresh(plan)

# Worker B, after a separate authenticated user click. The nonce is service-owned.
result = engine.confirm(saved_nonce, still_allowed=recheck_live_authorization,
                        get_key=read_provider_key_from_keyring)
validate_and_show_if_fresh(result)
```

Project only the permitted label for each observation. The sample adapter excludes idle and unknown foreground status. The host must separately handle exact lookups by date, confirmed goal and direct object identity. Add a safe adapter for Version 11 document, file and media records if present. Never mistake a matching phrase for a confirmed task.

## Acceptance

Run all existing tests, the new unit tests, and synthetic end-to-end tests with mock inference. Verify zero API requests without opt-in, no embedding provider outside loopback, no API key on Ollama, and no cloud traffic when only local reasoning is requested. Test a missing local runtime, provider errors, 429, timeout, hostile labels, false evidence IDs, lock, revoke, clear, deletion, seven-day expiry, and service restart. Include multilingual and ambiguous examples with previously unseen terms. Compare keyword and semantic retrieval accuracy on the same labeled inputs before changing defaults. Report failures and live checks separately. Provide an update and rollback checklist.
