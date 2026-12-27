"""Opt-in real local BGE replay for Doodle 6.6.1 everyday scenarios.

Usage:
    /usr/bin/python3 -B -m tests.everyday_acceptance -v

Never substitutes fake embeddings or keyword fallback when BGE is required.
Uses temporary SQLite stores, an empty live session for archive runs, and
only fictional observations from tests/fixtures/everyday-661.json.
"""
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from companion import bge_worker, configuration as cfg, history as history_mod, hybrid_worker
from companion.service import Service
from doodle_memory import store as store_mod
from doodle_memory.store import History
from gi.repository import Gio, GLib
import manage

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'everyday-661.json'


def load_fixture():
    data = json.loads(FIXTURE.read_text(encoding='utf-8'))
    assert data['schema'] == 'doodle-everyday-661-v1'
    return data


def _make_settings(tmp_dir, *, backend='bge'):
    Path(tmp_dir, 'gschemas.compiled').write_bytes(manage.package()[manage.COMPILED])
    source = Gio.SettingsSchemaSource.new_from_directory(tmp_dir, None, False)
    schema = source.lookup('org.gnome.shell.extensions.where-was-i.privacy', False)
    settings = Gio.Settings.new_full(schema, Gio.memory_settings_backend_new(), None)
    settings.set_boolean('history', True)
    settings.set_boolean('history-titles', True)
    settings.set_boolean('history-notes', False)
    settings.set_boolean('all-apps', False)
    settings.set_string('hybrid-backend', backend)
    settings.set_string('hybrid-reasoning', 'off')
    settings.set_boolean('hybrid-sharing', False)
    settings.set_boolean('hybrid-summaries', False)
    return settings


def _seed_case(service, case, data, app_ids, *, start_dt):
    writer = service.archive.writer
    session = writer.begin()
    cursor = start_dt
    pos_to_ref = {}
    for pos, (title, secs, app_name) in enumerate(
            zip(case['titles'], case['seconds'], data['apps']), start=1):
        app_id = app_ids[app_name]
        event = dict(
            category='TextEditor',
            app_id=app_id,
            app=app_name,
            event_id=f'{case["id"].lower()}-{pos}',
            title=title,
            at=cursor.isoformat(),
            seconds=secs,
            activity='foreground',
        )
        ok = writer.submit(session, event, permission='title', save_titles=True)
        if not ok:
            raise AssertionError(f'Failed to seed {case["id"]} pos {pos}')
        pos_to_ref[pos] = store_mod._ref(session, f'{case["id"].lower()}-{pos}', int(cursor.timestamp()))
        cursor += timedelta(seconds=secs)
    writer.request('flush').result(5)
    # Build an accurate pos -> ref mapping via the real History reader.
    collected = []
    def collect(stream):
        rows = list(stream)
        collected.extend(rows)
        return [], None, {}, []
    writer.request('hybrid_rows', first=start_dt.date().isoformat(),
                   last=start_dt.date().isoformat(), marked=False, goal=None,
                   duration=True, select=collect).result(5)
    title_to_pos = {t: i for i, t in enumerate(case['titles'], start=1)}
    mapping = {}
    ref_to_pos = {}
    for r in collected:
        if r.get('activity') != 'foreground':
            continue
        p = title_to_pos.get(r['title'])
        if p is not None:
            ref = r.get('id')
            mapping[p] = ref
            ref_to_pos[ref] = p
    if set(mapping) != {1, 2, 3, 4, 5}:
        raise AssertionError(f'Expected 5 seeded visits, got {mapping}')
    return mapping, ref_to_pos


def _extract_positions(reply, ref_to_pos):
    accepted = []
    possible = []
    members = reply.get('members')
    corpus_refs = (reply.get('reply') or {}).get('evidence_refs') or []
    if members:
        # Match members against ref_to_pos via title order fallback? No, prefer exact refs.
        pass
    for ref in corpus_refs:
        if ref in ref_to_pos:
            accepted.append(ref_to_pos[ref])
    return sorted(set(accepted)), sorted(set(possible))


