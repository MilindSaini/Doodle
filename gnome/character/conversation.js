import GLib from 'gi://GLib';

// Presentation only. Snapshot ownership, sequencing and consent stay with Companion2.
const actions = [
    ['last', 'Last observed place', 'document-open-recent-symbolic'],
    ['marked', 'Marked work', 'bookmark-new-symbolic', 'gold'],
    ['recall', 'Where was I?', 'find-location-symbolic'],
    ['mark', 'Remember this', 'bookmark-new-symbolic', 'gold'],
    ['ai', 'Summarize my day', 'starred-symbolic', 'mint'],
    ['review', 'Review summary…', 'document-properties-symbolic', 'mint'],
];

function clockText(value) {
    return new Date(value).toLocaleTimeString(undefined, {hour: '2-digit', minute: '2-digit'});
}

export function recallCard(page, view, history) {
    const marked = page === 'marked';
    const last = page === 'last';
    const heading = last ? 'Last observed place' : marked ? 'Marked work' : 'Where was I?';
    const saved = !last && !marked && !view?.mark && !view?.previous && history;
    const row = last ? view?.current : marked ? view?.mark :
        view?.mark ?? view?.previous ?? saved?.marked ?? saved?.last;
    if (!row)
        return {heading, body: marked ? 'You haven’t saved any work yet.' :
            last ? 'There’s no current permitted observation.' :
            view ? 'Want to come back to this later?' :
                'I’m paused. You can still ask about saved activity.', immediate: true};
    const app = row.app === 'Visual Studio Code' ? 'VS Code' : row.app;
    const file = row.filename && !/…|\.\.\./.test(row.filename) &&
        !(row.title && Array.from(row.title).length >= 120) &&
        (!row.tab_label || row.tab_label === row.filename);
    const title = row.tab_label || row.title;
    const what = file ? row.filename + (row.project ? ' in the ' + row.project + ' project' : '') :
        title ? '“' + title + '”' : '';
    const pin = row === view?.mark || row === saved?.marked;
    const body = pin ? 'You marked ' + (what ? what + ' in ' : '') + app + ' as your work.' :
        what ? 'You were looking at ' + what + ' in ' + app + '.' : 'You were last in ' + app + '.';
    const meta = [saved ? 'Earlier history' : pin ? 'Marked work' : !last ? 'Previous activity' : '',
        saved ? new Date(row.start_s * 1000).toLocaleDateString() : '',
        'Last seen at ' + clockText(saved ? row.start_s * 1000 : row.at),
        row.marked_at && 'Marked at ' + clockText(row.marked_at),
        row.page && 'Page ' + row.page, row.monitor && 'Display ' + row.monitor, row.workspace && 'Workspace ' + row.workspace];
    return {heading, body, meta: meta.filter(Boolean).join(' · '),
        goal: row.goal, note: row.note || row.next_step};
}

export function resultCard(model) {
    if (!['links', 'summary'].includes(model?.kind) || !model.body)
        return null;
    return {heading: model.kind === 'links' ? 'Related activity' : 'AI summary',
        body: model.body, suggestion: model.kind === 'summary' ? model.suggestion : null,
        meta: [model.source, model.model, model.count && model.count +
            (model.demo ? ' fictional observations' : ' observations')].filter(Boolean).join(' · ')};
}

export class Conversation {
    constructor(owner, pet, bubble) {
        this.owner = owner;
        this.pet = pet;
        this.bubble = bubble;
        this.revision = 0;
        this.clear();
    }

    privacyBadge() {
        const o = this.owner;
        if (this.page === 'example')
            return 'Example only';
        if (!o._view)
            return 'Paused';
        if (o._phase?.broad)
            return 'Broader';
        return o._view.mode === 'titles' ? 'Titles' : 'App names';
    }

    isFirstUse() {
        const o = this.owner, p = o._phase;
        if (o._view || this.history || !o._owner || !p)
            return false;
        if (p.hasUsedBefore || p.recording?.() || p.permissions?.all || p.matches?.length)
            return false;
        const temp = [...(p.permissions?.entries?.values?.() ?? [])].some(v => v !== 'ignore');
        const saved = p.saved?.() ?? {};
        return !temp && !Object.values(saved).some(v => v !== 'ignore');
    }

    canAskInline() {
        const p = this.owner._phase;
        if (!p?.question || !this.pet.active || this.pet.fullscreen ||
            !this.pet.settings.get_boolean('bubbles'))
            return false;
        return Boolean(this.owner._owner || this.owner._view || p.recording?.());
    }

    openAsk(focus = true) {
        this.bubble.rememberFocus?.();
        if (this.page === 'question' && !this.question?.ticket && !this.question?.preview) {
            if (focus)
                this.bubble.focusComposer?.();
            return;
        }
        if (!this.page || this.page === 'example' || this.page === 'more')
            this.open();
        else
            this.refresh();
        if (focus)
            this.bubble.focusComposer?.();
    }

    beginQuestion(value) {
        this.owner._cancelEarlier?.();
        this.stopPrompt();
        this.state = this.resume = this.message = this.history = null;
        this.review = null;
        this.question = value;
        this.rated = false;
        this.questionView = value.ticket && value.answer && value.reply ? 'review' : 'answer';
        this.page = 'question';
        this.revision++;
        this.pet.play(value.pending ? 'think' : 'curious');
        this.refresh();
    }

