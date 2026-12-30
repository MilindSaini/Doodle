# Doodle documentation

## Using Doodle

- [Install, update and troubleshoot](../README.md) Doodle on GNOME Wayland.
- Review [observation permissions](../README.md#choose-what-to-observe) and [privacy controls](../README.md#privacy).
- Set up [optional BGE local search](bge-setup.md) or [AI providers](../README.md#optional-summaries).
- Follow the [verification checklist](verification.md). For desktop testing, use the [manual kit](../tests/manual/index.html) and [detailed test cases](manual-tests.md).

## Development

Read the [current architecture](architecture.md) for service boundaries and data flow. The [original project brief](project-context.md) explains the product vision. See the [repository layout](../README.md#repository-layout) for source, fixtures and tools.

## Current release

[Doodle 6.7.6 · extension 35](reports/phase-6-7-6.md) adds live context across apps and a login option.

## Previous releases

[Doodle 6.7.5 · extension 34](reports/phase-6-7-5.md) adds direct Gemini and Claude profiles, screenshot review and searchable screen notes.

[Doodle 6.7.4 · extension 33](reports/phase-6-7-4.md) covers slow responses, history recovery and OpenAI-compatible answer writers.

[Doodle 6.7.3 · extension 32](reports/phase-6-7-3.md) keeps activity reviews readable across ordinary focus changes and preserves the earlier answer after an unsuccessful retry. See the [owner checks](verification.md#phase-6-owner-checks).

[Doodle 6.7.2 · extension 31](reports/phase-6-7-2.md) covers answer expiry, local BGE grouping, reminder setup, note permissions and rollback. See the [owner checks](verification.md#phase-6-owner-checks).

[Doodle 6.7.1 · extension 30](reports/phase-6-delivery.md) documents the earlier Phase 6 delivery and provider checks.

[Doodle 6.7.0 · extension 29](reports/phase-6-complete.md) introduced the Phase 6 contracts, notes, authorizations and conversation state.

[Doodle 6.6.1 stabilization repair (extension 28)](reports/phase-6-6-1-repair.md) fixes deletion safety, Overview capture gating, unified today summaries, named/broad BGE alignment, conversational references, grammar and typed provider outcomes.

[STARTER everyday assistant (6.6.0, extension 27)](reports/starter-everyday-assistant.md) covers stages A–C, verification evidence, remaining limitations and rollback to extension 26.

[Phase 6.5 reminder preferences](reports/phase-6-5-preferences.md) covers timing preferences, quiet hours, scoped mutes and rollback to extension 25.

[Phase 6.4 away check-ins](reports/phase-6-4-away-check-in.md) covers the 26 isolated cases, performance, remaining owner tests and rollback to extension 24.

[Phase 6.1–6.3 return assistance](reports/phase-6-return-assistance.md) covers the [version 24 switch](../README.md#broader-observation), version 22 and the [version 23 fixes](reports/phase-6-return-assistance.md#version-23). Use its rollback instructions to restore version 21.

## Phase 5 baseline

[Version 21 verification and rollback](reports/phase-5-8-5.md) includes the [short-title replay](reports/phase-5-8-5-replay.csv). Keep the [rollback patch](reports/5.8.5-to-5.8.4.patch) with this release.
