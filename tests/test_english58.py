"""English regression fixtures. No real providers, bus or credentials."""
import json
import unittest
from doodle_hybrid import Evidence
from tests import test_subjects as fixtures
from tools import phase5_probe as probe


class English(unittest.TestCase):
    setUp = fixtures.Subjects.setUp

    def ask(self, q):
        return self.c.ask(question=q, englishVersion=1, **self.c.dates)

    def test_reported_scores_are_not_confirmations(self):
        probe.populate(self.c,False)
        self.scores=dict(zip(probe.LABELS,(.345,.602,.452,.493,.209)))
        r=self.ask(probe.QUESTION)
        self.assertEqual(r['measurement']['seconds'],194)
        self.assertEqual(r['measurement']['possible'],182)
        self.assertIn('3 min 2 s',r['answer']['fact'])
        self.assertEqual(len(self.batches[0]),5)

    def test_corrected_followup_undo(self):
        probe.populate(self.c,False)
        r=self.ask(probe.QUESTION)
        for index in (0,2):
            if not r['members'][index]['included']:
                r=self.c.ask('adjust',revision=r['revision'],index=index)
        self.assertEqual(r['measurement']['seconds'],376)
        self.c.ask('adjust',revision=r['revision'],index=2)
        r=self.ask('How long did I spend on it?')
        self.assertEqual(r['measurement']['seconds'],245)
        r=self.c.ask('undo-adjust',revision=r['revision'])
        self.assertEqual(r['measurement']['seconds'],376)
        self.assertEqual(len(self.batches),1)


class Runtime(unittest.TestCase):
    def test_bad_scores(self):
        from companion.bge_worker import validate, REV
        data=dict(revision=REV,order=[0,1],query=[],pairs=[.4],truncated=0)
        validate(data,2,False)
        for invalid in [dict(pairs=[float('nan')]),dict(pairs=[2]),dict(query=[1]),dict(order=[1,0]),dict(revision='wrong')]:
            with self.assertRaises(ValueError):
                validate(dict(data,**invalid),2,False)

    def test_bad_files(self):
        from companion.bge_worker import verify, REV
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            (p/'REVISION').write_text(REV)
            (p/'SHA256SUMS').write_text('wrong  model_int8.onnx')
            self.assertFalse(verify(p))