    submitQuestion(rawText) {
        if (this.question?.pending)
            return;
        const trimmed = (rawText ?? '').trim();
        const count = Array.from(trimmed).length;
        if (!count) {
            this.bubble.setComposerError?.('Type a question first.');
            return;
        }
        if (count > 300) {
            this.bubble.setComposerError?.('Keep your question under 300 characters (' + count + '/300).');
            return;
        }
        this.bubble.setComposerError?.('');
        this._clearDraft = true;
        const payload = {action: 'search', question: trimmed, fromBubble: true};
        if (this.reminderRef) {
            payload.reminderRef = this.reminderRef;
            this.reminderRef = null;
        } else if (this.lastRecallEvent)
            payload.anchorEvent = this.lastRecallEvent;
        this.owner._phase?.question?.(payload);
        this._clearDraft = false;
    }

    stopPrompt() {
        if (this.promptTimer)
            GLib.Source.remove(this.promptTimer);
        this.promptTimer = 0;
    }

    quiet() {
        if (this.promptTimer)
            this.clear();
    }

    expire() {
        if (this.state)
            this.clear();
        else
            this.refresh();
    }

    activities(page) {
        this.clear(true);
        const revision = this.revision;
        this.owner._phase.activity({action: 'list'}, state => {
            if (revision === this.revision && this.pet.active)
                this.presentActivity(page, state);
        });
    }

    presentActivity(page, state, automatic = false) {
        this.clear(true);
        this.state = state;
        this.go(page);
        if (automatic || page === 'checkin') {
            this.promptTimer = GLib.timeout_add(GLib.PRIORITY_LOW, 13000, () => {
                this.promptTimer = 0;
                this.clear();
                return GLib.SOURCE_REMOVE;
            });
        }
    }

    chooseActivity(key) {
        const phase = this.owner._phase;
        const guess = this.state?.candidate;
        this.stopPrompt();
        if (key === 'skip')
            return this.clear();
        if (key === 'pause-observation') {
            this.clear();
            return phase.pause();
        }
        if (key === 'mute') {
            this.clear();
            return phase.settings.set_boolean('mute-suggestions', true);
        }
        if (key === 'manage')
            return phase.manageGoals();
        if (key === 'why' || key === 'switch' || key === 'guess')
            return this.go(key);
        const data = {revision: this.state.revision};
        if (key.startsWith('resume-')) {
            Object.assign(data, {action: 'switch', id: key.slice(7)});
        } else if (guess && ['together', 'separate', 'later', 'new'].includes(key)) {
            data.items = guess.ids;
            data.action = key;
            if (key === 'together' || key === 'new') {
                const current = this.state.goals.find(g => g.state === 'current');
                if (current && key !== 'new')
                    Object.assign(data, {action: 'assign', id: current.id});
                else
                    Object.assign(data, {action: 'create', name: ''});
            }
        } else {
            return this.clear();
        }
        this.clear();
        const revision = this.revision;
        phase.activity(data, state => {
            if (this.revision === revision && this.pet.active && !['later', 'separate'].includes(key))
                this.presentActivity('activity', state);
        });
    }

    activityCard() {
        const {goals, candidate, items} = this.state;
        const current = goals.find(g => g.state === 'current');
        const unfinished = goals.filter(g => g.state !== 'finished');
        const rows = [];
        const add = (key, name, glyph = 'go-next-symbolic') => rows.push([key, name, glyph]);
        const card = {page: this.page, rows, footer: [], immediate: true, privacy: this.privacyBadge()};
        if (this.page === 'checkin') {
            card.heading = 'What would you like to do today?';
            add('manage', 'Name a goal', 'document-edit-symbolic');
            if (unfinished.length)
                add('switch', 'Continue something');
            add('skip', 'Skip for now');
            if (this.owner._view)
                add('pause-observation', 'Pause observation', 'media-playback-pause-symbolic');
            add('mute', 'Mute suggestions');
        } else if (this.page === 'switch') {
            card.heading = 'Switch activity';
            for (const g of unfinished)
                add('resume-' + g.id, (g.name || 'Untitled activity') + ' · ' + g.state);
            add('manage', 'Name or edit a goal', 'document-edit-symbolic');
        } else if (candidate && this.page === 'why') {
            card.heading = 'Why this guess?';
            card.body = items.filter(i => candidate.ids.includes(i.event_id))
                .map(i => i.origin_app + ' · ' + i.approved_label).join('\n');
            card.meta = 'Shared topic · ' + candidate.topic + ' · Unconfirmed';
            card.footer = [['guess', 'Back'], ['manage', 'Edit selection']];
            delete card.rows;
        } else if (candidate && this.page === 'guess') {
            card.heading = 'Possible connection';
            card.intro = candidate.question;
            if (candidate.resume)
                add('resume-' + candidate.resume, 'Resume activity');
            add('why', 'Why this guess?');
            add('together', 'Keep together');
            if (current)
                add('new', 'Start a separate activity');
            add('manage', 'Something else…');
            add('separate', 'Keep separate');
            add('later', 'Decide later');
            add('mute', 'Mute suggestions');
        } else {
            card.heading = 'Current activity';
            card.intro = current ? current.name || 'Untitled activity' : 'No activity selected.';
            card.meta = current?.place ? 'Last confirmed place · ' + current.place : '';
            card.note = current?.note;
            if (candidate)
                add('guess', 'Review a possible connection');
            add('switch', 'Switch activity');
            add('manage', 'Manage goals and evidence');
        }
        return card;
    }

