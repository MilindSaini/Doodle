// Presentation only. Snapshot ownership, sequencing and consent stay with Companion2.
const actions = [
    ['last', 'Last observed place', 'document-open-recent-symbolic'],
    ['marked', 'Marked work', 'bookmark-new-symbolic', 'gold'],
    ['recall', 'Where was I?', 'find-location-symbolic'],
    ['mark', 'Mark work', 'bookmark-new-symbolic', 'gold'],
    ['ai', 'AI summary', 'starred-symbolic', 'mint'],
    ['review', 'Review AI summary…', 'document-properties-symbolic', 'mint'],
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
        return {heading, body: marked ? 'You haven’t marked any work yet.' :
            last ? 'There’s no current permitted observation.' :
            view ? 'No earlier place observed yet. Mark your work to find it here.' :
                'Observation is paused.', immediate: true};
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
        row.monitor && 'Display ' + row.monitor, row.workspace && 'Workspace ' + row.workspace];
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

    clear(cancel = false, animate = false) {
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
    }

    go(page) {
        this.owner._cancelEarlier?.();
        this.page = page;
        const revision = ++this.revision;
        this.history = null;
        this.refresh();
        const mood = {last: 'curious', marked: 'focus', recall: 'welcome', more: 'curious',
            ai: 'curious', review: 'focus', result: 'welcome'}[page];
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
        if (key === 'back' || key === 'cancel') {
            if (this.review) {
                const review = this.review;
                this.review = null;
                this.pet.endReaction();
                const pending = this.page === 'pending';
                owner._cancelReview(review);
                return this.go(pending ? 'cancelled' : this.beforeReview || 'ai');
            }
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
        if (key === 'review') {
            if (owner._busy || owner._pending || !owner._view || this.review)
                return;
            this.beforeReview = this.page;
            this.review = {generation: owner._generation, session: owner._view.session};
            this.go('review');
            owner._phase.act('preview', {demo: 'auto'});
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
        const o = this.owner, v = o._view, m = v?.model;
        const remove = Boolean(v?.mark);
        const target = (v?.mark ?? v?.current)?.event_id;
        const work = remove ? ['unmark', 'Remove work', 'edit-clear-symbolic', 'gold'] : actions[3];
        const eligible = remove ? o._canRemove() : o._canMark?.();
        const busy = o._busy || o._pending || !v || m?.pending || v?.current?.selection === 'pending';
        const page = this.page;
        const more = ['more', 'More'];
        const review = ['review', 'Review', null, null, busy];
        const local = ['local', 'Local recall'];
        const card = {page, footer: [more]};
        if (page === 'more') {
            card.heading = 'More';
            card.back = true;
            card.footer = [];
            card.rows = actions.map((item, i) => i === 3 ? [...work, !eligible, target] :
                i === 5 ? [...item, busy] : item);
        } else if (page === 'review' || page === 'pending') {
            card.heading = page === 'pending' ? 'AI summary' : 'Review AI summary';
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
            } else {
                card.heading = 'AI summary';
                card.immediate = true;
                card.body = page === 'cancelled' ? 'Cancelled. A request already sent cannot be retracted.' :
                    page === 'stale' ? 'Context changed. Review a fresh request.' :
                    !v ? 'Start an observation session to review a request.' :
                    m?.pending ? 'A request is already in progress.' :
                    (m?.stage || page === 'error') ? m?.status || 'Review unavailable.' :
                    'No verified summary yet. Review the exact request before sending.';
                card.footer = page === 'ai' ? [more, review] : [local, review];
            }
        } else if (page === 'removed') {
            card.heading = 'Work marker removed';
            card.body = 'Your activity history is unchanged.';
        } else {
            Object.assign(card, recallCard(page === 'saved' ? 'marked' : page, v, this.history));
            if (page === 'local')
                card.heading = 'Local recall';
            if (page === 'saved' && v?.mark)
                card.heading = 'Work marked';
            if (this.message)
                card.body = this.message;
            else if (!v && !this.history && !this.owner._owner && this.owner._status)
                card.body = this.owner._status.text;
            if (page === 'marked' && eligible)
                card.footer.push([...work, false, target]);
        }
        this.bubble.show(card);
    }
}