class Integration(unittest.TestCase):
    setUp = English.setUp
    ask = English.ask
    def use_bge(self):
        self.c.preferences.get_string.side_effect=lambda k:'bge' if k=='hybrid-backend' else self.c.provider if k=='hybrid-reasoning' else ''

    def test_common_keyword_does_not_prove_a_task(self):
        from tests.test_phase57 import Queries
        from unittest.mock import patch
        self.use_bge()
        Queries.load(self, ['Notice board','Notice period','Notice template'], [5]*3)
        with patch('companion.bge_worker.score', return_value=dict(
                query=[.9]*3,pairs=[.82]*3,truncated=0)):
            r = self.ask('What was I researching about notice?')
            self.assertTrue(r['ambiguous'])
            self.assertNotIn('measurement',r)
            self.assertEqual(self.ask('How long on "notice"?')['measurement']['seconds'],15)

    def test_bge_named_and_corrections(self):
        from unittest.mock import patch
        from itertools import combinations
        self.use_bge()
        probe.populate(self.c,False)
        def matrix(labels,topic):
            self.assertEqual(topic,'photography')
            self.assertEqual(len(labels),5)
            # Strong pair agreement alone still requires independent topic support.
            return dict(query=[.56 if x!=probe.LABELS[-1] else .1 for x in labels],
                        pairs=[.8 if probe.LABELS[-1] not in p else .1 for p in combinations(labels,2)],
                        truncated=0)
        with patch('companion.bge_worker.score',side_effect=matrix) as score:
            r=self.ask(probe.QUESTION)
            self.assertEqual(r['answer']['retrieval'],'Local BGE Small English')
            self.assertEqual(r['measurement']['seconds'],194)
            self.assertEqual(r['measurement']['possible'],182)
            for i in (0,2):
                r=self.c.ask('adjust',revision=r['revision'],index=i)
            self.assertIn('09:00',self.ask('When did I first see it?')['answer']['fact'])
            self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],376)
            self.assertIn('09:02',self.ask('When did the word “photography” first appear?')['answer']['fact'])
            self.assertEqual(score.call_count,1)
        self.c.http.assert_not_called()

    def test_strong_additions_do_not_veto_each_other(self):
        from unittest.mock import patch
        from itertools import combinations
        self.use_bge()
        probe.populate(self.c,False)
        def matrix(labels,topic):
            self.assertIn('Photography equipment budget',labels)
            return dict(query=[.83 if x!=probe.LABELS[-1] else .1 for x in labels],
                        pairs=[.8 if probe.LABELS[-1] not in p else .1 for p in combinations(labels,2)],
                        truncated=0)
        with patch('companion.bge_worker.score',side_effect=matrix) as score:
            r=self.ask(probe.QUESTION)
            self.assertEqual(r['measurement']['seconds'],376)
            self.assertIn(probe.LABELS[3],[m['label'] for m in r['members']])
            self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],376)
            self.assertEqual(score.call_count,1)

    def test_broad_without_query_and_mixed(self):
        from unittest.mock import patch
        from itertools import combinations
        self.use_bge()
        probe.populate(self.c,False)
        def matrix(labels,topic):
            self.assertFalse(topic)
            names=[name.removesuffix('.rtf') for name in probe.LABELS]
            return dict(query=[],pairs=[.9 if (names.index(x)<3)==(names.index(y)<3)
                                       else .2 for x,y in combinations(labels,2)],truncated=0)
        with patch('companion.bge_worker.score',side_effect=matrix):
            for prompt in ('Which activities might be related?', 'What connects these activities?'):
                r=self.ask(prompt)
                self.assertIn('Other possible groups',r['answer']['fact'])
                self.assertEqual(r['measurement']['seconds'],257)
        self.assertIn('Choose two',self.ask('Are these two related?')['status'])

    def test_guarded_english_and_explicit_review(self):
        from unittest.mock import patch
        self.c.hosted()
        probe.populate(self.c,False)
        with patch('companion.answers.canonical_question',side_effect=AssertionError):
            r=self.ask('What was I researching about photography excluding equipment?')
            # Phase 6 routes plain search questions directly to review without magic words,
            # while keeping excluded items strictly absent from observations and review lines.
            self.assertIn('ticket',r)
            self.assertNotIn('equipment',str(r['review']).lower())
            obs=json.loads(json.loads(r['preview'])['messages'][1]['content'])['observations']
            self.assertNotIn('equipment',str(obs).lower())
            self.assertNotIn('equipment',str(r['members']).lower())
            r=self.ask('Explain my photography research')
            self.assertIn('ticket',r)
            for hidden in probe.LABELS[2:]:
                self.assertNotIn(hidden,r['preview'])
            self.c.http.assert_not_called()
            self.c.keys.assert_not_called()

    def test_model_switch_discards_result(self):
        probe.populate(self.c,False)
        callbacks=[]
        self.c.h.worker.start=lambda _,job,callback,timeout:callbacks.append(callback)
        t=self.c.s.timeline
        result=[]
        self.c.h.request(dict(action='search',question=probe.QUESTION,session=t.session,
                              generation=t.generation,englishVersion=1,**self.c.dates),result.append)
        self.c.wait(lambda:callbacks)
        self.use_bge()
        callbacks[0](dict(refs=[],retrieval='lexical',warning=''))
        self.c.wait(lambda:result)
        self.assertNotIn('answer',result[0])
        self.assertIsNone(self.c.h.prior)

    def test_bge_unavailable_no_substitution(self):
        from unittest.mock import patch
        from companion.bge_worker import Unavailable
        self.use_bge()
        probe.populate(self.c,False)
        with patch('companion.bge_worker.score',side_effect=Unavailable('BGE timed out')):
            r=self.ask(probe.QUESTION)
        self.assertIn('BGE timed out',r['answer']['fallback'])
        self.assertEqual(r['measurement']['seconds'],194)
        self.embed.assert_not_called()

    def test_english_laptop_and_interruptions(self):
        from tests.test_phase57 import Queries,B
        Queries.load(self,B,[120,60,120,60,120],(0,2,4))
        self.assertEqual(self.ask('How long did I spend researching laptops?')['measurement']['seconds'],360)
        r=self.ask('What interrupted my research?')
        for label in (B[1],B[3]):
            self.assertIn(label,r['answer']['fact'])

    def test_resumed_activity_in_unseen_apps(self):
        from tests.test_phase57 import Queries
        from itertools import combinations
        from unittest.mock import patch
        names=['Kayak fittings.txt','Radio guide.txt','Kayaks for two.rtf',
               'Train times.txt','Paddle sizes.txt','News bulletin.rtf']
        Queries.load(self,names,[5]*6,(0,2,4))
        self.use_bge()
        related={'Kayak fittings','Kayaks for two','Paddle sizes'}
        def scores(labels,topic):
            self.assertEqual(topic,'kayak')
            return dict(query=[.84 if x in related else .2 for x in labels],
                        pairs=[.79 if {x,y}<=related else .2 for x,y in combinations(labels,2)],
                        truncated=0)
        with patch('companion.bge_worker.score',side_effect=scores) as model:
            answer=self.ask('What was I comparing while researching kayaks?')
            self.assertEqual(answer['measurement']['seconds'],15)
            self.assertIn('09:00',self.ask('When did I first see it?')['answer']['fact'])
            for prompt in ('What interrupted it?', 'What interrupted my research?'):
                result=self.ask(prompt)['answer']['fact']
                self.assertIn(names[1],result)
                self.assertIn(names[3],result)
                self.assertNotIn(names[-1],result)
            self.assertEqual(self.ask('How long on kayak research?')['measurement']['seconds'],15)
            self.assertEqual(model.call_count,1)
            for target in ('news bulletin','news bulletin.rtf'):
                self.assertIn(names[-2],str(self.ask('What came before '+target+'?')['facts']))
        self.c.http.assert_not_called()