    showQuestion(value) {
        this.question = value;
        this.rated = false;
        this.questionView = value.ticket && value.answer && value.reply ? 'review' : 'answer';
        this.page = 'question';
        this.revision++;
        this.pet.play(value.pending ? 'think' : 'curious');
        this.refresh();
    }

    _composerSpec(disabled = false) {
        if (!this.canAskInline())
            return null;
        return {hint: 'Ask something or leave a note…', disabled, clearDraft: Boolean(this._clearDraft)};
    }

    _sourceLabel(q) {
        const p = q?.reply?.provenance;
        if (p?.actual_writer && p.actual_writer !== 'off')
            return p.model + ' · ' + ({ollama:'On this device', nvidia:'NVIDIA', openrouter:'OpenRouter', custom:'OpenAI-compatible', gemini:'Google Gemini', claude:'Anthropic Claude'}[p.actual_writer]);
        if (!p)
            return q?.reply?.source === 'note' ? 'Built-in · Your note' : q?.ai ? 'AI answer' : null;
        if (q.reply?.state !== 'answered')
            return null;
        if (q.reply?.source === 'note')
            return 'Built-in · Your note';
        return 'Built-in';
    }

    questionCard() {
        const q = this.question;
        const card = {page: 'question', heading: q.ticket ? 'Review request' : 'Ask Doodle',
            immediate: true, pending: q.pending, intro: q.status, footer: [['cancel', 'Cancel']],
            privacy: this.privacyBadge()};
        if (q.pending) {
            card.composer = this._composerSpec(true);
            if (q.earlier)
                card.body = 'Earlier answer\n' + q.earlier;
            card.footer = [['stop-question', 'Stop']];
            return card;
        }
        if (q.refreshReview) {
            card.heading = 'Review request';
            card.intro = q.reply.message;
            card.preview = q.preview;
            if (q.reply.earlier_answer)
                card.body = 'Earlier answer\n' + q.reply.earlier_answer;
            card.footer = [['stop-question', 'Cancel'],
                ['retry-question', 'Refresh review', null, null, false, q.turnId]];
            return card;
        }
        card.footer = [['edit-question', 'Edit'], ['cancel', q.ticket ? 'Cancel' : 'Close']];
        // Phase 6 unified reply rendering for notes, general chat, drafts, blocked, review, retry.
        if (q.reply && !q.answer && this.questionView !== 'review') {
            const r = q.reply;
            const src = this._sourceLabel(q);
            card.heading = q.ticket ? 'Review request' :
                r.kind === 'note' || r.kind === 'note_confirm' ? 'Note' :
                r.kind === 'draft' ? 'Draft' :
                r.state === 'blocked' ? 'Setup needed' : 'Ask Doodle';
            card.intro = null;
            card.body = [
                r.message,
                r.qualification,
                r.next_step,
                r.earlier_answer ? 'Earlier answer: ' + r.earlier_answer : null,
            ].filter(Boolean).join('\n');
            card.meta = src || '';
            card.composer = this._composerSpec(false);
            const footer = [];
            if (q.sessionNoteId) {
                card.rows = [['keep-session-note', 'Save on this computer · up to seven days',
                    'document-save-symbolic', null, false, q.sessionNoteId]];
                footer.push(['remove-session-note', 'Remove this session note', null, null, false, q.sessionNoteId]);
            }
            if (q.noteDraft) {
                card.rows = [
                    ['save-session-note', 'Save note · This session', 'document-save-symbolic', null, false, q.noteDraft],
                    ['save-saved-note', 'Save note on this computer', 'document-save-as-symbolic', null, false, q.noteDraft],
                ];
            }
            if (q.ticket) {
                card.preview = q.preview;
                card.meta = [q.provider, q.model, q.endpoint,
                    q.provider === 'ollama' ? 'On this device' : 'Charges and logging possible. Cannot retract.'].join(' · ');
                footer.push(['send-gen', 'Send once', null, null, false, q.ticket]);
                footer.push(['stop-question', 'Cancel']);
            } else {
                if (r.retry_allowed)
                    footer.push(['retry-question', 'Retry', null, null, false, q.turnId || r.turn_id]);
                if (r.actions?.includes('use_builtin_once'))
                    footer.push(['builtin-once', 'Use built-in once']);
                if (r.actions?.includes('open_note_settings'))
                    footer.push(['note-settings', 'Note sharing']);
                if (r.actions?.includes('open_reminders'))
                    footer.push(['reminder-settings', 'Reminders']);
                if (r.actions?.includes('change_model') || r.actions?.includes('open_settings'))
                    footer.push(['open-settings', q.error ? 'Memory' : 'Answers']);
                footer.push(['cancel', 'Close']);
            }
            card.footer = footer;
            return card;
        }
        if (q.answer && this.questionView !== 'review') {
            const a = q.answer;
            const r = q.reply;
            card.heading = q.demo ? 'Fictional connection test' : q.summary ? 'Summary' : 'Ask Doodle';
            card.intro = null;
            if (this.questionView === 'answer') {
                if (r) {
                    const showAi = !r.provenance && q.ai && a.interpretation && !r.message.includes(a.interpretation);
                    card.body = [
                        r.message,
                        showAi ? 'AI interpretation\n' + a.interpretation : null,
                        r.qualification,
                        r.next_step,
                        r.earlier_answer ? 'Earlier answer\n' + r.earlier_answer : null,
                    ].filter(Boolean).join('\n');
                    if (q.choices?.length >= 2) {
                        card.rows = q.choices.map((item, i) =>
                            ['clarify-' + i, item.label, 'find-location-symbolic']);
                        if (q.choices.length === 2)
                            card.rows.push(['clarify-both', 'Both', 'view-list-symbolic']);
                    }
                    card.composer = this._composerSpec(false);
                    card.footer = [['why-question', 'How do you know?']];
                    card.meta = this._sourceLabel(q);
                    if (r.retry_allowed && !q.ticket)
                        card.footer.push(['retry-question', 'Retry', null, null, false, q.turnId]);
                    if (r.actions?.includes('use_builtin_once'))
                        card.rows = [['builtin-once', 'Use built-in once', 'document-open-symbolic']];
                    if (r.actions?.includes('open_note_settings'))
                        card.footer.push(['note-settings', 'Note sharing']);
                    if (r.actions?.includes('open_reminders'))
                        card.footer.push(['reminder-settings', 'Reminders']);
                    if (r.actions?.includes('change_model'))
                        card.footer.push(['open-settings', 'Change model']);
                    if (q.interpret && !r.provenance)
                        card.footer.push(['interpret-question', 'Interpret']);
                    if (q.ticket) {
                        card.footer.push(['review-question', 'Review']);
                        card.meta = 'Review before sending to ' + q.provider + '.';
                    } else {
                        card.footer.push(['cancel', 'Close']);
                    }
                } else {
                    card.intro = q.scope;
                    const brief = !q.measurement && !q.overview && this.owner._phase?.settings?.get_boolean?.('brief-answers') && a.interpretation;
                    card.body = [brief ? null : 'Local evidence · ' + a.fact,
                        a.interpretation && (q.ai ? 'AI interpretation' : 'Local interpretation') +
                        '\n' + a.interpretation, brief ? 'Supporting observations under Why?' : null,
                        a.suggestion && 'Possible next step\n' + a.suggestion,
                        a.fallback].filter(Boolean).join('\n');
                    card.footer = [['why-question', 'Why?'], ['details-question', 'Details'], ['edit-question', 'Edit']];
                    if (q.interpret)
                        card.footer = [['why-question', 'Why?'], ['interpret-question', 'Interpret'], ['edit-question', 'Edit']];
                    if (q.ticket)
                        card.footer.push(['review-question', 'Review']);
                    else
                        card.footer.push(['cancel', 'Close']);
                    if (q.duration && a.fact)
                        card.body = ['Local evidence · ' + a.fact, a.interpretation, a.fallback].filter(Boolean).join('\n');
                    if (q.ticket)
                        card.meta = 'Local answer · Review before sending to ' + q.provider + '.';
                }
            } else {
                card.heading = this.questionView === 'why' ? (r ? 'How do you know?' : 'Why?') :
                    (r ? 'Technical details' : 'Details');
                card.body = this.questionView === 'why' ?
                    [a.explanation, ...q.facts, a.retrieval, a.reasoning, a.fallback, ...(q.details ?? []).filter(x => x.includes('embedded'))].filter(Boolean).join('\n') || a.fact :
                    q.details.join('\n');
                card.footer = [['answer-question', 'Back'], ['cancel', 'Close']];
                if (this.questionView === 'details' && !q.demo && !q.ticket &&
                    this.owner._phase?.settings?.get_boolean?.('count-feedback')) {
                    if (this.rated)
                        card.meta = 'Rating saved on this device';
                    else
                        card.footer.splice(1, 0, ['rate-up', 'Helpful'], ['rate-down', 'Not helpful']);
                }
                if (this.questionView === 'why' && q.members?.length) {
                    card.intro = q.scope + ' · Local matches only. Changes close any pending review.';
                    card.rows = q.members.map((m, i) => ['adjust-' + i,
                        (m.included ? 'Exclude ' : 'Include ') + m.label + '\n' +
                        new Date(m.at * 1000).toLocaleString() + ' · ' + m.reason +
                        ' · ' + Math.round(m.seconds) + ' s included of ' + Math.round(m.recorded ?? m.seconds) + ' s recorded' +
                        (m.additional ? ' · adds ' + m.additional + ' s' : ''),
                        m.included ? 'list-remove-symbolic' : 'list-add-symbolic', null, false, q.revision]);
                    const possible = q.members.findIndex(m => m.possible);
                    if (possible >= 0)
                        card.rows.unshift(['separate-' + possible, 'Keep separate · ' + q.members[possible].label,
                            'list-remove-symbolic', null, false, q.revision]);
                }
                if (this.questionView === 'why' && q.canUndo && card.rows)
                    card.rows.unshift(['undo-adjust', 'Undo last change', 'edit-undo-symbolic', null, false, q.revision]);
                if (this.questionView === 'why')
                    card.footer.splice(1, 0, ['details-question', 'Technical details']);
            }
            return card;
        }
        if (q.ticket) {
            if (q.answer) {
                card.intro = q.demo ? 'Fictional connection test' : (q.scope ?? 'Selected observations') + ' · ' + (q.review ?? q.facts).length + ' to send';
                card.footer[0] = ['answer-question', 'Back'];
                if (q.reply) {
                    card.footer = [['stop-question', 'Cancel']];
                    if (q.reply.earlier_answer)
                        card.body = 'Earlier answer\n' + q.reply.earlier_answer;
                }
            }
            card.intro += '\n' + q.provider + ' · ' + q.model + '\n' + q.endpoint + '\n' + q.question +
                (q.provider === 'ollama' ? '\nLocal Ollama only.' :
                    '\nHosted · checks catalogue and sends once. Charges and logging possible. Cannot retract.');
            card.rows = (q.review ?? q.facts).map((line, i) => ['exclude-' + i, 'Exclude ' + line, 'list-remove-symbolic', null, false, q.ticket]);
            if (q.expires)
                card.intro += '\nExpires ' + new Date(q.expires * 1000).toLocaleTimeString();
            card.preview = q.preview;
            card.footer.push(['send-question', 'Send once', null, null, false, q.ticket]);
        } else {
            card.body = q.reply?.message || q.facts?.join('\n');
            if (q.reply?.next_step)
                card.meta = q.reply.next_step;
            else if (q.suggestion)
                card.meta = 'AI suggestion · Why?\n' + q.suggestion;
            card.composer = this._composerSpec(false);
        }
        return card;
    }

