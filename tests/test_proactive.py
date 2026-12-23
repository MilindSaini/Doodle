from tests.test_timeline import Session
from tests.test_events import sample


class Returns(Session):
    def replay(self, away=600000, ref='a'*32, mode='cue', label='Community poster'):
        from companion.proactive import Returns
        self.ms = 0
        r = Returns(lambda: self.ms)
        r.mode(mode)
        poster = sample(title='Community poster', pid=111)
        self.visit(poster)
        self.t.enrich(self.t.key(), dict(label= 'Community poster', ref='a'*32))
        self.mark()
        self.do('notes', goal='', note='Check the date before exporting')
        r.accept(self.t, 'mark')
        self.ms = 3000
        for data in (sample('reference','Meal plan'), poster):
            self.do('invalidate')
            r.accept(self.t,'invalidate')
            self.do('focus', **data)
            r.accept(self.t,'focus')
            self.assertFalse(r.pending)
            if data != poster:
                self.ms += away
        self.t.enrich(self.t.key(),dict(label=label, ref=ref))
        r.accept(self.t,'enrich')
        return r

    def test_return(self):
        r = self.replay()
        self.assertNotEqual(self.t.mark['event_id'],self.t.current['event_id'])
        self.assertTrue(r.pending)
        self.ms += 4999
        r.accept(self.t,'enrich')
        self.assertFalse(r.check())
        self.ms += 1
        self.assertTrue(r.check())
        self.assertFalse(r.check())

    def test_quiet(self):
        for kw in (dict(away=599999),dict(ref=None),dict(ref='b'*32),dict(label='Other'),dict(mode='off')):
            self.start()
            self.assertFalse(self.replay(**kw).pending)

    def test_budget(self):
        from companion.proactive import Budget
        b = Budget()
        for i in range(3):
            ts = i*1800000
            self.assertTrue(b.reserve(ts,'activity'))
            self.assertFalse(b.reserve(ts,'return'))
            b.finish(ts,'activity',False)
            self.assertTrue(b.reserve(ts,'login'))
            self.assertTrue(b.finish(ts,'login',True))
            self.assertFalse(b.finish(ts,'login',True))
            self.assertFalse(b.available(ts+1799999))
        self.assertFalse(b.available(5400000))

    def test_boundary(self):
        for op in ('invalidate','gap','off','correct','unmark','reset'):
            self.start()
            r = self.replay()
            r.accept(self.t,op)
            self.ms += 5000
            self.assertFalse(r.check())
        self.start()
        r = self.replay()
        self.ms -= 1
        self.assertFalse(r.check())
        self.assertFalse(r.pending)

    def test_same_window_and_content_veto(self):
        r = self.replay()
        self.assertTrue(r.pending)
        # Same title and reference in a different window cannot satisfy Review.
        self.do('invalidate')
        r.accept(self.t,'invalidate')
        self.do('focus',**sample(title='Community poster',pid=111))
        r.accept(self.t,'focus')
        self.t.enrich(self.t.key(),dict(label='Community poster',ref='a'*32))
        r.accept(self.t,'enrich')
        self.assertIsNone(r.pending)
        self.assertNotEqual(self.t.current['window_ref'],self.t.mark['window_ref'])

    def test_no_anchor_or_untrusted_label(self):
        from companion.proactive import Returns, strong
        r = Returns(lambda: self.now)
        r.mode('evaluate')
        for title in ['Seating chart','Toothbrush','Tree pruning','Day planner','Tide charts']:
            self.do('invalidate')
            r.accept(self.t,'invalidate')
            self.do('focus',**sample('reference',title))
            r.accept(self.t,'focus')
            self.now += 700000
            self.assertFalse(r.check())
        for label in ('[link]','/tmp/private','https://bad',''):
            self.assertFalse(strong(dict(object_kind='tab',selection='observed',tab_label=label,tab_ref='a'*32)))

    def test_conflicting_and_related_assignments(self):
        from companion.activities import Activities
        from companion.proactive import Returns
        r = Returns(lambda:self.now)
        r.mode('cue')
        b = Activities()
        self.visit(sample(pid=1))
        self.t.enrich(self.t.key(),dict(label='Anchor',ref='a'*32))
        self.mark()
        b.goals['one'] = dict(id='one',state='current')
        r.accept(self.t,'mark',b)
        self.do('invalidate')
        r.accept(self.t,'invalidate',b)
        self.do('focus',**sample('reference','Research'))
        eid = self.t.key()[-1]
        b.links[eid] = 'one'
        r.accept(self.t,'focus',b)
        self.assertIsNone(r.since)
        b.links[eid] = 'other'
        r.accept(self.t,'focus',b)
        self.assertIsNone(r.anchor)

    def test_quick_budget_preserves_ordinary_cooldown(self):
        from companion.proactive import Budget
        budget = Budget()
        self.assertTrue(budget.reserve(0,'regular'))
        self.assertTrue(budget.finish(0,'regular',True))
        self.assertFalse(budget.available(30000,quick=True))
        self.assertTrue(budget.reserve(1800000,'test',True))
        self.assertTrue(budget.finish(1800000,'test',True,True))
        self.assertFalse(budget.available(1829999,quick=True))
        self.assertTrue(budget.available(1830000,quick=True))
        self.assertFalse(budget.available(1830000))

    def test_capability_without_mark_across_settings_focus(self):
        from companion.proactive import Returns
        r = Returns(lambda:self.now)
        r.mode('cue')
        r.set_quick(True)
        self.visit(sample(pid=1))
        self.t.enrich(self.t.key(),dict(label='Fixture',ref=None))
        r.accept(self.t,'enrich')
        self.do('invalidate')
        r.accept(self.t,'invalidate')
        stats = r.snapshot(self.t)
        self.assertFalse(stats['active'])
        self.assertEqual(stats['identity'],'no_tab_id')
        self.assertNotIn('Fixture',str(stats))
        r.accept(self.t,'gap')
        self.assertEqual(r.snapshot(self.t)['identity'],'no_focus')

    def test_explicit_remark_after_label_gains_tab_identity(self):
        from companion.proactive import Returns
        r = Returns(lambda:0)
        r.mode('cue')
        self.visit(sample(pid=1))
        self.t.enrich(self.t.key(),dict(label='Item',ref=None))
        self.mark()
        r.accept(self.t,'mark')
        self.assertEqual(r.reason,'no_tab_id')
        self.do('notes',goal='',note='Check dimensions')
        self.t.enrich(self.t.key(),dict(label='Item',ref='a'*32))
        r.accept(self.t,'enrich')
        self.assertFalse(r.anchor)
        self.assertFalse(self.t.mark['tab_ref'])
        self.mark()
        r.accept(self.t,'mark')
        self.assertEqual(r.reason,'at_anchor')
        self.assertEqual(self.t.mark['note'],'Check dimensions')

    def test_broad_cannot_downgrade_tab(self):
        self.t.broad = True
        r = self.replay(ref=None)
        self.assertFalse(r.anchor)
        self.assertFalse(r.pending)