class Decisions(unittest.TestCase):
    def test_query_noun_and_leading_command(self):
        from companion.answers import plan
        def topic(q):
            return plan(q, 'search', {'englishVersion':1}).topic
        self.assertEqual(topic('How long did I spend on the flower show?'), {'flower','show'})
        self.assertEqual(topic('Show my notes about mosaics'), {'notes','mosaics'})

    def test_named_evidence_can_correct_a_broad_cluster(self):
        from doodle_hybrid import discovery as d
        rows = [Evidence(k,i,k,True) for i,k in enumerate('abcde')]
        links = {'ab':.80, 'ac':.64, 'bc':.62, 'ad':.71, 'bd':.54}
        def sim(x,y):
            return links.get(''.join(sorted((x,y))),.4)
        scores = dict(a=.83,b=.84,c=.65,d=.64,e=.44)
        yes, maybe = d.bge_named(rows,range(5),[0,1],[[0,1,3]],sim,scores,['topic'],d.POLICY['bge'])
        self.assertEqual(yes, [2])
        self.assertIn(3, maybe)

    def test_single_word_overlap_cannot_expand_a_specific_group(self):
        from doodle_hybrid import discovery as d
        labels = ['paper folding guide','paper folding tools','origami folds','paper industry stocks']
        rows = [Evidence(str(i),i,t,True) for i,t in enumerate(labels)]
        scores = dict(zip(labels,[.89,.86,.77,.67]))
        yes, maybe = d.bge_named(rows,range(4),[0,1],[[0,1,2]],lambda x,y: .68,
                                 scores,['paper','folding'],d.POLICY['bge'])
        self.assertEqual(yes, [2])
        self.assertIn(3, maybe)

    def test_competing_singletons_prefer_two_strong_witnesses(self):
        from doodle_hybrid import discovery as d
        rows = [Evidence(k,i,k) for i,k in enumerate('abcde')]
        links = {'ab':.78, 'ac':.62, 'bc':.63, 'ad':.58, 'bd':.54, 'ce':.57}
        def sim(x,y):
            return links.get(''.join(sorted((x,y))),.4)
        groups = [[0,1]]
        possible = d.bge_groups(rows,range(5),groups,sim,d.POLICY['bge'])
        self.assertEqual(groups, [[0,1,2]])
        self.assertIn(3, possible)

    def test_two_corroborated_proposals_still_use_local_contrast(self):
        from doodle_hybrid import discovery as d
        rows = [Evidence(k,i,k) for i,k in enumerate('abcde')]
        links = {'ab':.76, 'ac':.63, 'bc':.61, 'ad':.65, 'bd':.64, 'de':.58}
        def sim(x,y):
            return links.get(''.join(sorted((x,y))),.4)
        groups = [[0,1]]
        possible = d.bge_groups(rows,range(5),groups,sim,d.POLICY['bge'])
        self.assertEqual(groups, [[0,1,2]])
        self.assertIn(3, possible)

    def test_matching_copy_and_competing_cluster(self):
        from doodle_hybrid import discovery as d
        from doodle_hybrid.topics import document_title
        self.assertEqual(document_title('*Folding chart.RTF — Pad','New Pad'),'Folding chart')
        self.assertEqual(document_title('Minutes.txt — Part two','Pad'),'Minutes.txt — Part two')
        self.assertEqual(document_title('Index.rtf [Read-only] — New Pad','New 4.2 Pad'),'Index')
        self.assertEqual(document_title('Index.rtf — Different Pad','New 4.2 Pad'),'Index.rtf — Different Pad')
        self.assertEqual(document_title('Index.rtf (revised)','Pad'),'Index.rtf (revised)')
        self.assertEqual(document_title('Letters.txt','Pad',keep_extension=True),'Letters.txt')
        rows=[Evidence(k,i,k) for i,k in enumerate('abcde')]
        def sim(a,b):
            return {frozenset('ab'):.78,frozenset('ac'):.64,frozenset('bc'):.60,
                    frozenset('de'):.84}.get(frozenset((a,b)),.25)
        groups=[[0,1],[3,4]]
        d.bge_groups(rows,range(5),groups,sim,d.POLICY['bge'])
        self.assertEqual(groups,[[0,1,2],[3,4]])
        groups=[[0,1],[3,4]]
        def tie(a,b):
            return .62 if 'c' in (a,b) else sim(a,b)
        possible=d.bge_groups(rows,range(5),groups,tie,d.POLICY['bge'])
        self.assertIn(2,possible)
        self.assertEqual(groups,[[0,1],[3,4]])

    def test_interruptions_require_a_return_and_do_not_label_uncertainty(self):
        from companion.intelligence import interruptions
        rows=[Evidence(str(i),10*i,str(i),seconds=10) for i in range(6)]
        selected,uncertain=interruptions(rows,[rows[0],rows[4]],{'2'})
        self.assertTrue(uncertain)
        self.assertEqual(selected,[rows[1],rows[3]])

    def test_calibration_is_model_bound_and_optional(self):
        from companion import configuration as cfg
        from unittest.mock import patch
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as root,patch.object(cfg,'path',return_value=Path(root)/'ai.json'):
            self.assertIsNone(cfg.bge_policy())
            policy=(.63,.72,.05,.47)
            cfg.save_bge_policy(policy)
            self.assertEqual(cfg.bge_policy(),policy)
            with patch('companion.bge_worker.REV','different'):
                self.assertIsNone(cfg.bge_policy())
            with self.assertRaises(ValueError):
                cfg.save_bge_policy((.1,.1,.01,.1))
            self.assertFalse(cfg.path().exists())

    def test_bm25_no_fts_and_punctuation(self):
        from doodle_hybrid import discovery as d
        from unittest.mock import patch
        rows=[Evidence('a',0,'Café sketches'),Evidence('b',0,'Café')]
        self.assertEqual(d.bm25('Café sketches',rows)[0],0)
        self.assertEqual(d.bm25('") OR *',rows),[])
        with patch.object(d.sqlite3,'connect',side_effect=d.sqlite3.OperationalError):
            self.assertIsNone(d.bm25('word',rows))
        self.assertEqual(d.fuse([2,0],[1,0],1),[0,2,1])

    def test_linkage_bridge_and_veto(self):
        from doodle_hybrid import discovery as d
        from dataclasses import replace
        rows=[Evidence(k,0,k) for k in 'abc']
        def sim(a,b):
            return .2 if {a,b}=={'a','c'} else .9
        self.assertEqual(len(d.linkage(rows,range(3),sim,.7,.04)[0]),2)
        rows[0]=replace(rows[0],separate=('b',))
        rows[2]=replace(rows[2],segment='new')
        self.assertFalse(d.linkage(rows,range(3),sim,.7,.04))

    def test_marginal_interval(self):
        from companion.intelligence import Subject,measure
        from doodle_hybrid import Evidence
        rows=[Evidence('a',0,'First',seconds=600),Evidence('b',540,'Second',seconds=120)]
        subject=Subject(reasons={'a':'direct','b':'possible'},possible={'b'})
        _,m=measure(rows,[(620,630)],subject,True)
        self.assertEqual((m['seconds'],m['possible']),(600,50))

    def test_grounded_plural(self):
        from doodle_hybrid.topics import narration
        from doodle_hybrid import Evidence
        aliases={'e1':Evidence('a',0,'Solar energy basics'),'e2':Evidence('b',1,'Solar panel installation cost')}
        def check(text):
            return narration(dict(interpretations=[dict(text=text,evidence=list(aliases))],suggestion=None),aliases)
        self.assertTrue(check('The titles suggest an interest in solar energy topics.'))
        for bad in ('You installed solar panels yesterday.','The titles suggest an interest in lunar energy.',
                    'You may have installed solar panels.'):
            with self.assertRaises(ValueError):
                check(bad)