    resumeCard(data, why) {
        this.reviewedRef = data.reminderRef;
        const preferences = [];
        if (data.longer && !data.quick)
            preferences.push(['longer', 'Give me longer · save ' + data.longer + ' min', 'alarm-symbolic']);
        if (['goal','mark'].includes(data.scope))
            preferences.push(['mute-work', 'Mute this ' + data.scope + ' for this session', 'notifications-disabled-symbolic']);
        if (data.away) {
            const time = data.seconds >= 60 ? Math.floor(data.seconds/60) + ' active minutes' :
                data.seconds + ' active seconds';
            this.resume = data.ok ? {
                page:'resume', heading:'Want to see where you left off?', immediate:true,
                rows:[['review','Review','document-open-symbolic'],['working','Still working on this','emblem-ok-symbolic'],['break','Taking a break · ' + (data.quick ? '30 s' : '30 min'),'alarm-symbolic'],
                    ['dismiss','Dismiss','window-close-symbolic'], ...preferences],
                footer:[['disable','Check in while away → Off']],
            } : {
                page:'resume', heading:'Where you left off', immediate:true,
                intro:data.window ? 'Your marked window.' : data.marked ? 'You marked ' + data.place + '.' :
                    'You linked this item to your current goal.',
                note:data.note || null,
                meta:why ? (data.window ? 'You marked a window' : data.marked ? 'You marked a tab' :
                    'You linked a tab') + ' and identified this activity as separate. ' + time +
                    ' away' + (data.quick ? ' in Quick test.' : '.') : null,
                footer:[['why','Why?'],['ask-about-reminder','Ask about this'],['close','Close']],
            };
            return this.go('resume');
        }
        this.resume = data.ok ? {
            page:'resume', heading:'Want to see where you left off?', immediate:true,
            rows:[['review','Review','document-open-symbolic'],['later','Later','alarm-symbolic'],
                ['dismiss','Dismiss','window-close-symbolic'], ...preferences],
            footer:[['disable','Help me resume → Off']],
        } : {
            page:'resume', heading:'Where you left off', immediate:true,
            intro:data.window ? 'Marked window · ' + data.place : data.marked ? 'You marked ' + data.place + '.' : 'You linked this item to your current goal.',
            note:data.note || null,
            meta:why ? (data.window ? 'You returned to the same window and title (tab unverified)' : data.marked ? 'You marked this tab earlier' : 'You linked this tab earlier') +
                (data.quick ? ' and returned after at least 15 active seconds elsewhere in Quick test.' :
                    ' and returned after at least ' + (data.minutes ?? 10) + ' active minutes elsewhere.') : null,
            footer:[['why','Why?'],['ask-about-reminder','Ask about this'],['close','Close']],
        };
        this.go('resume');
    }