def _exact_positions(reply, service, ref_to_pos, at_to_pos):
    """Map authoritative service refs (never title strings alone) back to fixture positions."""
    accepted, possible = set(), set()
    prior = getattr(service.hybrid, 'prior', None) or {}
    resolved = prior.get('resolved')
    if resolved is not None and not getattr(resolved, 'ambiguous', False):
        accepted = {ref_to_pos[r] for r in resolved.accepted if r in ref_to_pos}
        possible = {ref_to_pos[r] for r in resolved.possible if r in ref_to_pos}
        return sorted(accepted), sorted(possible)
    if resolved is not None:
        possible = {ref_to_pos[r] for r in resolved.possible if r in ref_to_pos}
    members = reply.get('members') or []
    for m in members:
        pos = at_to_pos.get(int(m['at'])) if 'at' in m else None
        if pos is None:
            continue
        if m.get('included'):
            accepted.add(pos)
        elif m.get('possible'):
            possible.add(pos)
    if not accepted and not members:
        for ref in (reply.get('reply') or {}).get('evidence_refs') or []:
            if ref in ref_to_pos:
                accepted.add(ref_to_pos[ref])
    return sorted(accepted), sorted(possible)


def run_sequence(case, data, seq_name, *, backend='bge', shuffle_apps=None, seconds_override=None):
    """Run one cold conversation sequence for one case on a fresh isolated Service."""
    clock_dt = datetime.fromisoformat(data['clock'])
    start_dt = datetime.fromisoformat(data['start'])
    day_str = clock_dt.date().isoformat()
    if seconds_override is not None:
        case = {**case, 'seconds': list(seconds_override)}
    if shuffle_apps is not None:
        data = {**data, 'apps': list(shuffle_apps)}
    app_names = list(dict.fromkeys(data['apps']))
    app_ids = {name: f'local.fixture.{name.casefold()}.desktop' for name in app_names}

    class FakeBus:
        def register_object(self, *a, **k): return 1
        def unregister_object(self, *a, **k): pass
        def emit_signal(self, *a, **k): pass

    title_to_pos = {t: i for i, t in enumerate(case['titles'], start=1)}
    fake_date = type('FakeDate', (date,), {'today': classmethod(lambda cls: clock_dt.date())})
    fake_dt = type('FakeDatetime', (datetime,), {
        'now': classmethod(lambda cls, tz=None: clock_dt.astimezone(tz) if tz else clock_dt.replace(tzinfo=None)),
    })

    worker_launches = 0
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        settings = _make_settings(tmp, backend=backend)
        reg = lambda app_id, *_: 'titles' if app_id in app_ids.values() else 'ignore'
        with (patch.dict('os.environ', {'XDG_CONFIG_HOME': tmp}),
              patch('companion.adapters.registered', side_effect=reg),
              patch.object(history_mod, 'preferences', return_value=settings),
              patch.object(history_mod, 'date', fake_date),
              patch('companion.hybrid.date', fake_date),
              patch('companion.hybrid.datetime', fake_dt),
              patch('companion.inference.request', side_effect=AssertionError('No network allowed')),
              patch('companion.credentials.lookup', side_effect=AssertionError('No credentials allowed')),
              patch('gi.repository.Gio.bus_watch_name_on_connection', return_value=1)):
            bus = FakeBus()
            cfg.save(cfg.defaults())
            settings.set_value(
                'permissions', GLib.Variant('a{ss}', {aid: 'titles' for aid in app_ids.values()}))
            service = Service(bus, history_root=Path(tmp) / 'history')
            service.owner = ':1.1'
            service.archive.local_time = lambda: clock_dt.replace(tzinfo=None)
            # Wait for writer reconcile.
            deadline = time.monotonic() + 5
            while service.archive.cleaning and time.monotonic() < deadline:
                GLib.MainContext.default().iteration(False)
                time.sleep(0.01)
            mapping, ref_to_pos = _seed_case(service, case, data, app_ids, start_dt=start_dt)
            at_to_pos = {}
            cur_dt = start_dt
            for pos, secs in enumerate(case['seconds'], start=1):
                at_to_pos[int(cur_dt.timestamp())] = pos
                cur_dt += timedelta(seconds=secs)
            # Keep live session deliberately empty (only start/stop metadata, zero visits).
            service.timeline.dispatch(dict(version=2, op='start', mode='titles',
                                           permissions={aid: 'titles' for aid in app_ids.values()}))

            def run_worker(module, payload, callback, timeout):
                nonlocal worker_launches
                worker_launches += 1
                out = hybrid_worker.rank(payload)
                callback(out)

            service.hybrid.worker.start = run_worker
            # Check worker really ran BGE (no fallback allowed!).
            def ask(question, **extra):
                out = []
                t = service.timeline
                req = dict(op='hybrid', action='search', question=question,
                           englishVersion=1, session=t.session, generation=t.generation,
                           first=day_str, last=day_str, **extra)
                t0 = time.monotonic()
                service.hybrid.request(req, out.append)
                end_t = time.monotonic() + 20
                while not out and time.monotonic() < end_t:
                    GLib.MainContext.default().iteration(False)
                    time.sleep(0.005)
                if not out:
                    raise TimeoutError(f'No reply for {question}')
                ms = (time.monotonic() - t0) * 1000
                reply = out[0]
                retrieval = (reply.get('answer') or {}).get('retrieval', '')
                fallback = (reply.get('answer') or {}).get('fallback', '')
                accepted, possible = _exact_positions(reply, service, ref_to_pos, at_to_pos)
                secs = (reply.get('measurement') or {}).get('seconds')
                return dict(
                    question=question,
                    retrieval=retrieval,
                    fallback=fallback,
                    accepted=accepted,
                    possible=possible,
                    seconds=secs,
                    ambiguous=reply.get('ambiguous', False),
                    ms=round(ms, 1),
                    reply_msg=(reply.get('reply') or {}).get('message', ''),
                )

            turns = {
                'cold_named': [case['named'], data['first'], data['followup']],
                'cold_paraphrase': [case['paraphrase'], data['followup']],
                'broad_to_named': [data['broad'], data['followup'], case['named'], data['first'], data['followup']],
                'named_to_broad': [case['named'], data['broad'], data['followup']],
            }[seq_name]
            for q in turns:
                results.append(ask(q))
            service.archive.shutdown(lambda: None)
    return dict(case=case['id'], sequence=seq_name, worker_launches=worker_launches, turns=results)


