"""Short-title discovery under rival evidence and user correction."""
from itertools import combinations
import unittest
from unittest.mock import patch

from doodle_hybrid import Evidence, discovery as d
from tests import test_english58, test_phase57


class ShortGroups(unittest.TestCase):
    def test_reciprocal_witness_with_nearby_competitor(self):
        rows=[Evidence(k,i,k) for i,k in enumerate('abcd')]
        scores=dict(zip(combinations('abcd',2),(.70,.57,.53,.64,.53,.62)))
        groups=[[0,1]]
        d.bge_groups(rows,range(4),groups,lambda a,b:scores[tuple(sorted((a,b)))],d.POLICY['bge'])
        self.assertEqual(groups,[[0,1,2]])

    def test_large_core_requires_support_across_the_core(self):
        rows=[Evidence(k,i,k) for i,k in enumerate('abcde')]
        scores=dict(zip(combinations('abcde',2),(.68,.68,.56,.45,.74,.64,.45,.64,.45,.52)))
        groups=[[0,1,2]]
        possible=d.bge_groups(rows,range(5),groups,lambda a,b:scores[tuple(sorted((a,b)))],d.POLICY['bge'])
        self.assertEqual(groups,[[0,1,2]])
        self.assertIn(3,possible)


class Repair(unittest.TestCase):
    setUp=test_english58.Integration.setUp
    ask=test_english58.Integration.ask
    use_bge=test_english58.Integration.use_bge

    def test_no_clear_winner_allows_local_correction(self):
        self.use_bge()
        test_phase57.Queries.load(self,['Camera lens comparison','Exposure settings','Security camera sign-in'],[5]*3)
        with patch('companion.bge_worker.score',return_value=dict(query=[],pairs=[.62]*3,truncated=0)):
            result=self.ask('Which activities might be related?')
            self.assertIn('Why?',result['answer']['fact'])
            self.assertFalse(result['facts'])
            self.assertFalse(any(r['included'] for r in result['members']))
            for index in (0,1):
                result=self.c.ask('adjust',revision=result['revision'],index=index)
            self.assertEqual(result['measurement']['seconds'],10)
            self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],10)
            self.assertNotIn('Security camera',str(result['facts']))
        self.c.keys.assert_not_called()
        self.c.http.assert_not_called()

    def test_no_automatic_group_has_no_unrelated_hosted_preview(self):
        self.use_bge()
        self.c.hosted()
        test_phase57.Queries.load(self,['Pottery tools','Garden notes','Music theory'],[5]*3)
        with patch('companion.bge_worker.score',return_value=dict(query=[],pairs=[.61]*3,truncated=0)):
            result=self.ask('What connects these activities?')
            self.assertIn('Which visits',result['answer']['fact'])
            self.assertNotIn('ticket',result)
            self.assertNotIn('preview',result)
            self.assertIsNone(self.c.h.plan)
        self.c.keys.assert_not_called()
        self.c.http.assert_not_called()

    def test_selection_undo_and_stale_revision(self):
        self.use_bge()
        test_phase57.Queries.load(self,['Annual map','Coastal archive','Travel card'],[5]*3)
        with patch('companion.bge_worker.score',return_value=dict(query=[],pairs=[.61]*3,truncated=0)) as score:
            initial=self.ask('Which activities might be related?')
            self.assertNotIn('ticket',initial)
            one=self.c.ask('adjust',revision=initial['revision'],index=0)
            self.assertNotIn('answer',self.c.ask('adjust',revision=initial['revision'],index=1))
            two=self.c.ask('adjust',revision=one['revision'],index=1)
            self.assertIn('Selected by you',two['answer']['fact'])
            self.assertNotIn('ticket',two)
            undo=self.c.ask('undo-adjust',revision=two['revision'])
            self.assertEqual(undo['measurement']['seconds'],5)
            self.assertEqual(score.call_count,1)


class RivalTests(unittest.TestCase):
    def test_weak_context_never_overrides_separation_or_a_gap(self):
        from dataclasses import replace
        scores=dict(zip(combinations('abcde',2),(.64,.75,.54,.64,.55,.54,.51,.58,.63,.55)))
        def check(rows):
            groups=[[0,2,4]]
            possible={}
            d.resolve_rivals(rows,range(5),groups,possible,
                             lambda x,y:scores[tuple(sorted((x,y)))],d.POLICY['bge'])
            return groups[0],list(possible)
        rows=[Evidence(k,5*i,k) for i,k in enumerate('abcde')]
        self.assertEqual(check(rows),([0,2,1],[4]))
        for change in [dict(at=40),dict(at=0),dict(segment='different'),dict(separate=('a',))]:
            other=rows.copy()
            other[1]=replace(other[1],**change)
            self.assertEqual(check(other),([0,2,4],[]))