    clear(cancel = false, animate = false) {
        if (this.resume) {
            this.resume = this.page = null;
            this.owner._phase?.cancelReturn?.();
        }
        if (this.question)
            this.owner._phase?.stopQuestion();
        this.question = null;
        this.lastRecallEvent = this.reminderRef = null;
        this._clearDraft = false;
        this.stopPrompt();
        this.state = null;
        const review = this.review;
        this.owner._cancelEarlier?.();
        this.revision++;
        this.page = this.previous = this.beforeReview = this.review = this.work = this.history = this.message = null;
        this.bubble.dismiss(animate);
        this.pet.endReaction();
        if (cancel && review)
            this.owner._cancelReview(review);
    }

    open(message = null) {
        this.clear(true);
        this.message = message;
        this.go('recall');
        this.owner._phase?.activity?.({action: 'list'});
    }

    go(page) {
        this.owner._cancelEarlier?.();
        this.page = page;
        const revision = ++this.revision;
        this.history = null;
        this.refresh();
        const mood = {checkin: 'welcome', guess: 'curious', why: 'think', switch: 'focus', last: 'curious', marked: 'focus', recall: 'welcome', more: 'curious',
            example: 'welcome', ai: 'curious', review: 'focus', result: 'welcome'}[page];
        if (mood)
            this.pet.play(mood);
        if (['recall', 'local'].includes(page) && !this.message)
            this.owner._earlier?.(history => {
                if (revision === this.revision) {
                    this.history = history;
                    this.refresh();
                }
            });
    }