class Packaging(unittest.TestCase):
    def test_staged_keyword_and_rollback(self):
        import manage
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import os
        import json
        import subprocess
        import time
        with tempfile.TemporaryDirectory() as tmp, patch('builtins.print'), patch('manage.systemctl'), patch('manage.output',return_value=''):
            home=Path(tmp)
            layout=manage.Installation(home,home/'data',home/'config')
            layout.apply('install')
            manifest=layout.validate()
            env=dict(HOME=tmp,XDG_DATA_HOME=str(home/'data'),DBUS_SESSION_BUS_ADDRESS='unix:path=/dev/null')
            job=dict(action='rank',semantic='bge',english=True,question='Notes',keywords=['notes'],
                     rows=[dict(ref='x',at=int(time.time()),label='Notes',direct=True,allowed=True)])
            result=subprocess.run(['/usr/bin/python3','-Bs','-m','companion.hybrid_worker'],
                cwd=layout.app,env=env,input=json.dumps(job)+'\n',text=True,capture_output=True,timeout=5,check=True)
            reply=json.loads(result.stdout)
            self.assertEqual(reply['refs'],['x'])
            self.assertIn('BGE missing',reply['warning'])
            sentinel=home/'data/doodle/history/test'
            sentinel.parent.mkdir(parents=True)
            sentinel.write_text('preserve')
            layout.apply('uninstall')
            self.assertTrue(sentinel.exists())
            self.assertEqual(len(manifest),65)

    def test_worker_deadline_and_private_pipe(self):
        from companion import bge_worker as b
        import subprocess
        from unittest.mock import patch
        from pathlib import Path
        with patch.object(Path,'is_file',return_value=True), patch.object(
                subprocess,'run',side_effect=subprocess.TimeoutExpired('child',8)) as run:
            with self.assertRaisesRegex(b.Unavailable,'timed out'):
                b.score(['fictional private sample'],'unseen')
            args,kwargs=run.call_args
            self.assertTrue(Path(args[0][0]).is_absolute())
            self.assertNotIn('fictional',str(args))
            self.assertNotIn('DBUS_SESSION_BUS_ADDRESS',kwargs['env'])
            self.assertIn(b'fictional',kwargs['input'])

    def test_legacy_choice(self):
        from companion.bge_worker import backend
        from unittest.mock import Mock
        p=Mock()
        p.get_string.return_value='legacy'
        p.get_boolean.return_value=True
        self.assertEqual(backend(p),'minilm')
        p.get_string.return_value='keywords'
        self.assertEqual(backend(p),'keywords')
        p.set_string.assert_not_called()