def summarize(runs, cases_by_id):
    exact = 0
    tp = fp = fn = 0
    false_s = missed_s = 0
    latencies = []
    follow_ok = follow_total = 0
    for r in runs:
        case = cases_by_id[r['case']]
        wanted = set(case['expected']['positions'])
        first = r['turns'][0]
        got = set(first['accepted'])
        if got == wanted:
            exact += 1
        tp += len(got & wanted)
        fp += len(got - wanted)
        fn += len(wanted - got)
        false_s += sum(case['seconds'][i - 1] for i in (got - wanted))
        missed_s += sum(case['seconds'][i - 1] for i in (wanted - got))
        latencies.append(first['ms'])
        for t in r['turns'][1:]:
            if t['question'] == 'How long did I spend on it?':
                follow_total += 1
                if set(t['accepted']) == wanted and t['seconds'] == case['expected']['seconds']:
                    follow_ok += 1
    latencies.sort()
    p50 = latencies[len(latencies) // 2] if latencies else 0
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0
    prec = tp / (tp + fp) if (tp + fp) else None
    rec = tp / (tp + fn) if (tp + fn) else None
    return dict(
        exact=f'{exact}/{len(runs)}',
        exact_n=exact,
        total=len(runs),
        precision=round(prec, 3) if prec is not None else None,
        recall=round(rec, 3) if rec is not None else None,
        false_included_s=false_s,
        missed_s=missed_s,
        followup_ok=f'{follow_ok}/{follow_total}',
        p50_ms=round(p50, 1),
        p95_ms=round(p95, 1),
    )


def evaluate(verbose=True):
    bge_worker.check()
    data = load_fixture()
    cases_by_id = {c['id']: c for c in data['cases']}
    report = {}
    for seq in ('cold_named', 'cold_paraphrase', 'broad_to_named', 'named_to_broad'):
        runs = [run_sequence(c, data, seq, backend='bge') for c in data['cases']]
        for r in runs:
            for t in r['turns']:
                if t['retrieval'] == 'Keyword search' and 'BGE missing' in t['fallback']:
                    raise RuntimeError('BGE fell back to keywords during real BGE acceptance run')
        stats = summarize(runs, cases_by_id)
        report[seq] = stats
        if verbose:
            print(f'\n=== {seq}: exact={stats["exact"]} P={stats["precision"]} R={stats["recall"]} '
                  f'fp_s={stats["false_included_s"]} fn_s={stats["missed_s"]} '
                  f'follow={stats["followup_ok"]} p50={stats["p50_ms"]}ms p95={stats["p95_ms"]}ms ===')
            for r in runs:
                c = cases_by_id[r['case']]
                first = r['turns'][0]
                ok = set(first['accepted']) == set(c['expected']['positions'])
                mark = 'PASS' if ok else 'MISS'
                print(f'  {mark} {r["case"]} ({c["name"]}) got={first["accepted"]} '
                      f'poss={first["possible"]} want={c["expected"]["positions"]} '
                      f'sec={first["seconds"]} ret={first["retrieval"]} amb={first["ambiguous"]} '
                      f'ms={first["ms"]} launches={r["worker_launches"]}')
    return report


def check_invariances(data):
    """Run Section 10.5 invariance checks on representative piano (E05) & travel (E08) fixtures."""
    cases = {c['id']: c for c in data['cases']}
    checks = []
    # 1. Reordered / renamed harmless apps on E05 & E08.
    alt_apps = ['Notebook', 'Viewer', 'Slate', 'Canvas', 'Pad']
    for cid in ('E05', 'E08'):
        r = run_sequence(cases[cid], data, 'cold_named', shuffle_apps=alt_apps)
        checks.append((f'{cid}-renamed-apps', r['turns'][0]['accepted'] == [1, 3, 5] and r['turns'][0]['seconds'] == 360, r['turns'][0]))
    # 2. Swapped visit lengths & equal lengths & longer irrelevant visits on E05.
    for label, secs, want_s in [
        ('E05-equal-lengths', [90, 90, 90, 90, 90], 270),
        ('E05-long-irrelevant', [60, 240, 60, 240, 60], 180),
        ('E05-swapped-lengths', [30, 120, 180, 90, 60], 270),
    ]:
        r = run_sequence(cases['E05'], data, 'cold_named', seconds_override=secs)
        t0 = r['turns'][0]
        checks.append((label, t0['accepted'] == [1, 3, 5] and t0['seconds'] == want_s, t0))
    # 3. Live-only fixture (empty archive) on E05.
    clock_dt = datetime.fromisoformat(data['clock'])
    start_dt = datetime.fromisoformat(data['start'])
    app_ids = {name: f'local.fixture.{name.casefold()}.desktop' for name in dict.fromkeys(data['apps'])}
    fake_date = type('FakeDate', (date,), {'today': classmethod(lambda cls: clock_dt.date())})
    fake_dt = type('FakeDatetime', (datetime,), {
        'now': classmethod(lambda cls, tz=None: clock_dt.astimezone(tz) if tz else clock_dt.replace(tzinfo=None)),
    })
    with tempfile.TemporaryDirectory() as tmp:
        settings = _make_settings(tmp, backend='bge')
        settings.set_boolean('history', False)
        reg = lambda app_id, *_: 'titles' if app_id in app_ids.values() else 'ignore'
        with (patch.dict('os.environ', {'XDG_CONFIG_HOME': tmp}),
              patch('companion.adapters.registered', side_effect=reg),
              patch.object(history_mod, 'preferences', return_value=settings),
              patch.object(history_mod, 'date', fake_date),
              patch('companion.hybrid.date', fake_date),
              patch('companion.hybrid.datetime', fake_dt),
              patch('companion.inference.request', side_effect=AssertionError('No network allowed')),
              patch('companion.credentials.lookup', side_effect=AssertionError('No credentials allowed')),
              patch('gi.repository.Gio.bus_watch_name_on_connection', return_value=1)):
            class FakeBus:
                def register_object(self, *a, **k): return 1
                def unregister_object(self, *a, **k): pass
                def emit_signal(self, *a, **k): pass
            cfg.save(cfg.defaults())
            perms = {aid: 'titles' for aid in app_ids.values()}
            settings.set_value('permissions', GLib.Variant('a{ss}', perms))
            svc = Service(FakeBus(), history_root=Path(tmp) / 'history')
            svc.owner = ':1.1'
            svc.timeline.dispatch(dict(version=2, op='start', mode='titles', permissions=perms))
            svc.hybrid.worker.start = lambda m, p, cb, t: cb(hybrid_worker.rank(p))
            c = cases['E05']
            cur = start_dt
            ref_to_pos = {}
            at_to_pos = {}
            from tests.test_events import sample
            for pos, (title, secs, app_name) in enumerate(zip(c['titles'], c['seconds'], data['apps']), start=1):
                t = svc.timeline
                aid = app_ids[app_name]
                t.dispatch(dict(version=2, op='invalidate', session=t.session, seq=t.seq + 1,
                                generation=t.generation + 1))
                ev = sample(app_name.casefold(), title, app_id=aid, app=app_name,
                            category='TextEditor', window_ref=f'00000000-0000-4000-8000-{pos:012d}')
                t.dispatch(dict(version=2, op='focus', session=t.session, seq=t.seq + 1,
                                generation=t.generation, **ev))
                # Adjust synthetic timeline duration cleanly.
                span = t.spans[-1]
                span['at'] = cur.isoformat()
                span['seconds'] = secs
                ref_to_pos[span['event_id']] = pos
                at_to_pos[int(cur.timestamp())] = pos
                cur += timedelta(seconds=secs)
            out = []
            svc.hybrid.request(dict(op='hybrid', action='search', question=c['named'],
                                    englishVersion=1, session=svc.timeline.session,
                                    generation=svc.timeline.generation), out.append)
            deadline = time.monotonic() + 20
            while not out and time.monotonic() < deadline:
                GLib.MainContext.default().iteration(False)
                time.sleep(0.005)
            rep = out[0]
            got, _ = _exact_positions(rep, svc, ref_to_pos, at_to_pos)
            secs_got = (rep.get('measurement') or {}).get('seconds')
            checks.append(('E05-live-only', got == [1, 3, 5] and secs_got == 360,
                           dict(accepted=got, seconds=secs_got)))
    return checks


class EverydayBGE(unittest.TestCase):
    def test_title_pairs_are_independent_of_query_wording(self):
        titles = ['Desk lamp catalogue', 'Selecting a bulb', 'Lighthouse ruins', 'Citrus trees']
        pairs = bge_worker.score(titles)['pairs']
        for topic in ('lighting', 'which kind of light works for a reading corner', 'fruit'):
            self.assertEqual(bge_worker.score(titles, topic)['pairs'], pairs)

    def test_bge_available_and_evaluate(self):
        try:
            bge_worker.check()
        except bge_worker.Unavailable as exc:
            self.fail(f'BLOCKED: real local BGE unavailable ({exc})')
        report = evaluate(verbose=True)
        for seq in ('cold_named', 'broad_to_named', 'named_to_broad'):
            self.assertGreaterEqual(report[seq]['exact_n'], 10, f'{seq}: {report[seq]}')
            self.assertGreaterEqual(report[seq]['precision'] or 0, 0.95, f'{seq}: {report[seq]}')
            self.assertGreaterEqual(report[seq]['recall'] or 0, 0.90, f'{seq}: {report[seq]}')
        invariances = check_invariances(load_fixture())
        for name, ok, info in invariances:
            self.assertTrue(ok, f'Invariance {name} failed: {info}')


if __name__ == '__main__':
    try:
        bge_worker.check()
    except bge_worker.Unavailable as exc:
        print(f'BLOCKED: local BGE model unavailable: {exc}', file=sys.stderr)
        raise SystemExit(2)
    if '-v' in sys.argv or len(sys.argv) == 1:
        evaluate(verbose=True)
        inv = check_invariances(load_fixture())
        print('\n=== invariances ===')
        bad = 0
        for name, ok, info in inv:
            print(f'  {"PASS" if ok else "FAIL"} {name} {info}')
            if not ok:
                bad += 1
        if bad:
            raise SystemExit(1)
    else:
        unittest.main()