    action(key, target) {
        if (!this.page)
            return;
        const owner = this.owner;
        if (key === 'close')
            return this.clear(true, true);
        if (key === 'ask-about-reminder') {
            const anchor = this.reviewedRef;
            if (!anchor)
                return this.clear(true);
            this.clear(true);
            this.reminderRef = anchor;
            this.showQuestion({status: 'Ask about the activity you just reviewed.'});
            return this.bubble.focusComposer?.();
        }
        if (this.page === 'resume' && key === 'back')
            return this.clear();
        if (this.page === 'resume')
            return this.owner._phase.returnAction(key);
        if (key === 'submit-question')
            return this.submitQuestion(target);
        if (key === 'example')
            return this.go('example');
        if (key === 'full-answer') {
            owner._phase.focusQuestion = true;
            return owner._phase.open();
        }
        if (key === 'note-settings' || key === 'reminder-settings') {
            const phase = owner._phase;
            phase[key === 'note-settings' ? 'focusNotes' : 'focusReminders'] = true;
            return phase.open();
        }
        if (key === 'open-settings') {
            const answers = Boolean(this.question) && !this.question?.error;
            this.clear(true);
            if (owner._phase)
                owner._phase[answers ? 'focusAnswers' : 'focusMemory'] = true;
            return owner._phase?.open?.();
        }
        if (key === 'view-history') {
            this.clear(true);
            return owner._phase?.openHistory?.();
        }
        if (key === 'ask' || key === 'edit-question') {
            if (this.canAskInline())
                return this.openAsk(true);
            return owner._phase.askDoodle();
        }
        if (this.question) {
            if (key === 'stop-question')
                return owner._phase.question({action: 'stop'});
            if (key === 'retry-question')
                return owner._phase.question({action: 'retry', turnId: target || this.question.turnId, attemptId: this.question.attemptId});
            if (key === 'keep-session-note' && target && target === this.question.sessionNoteId)
                return owner._phase.question({action: 'note-save-saved', note_id: target, fromBubble: true});
            if (key === 'remove-session-note' && target && target === this.question.sessionNoteId)
                return owner._phase.question({action: 'note-delete-session', note_id: target, fromBubble: true});
            if (key === 'save-session-note' && target)
                return owner._phase.question({action: 'note-save-session', text: target, fromBubble: true});
            if (key === 'save-saved-note' && target)
                return owner._phase.question({action: 'note-save-saved', text: target, fromBubble: true});
            if (key === 'send-gen' && target && target === this.question.ticket)
                return owner._phase.question({action: 'confirm-gen', ticket: target});
            if (key === 'builtin-once' && this.question.reply?.turn_id)
                return owner._phase.question({action: 'retry', turnId: this.question.turnId, attemptId: this.question.attemptId, forceBuiltinOnce: true});
            if (key === 'cancel' && this.question.sending)
                return owner._phase.question({action:'abort'});
            if (key === 'clarify-both' && this.question.choices?.length === 2)
                return this.submitQuestion('both');
            if (key.startsWith('clarify-') && this.question.choices) {
                const choice = this.question.choices[Number(key.slice(8))];
                if (choice?.question)
                    return this.submitQuestion(choice.question);
                return;
            }
            const ticket = this.question.ticket;
            if (key === 'rate-up' || key === 'rate-down') {
                const settings = owner._phase?.settings;
                if (!this.rated && !ticket && this.question.answer && !this.question.demo &&
                    this.questionView === 'details' && settings?.get_boolean?.('count-feedback')) {
                    const counter = key === 'rate-up' ? 'useful-count' : 'unhelpful-count';
                    this.rated = settings.set_uint(counter, Math.min(0xffffffff, settings.get_uint(counter) + 1));
                    this.refresh();
                }
                return;
            }
            if (key === 'back' && this.questionView !== 'answer') {
                this.questionView = 'answer';
                return this.refresh();
            }
            if (this.question.answer && (['why-question', 'details-question', 'answer-question'].includes(key) ||
                (key === 'review-question' && ticket))) {
                this.questionView = key.split('-')[0];
                return this.refresh();
            }
            if (key === 'interpret-question' && this.question.interpret)
                return owner._phase.question({action: 'interpret'});
            if (key === 'send-question' && ticket && target === ticket)
                return owner._phase.question({action: 'confirm', ticket});
            if (key === 'undo-adjust' && target && target === this.question.revision)
                return owner._phase.question({action: key, revision: target});
            if (key.startsWith('separate-') && target && target === this.question.revision)
                return owner._phase.question({action: 'adjust', revision: target, index: Number(key.slice(9)), keepSeparate: true});
            if (key.startsWith('adjust-') && target && target === this.question.revision)
                return owner._phase.question({action: 'adjust', revision: target, index: Number(key.slice(7))});
            if (key.startsWith('exclude-') && ticket && target === ticket)
                return owner._phase.question({action: 'exclude', ticket, index: Number(key.slice(8))});
            return this.clear(true);
        }
        if (key === 'activities')
            return this.activities('activity');
        if (this.state)
            return this.chooseActivity(key);
        if (key === 'back' || key === 'cancel') {
            if (this.review) {
                const review = this.review;
                this.review = null;
                this.pet.endReaction();
                const pending = this.page === 'pending';
                owner._cancelReview(review);
                return this.go(pending ? 'cancelled' : this.beforeReview || 'ai');
            }
            if (this.page === 'example')
                return this.go('recall');
            if (this.page === 'more')
                return this.go(this.previous || 'recall');
            return this.clear(true, true);
        }
        if (key === 'more')
            this.previous = this.page;
        if (key === 'mark' || key === 'unmark') {
            this.work = {key, target};
            if (!owner._workAction(key, target)) {
                this.work = null;
                this.refresh();
            }
            return;
        }
        if (key === 'ai' && owner._phase?.question)
            return owner._phase.question({action: 'search', question: 'Summarize today', fromBubble: true});
        if (key === 'review' && owner._phase?.question)
            return owner._phase.question({action: 'summary'});
        if (key === 'review') {
            if (owner._busy || owner._pending || !owner._view || this.review)
                return;
            this.beforeReview = this.page;
            this.review = {generation: owner._generation, session: owner._view.session};
            this.go('review');
            owner._phase.act('preview', {demo: false});
            return;
        }
        if (key === 'confirm') {
            if (!this.review || this.page !== 'review' || !target ||
                target !== this.review.ticket || target !== owner._view?.model?.ticket ||
                owner._busy || owner._pending || owner._view.session !== this.review.session ||
                owner._generation !== this.review.generation)
                return;
            this.go('pending');
            this.pet.endReaction();
            this.pet.thinking(true);
            owner._phase.act('confirm', {ticket: target});
            return;
        }
        this.message = null;
        this.go(key);
    }