class MoreEnglish(unittest.TestCase):
    setUp = English.setUp
    ask = English.ask

    def test_long_day(self):
        from unittest.mock import patch
        self.c.preferences.get_string.side_effect=lambda k:'bge' if k=='hybrid-backend' else ''
        probe.populate(self.c,True)
        def score(labels,topic):
            self.assertFalse(topic)
            self.assertLessEqual(len(labels),16)
            return dict(query=[],pairs=[.1]*(len(labels)*(len(labels)-1)//2),truncated=0)
        with patch('companion.bge_worker.score',side_effect=score) as model:
            day=self.ask('Summarize my day')['overview']
            self.assertEqual(model.call_count,3)
            self.assertEqual((day['seconds'],day['groups'][0]['seconds'],day['distinct']),(2461,825,408))
            self.assertLessEqual(day['embedded'],48)
            self.assertEqual(sum(g['seconds'] for g in day['groups'])+day['other'],2461)

    def test_chronology_and_empty(self):
        self.assertNotIn('ticket',self.ask('Which activities might be related?'))
        probe.populate(self.c,False)
        self.assertIn(probe.LABELS[3],str(self.ask('What happened before cricket highlights?')['facts']))
        self.assertIn(probe.LABELS[4],str(self.ask('What was my latest activity?')['facts']))
        self.assertFalse(self.batches)

    def test_confirmed_bread_and_confusion(self):
        from tests.test_phase57 import Queries,A
        Queries.load(self,A+['Inflation report mentioning bread'],(60,90,75,45,60,90))
        r=self.ask('How long did I spend on bread baking?')
        for i in (0,2):
            if not r['members'][i]['included']:
                r=self.c.ask('adjust',revision=r['revision'],index=i)
        self.assertEqual(r['measurement']['seconds'],270)
        self.assertFalse(r['members'][-1]['included'])
        self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],270)


class Stabilization(unittest.TestCase):
    def test_contrast_with_three_witnesses_and_an_outsider(self):
        from doodle_hybrid import discovery as d
        rows = [Evidence(str(i), i, str(i)) for i in range(4)]
        def sim(a, b):
            if '3' in (a, b):
                return .55
            return .645 if {a, b} == {'0','1'} else .63
        groups = []
        d.bge_groups(rows, range(4), groups, sim, d.POLICY['bge'])
        self.assertEqual(list(map(set, groups)), [{0,1,2}])
        groups = []
        d.bge_groups(rows, range(4), groups, lambda *_: .60, d.POLICY['bge'])
        self.assertFalse(groups)

    def test_collective_evidence_and_weak_detour(self):
        from doodle_hybrid import discovery as d
        rows = [Evidence(str(i), i, str(i)) for i in range(4)]
        def sim(a,b):
            return .81 if {a,b} == {'0','1'} else .52 if '3' in (a,b) else .62
        accepted,possible = d.bge_named(rows, range(4), [0,1], [], sim,
            {'2':.63,'3':.56}, {'subject'}, d.POLICY['bge'])
        self.assertEqual(accepted,[2])
        self.assertNotIn(3,possible)