    // Called only after the extension has checked owner, session, generation and sequence.
    accept(action, view) {
        if (!this.page)
            return;
        if (this.work && action === this.work.key) {
            const ok = action === 'mark' ? view.mark?.event_id === this.work.target : !view.mark;
            this.work = null;
            return this.go(ok ? (action === 'mark' ? 'saved' : 'removed') : 'marked');
        }
        if (!this.review) {
            if (this.page === 'result' && !view.model?.stage)
                this.go('stale');
            return;
        }
        const model = view.model;
        if (action === 'preview' && !this.review.ticket && model?.ticket && model.preview) {
            this.review.ticket = model.ticket;
            return;
        }
        if (this.page === 'pending' && (action === 'confirm' || action === 'recall')) {
            if (model?.pending)
                return;
            this.pet.endReaction();
            this.review = null;
            return this.go(model?.stage ? 'result' : action === 'confirm' ? 'error' : 'stale');
        }
        if (action === 'recall' && model?.ticket && model.ticket === this.review.ticket)
            return;
        this.review = null;
        this.pet.endReaction();
        this.go(action === 'preview' && !model?.ticket ? 'error' : 'stale');
    }

    invalidate() {
        if (this.question?.independent || this.question?.pending || this.question?.frozenActivity)
            return;
        if (this.resume || this.question || this.state || this.promptTimer)
            return this.clear();
        this.work = this.history = null;
        this.owner._cancelEarlier?.();
        if (this.review || ['result', 'ai', 'error'].includes(this.page)) {
            this.review = null;
            this.pet.endReaction();
            this.go('stale');
        }
    }

    refresh() {
        if (!this.page)
            return;
        if (this.resume)
            return this.bubble.show(this.resume);
        if (this.question) {
            const answer = this.questionCard();
            if (answer.body?.length > 300 && !answer.preview && !answer.pending)
                answer.rows = [...(answer.rows ?? []), ['full-answer', 'Read in window', 'document-open-symbolic']];
            return this.bubble.show(answer);
        }
        if (this.state)
            return this.bubble.show(this.activityCard());
        const o = this.owner, v = o._view, m = v?.model;
        const remove = Boolean(v?.mark);
        const target = (v?.mark ?? v?.current)?.event_id;
        const work = remove ? ['unmark', 'Remove marker', 'edit-clear-symbolic', 'gold'] : actions[3];
        const eligible = remove ? o._canRemove() : o._canMark?.();
        const busy = o._busy || o._pending || !v || m?.pending || v?.current?.selection === 'pending';
        const page = this.page;
        const more = ['more', 'More'];
        const review = ['review', 'Review', null, null, busy];
        const local = ['local', 'Local recall'];
        const card = {page, footer: [more], privacy: this.privacyBadge()};
        if (page === 'example') {
            card.heading = 'Example walkthrough';
            card.back = card.immediate = true;
            card.example = 'Example only · nothing is recorded or saved.';
            card.body = 'You saved Balcony Garden with a note: “Check how often to water the seedlings.”\n\nLater you could ask “Where was I?” or “What was I going to check?”';
            card.footer = [['recall', 'Back'], ['open-settings', 'Choose what to remember']];
        } else if (page === 'more') {
            card.heading = 'More';
            card.back = true;
            card.footer = o._phase?.activity ? [['activities', 'Current activity']] : [];
            if (o._phase?.askDoodle)
                card.footer.push(['ask', 'Ask Doodle']);
            card.rows = (o._phase?.question ? actions.slice(0, 5) : actions).map((item, i) => i === 3 ? [...work, !eligible, target] :
                i === 5 ? [...item, busy] : item);
        } else if (page === 'review' || page === 'pending') {
            card.heading = page === 'pending' ? 'AI summary' : 'Review summary';
            card.back = card.immediate = true;
            card.footer = [['cancel', 'Cancel']];
            if (page === 'pending') {
                card.body = 'Waiting for the provider…';
                card.pending = true;
            } else if (this.review?.ticket && this.review.ticket === m?.ticket) {
                card.body = m.status + '\n' + m.model + (m.demo ?
                    '\nRemote · fictional examples only. Requests may be logged. Sending cannot be undone.' :
                    '\nLocal · approved session topics may be sensitive.');
                card.preview = m.preview;
                card.footer.push(['confirm', 'Send once', null, null, busy, m.ticket]);
            } else {
                card.body = 'Preparing the request for review…';
            }
        } else if (['ai', 'result', 'error', 'stale', 'cancelled'].includes(page)) {
            const result = resultCard(m);
            if (result && ['ai', 'result'].includes(page)) {
                Object.assign(card, result);
                card.composer = this._composerSpec(false);
            } else {
                card.heading = 'Summary';
                card.immediate = true;
                card.body = page === 'cancelled' ? 'Cancelled. A request already sent cannot be retracted.' :
                    page === 'stale' ? 'Context changed. Review a fresh request.' :
                    !v ? 'Start remembering to review a summary.' :
                    m?.pending ? 'A request is already in progress.' :
                    (m?.stage || page === 'error') ? m?.status || 'Review unavailable.' :
                    'No summary yet. Review the exact request before sending.';
                card.footer = page === 'ai' ? [more, review] : [local, review];
            }
        } else if (page === 'removed') {
            card.heading = 'Marker removed';
            card.body = 'Your activity history is unchanged.';
            card.composer = this._composerSpec(false);
        } else if (page === 'recall' && this.isFirstUse() && !this.message) {
            card.heading = 'Hi, I’m Doodle';
            card.immediate = true;
            card.body = 'Hi, I’m Doodle. What would you like to remember?';
            card.composer = this._composerSpec(false);
            card.footer = [['example', 'Try an example'], ['open-settings', 'Memory']];
        } else {
            Object.assign(card, recallCard(page === 'saved' ? 'marked' : page, v, this.history));
            const goal = o._phase?.goal;
            if (goal && ['recall', 'local'].includes(page)) {
                if (v?.current && !v.mark && !v.previous && !this.history?.last && !this.history?.marked) {
                    const last = recallCard('last', v);
                    Object.assign(card, last, {heading: card.heading});
                }
                card.goal = (goal.state === 'paused' ? 'Paused · ' : '') + (goal.name || 'Untitled activity');
                if (goal.place)
                    card.meta = [card.meta, 'Last confirmed place · ' + goal.place].filter(Boolean).join('\n');
                card.note = goal.note || card.note;
            }
            if (page === 'local')
                card.heading = 'Local recall';
            if (page === 'saved' && v?.mark)
                card.heading = 'Saved for later';
            if (this.message)
                card.body = this.message;
            else if (!v && !this.history && !this.owner._owner && this.owner._status)
                card.body = this.owner._status.text;
            if (['recall', 'local', 'marked', 'last', 'saved'].includes(page)) {
                card.composer = this._composerSpec(false);
                const displayed = page === 'last' ? v?.current : page === 'marked' || page === 'saved' ? v?.mark :
                    v?.mark ?? v?.previous ?? null;
                this.lastRecallEvent = displayed?.event_id ?? null;
            }
            if (!v && page === 'recall' && !this.message) {
                if (o._phase?.recording?.())
                    card.footer = [['view-history', 'View history'], more];
                else if (o._phase?.open)
                    card.footer = [['open-settings', 'Choose what to remember'], more];
            } else if (page === 'marked' && eligible) {
                card.footer.push([...work, false, target]);
            } else if (['recall', 'local'].includes(page) && v && !v.mark && eligible && !this.history) {
                card.footer.push([...work, false, target]);
            } else if (['recall', 'local'].includes(page) && v?.mark?.note) {
                card.footer.push(['marked', 'Show my note']);
            }
        }
        this.bubble.show(card);
    }
}
