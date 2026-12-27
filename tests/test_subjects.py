"""Phase 5 controlled acceptance. No normal bus, model or provider."""
from datetime import datetime, timedelta
import json
import math
import unittest
from unittest.mock import patch
from tools import phase5_probe as probe
from companion import answers
from tests import test_ai_replay as replay


class Subjects(unittest.TestCase):
    def setUp(self):
        self.c = replay.Replay()
        self.addCleanup(self.c.doCleanups)
        self.c.setUp()
        self.c.options['hybrid-minilm'] = True
        self.scores = dict(zip(probe.LABELS, (.85,.96,.88,.91,.02)))
        self.batches = []
        def embed(url, body):
            from doodle_hybrid.engine import EMBED
            from doodle_hybrid.topics import document_title
            self.assertEqual(url,EMBED)
            labels = json.loads(body)['input'][1:]
            self.assertLessEqual(len(labels),12)
            self.batches.append(labels)
            # English matching copies omit file extensions. Both spellings
            # must still exercise the fixture's original synthetic scores.
            scores = {document_title(label):score for label,score in self.scores.items()}
            scores.update(self.scores)
            sims = [scores.get(label,0) for label in labels]
            return {'embeddings':[[1.,0.]]+[[s,math.sqrt(1-s*s)] for s in sims]}
        self.embed = self.enterContext(patch('companion.hybrid_worker.embed',side_effect=embed))

    def add(self, rows):
        w = self.c.a.writer
        sid = w.begin()
        for i,(offset,seconds,label,activity) in enumerate(rows):
            start = datetime.fromisoformat(self.c.day+'T09:00')+timedelta(seconds=offset)
            self.assertTrue(w.submit(sid,dict(category='TextEditor',at=start.astimezone().isoformat(),title=label,
                app='Unseen'+str(i),app_id=f'unseen{i}.desktop',event_id=str(i),
                seconds=seconds,activity=activity), permission='title',save_titles=True))
        w.request('flush').result(3)

    def ask(self,q):
        return self.c.ask(question=q,**self.c.dates)

    def test_p01(self):
        for q in probe.RELATED+['What goes together?']:
            self.assertEqual(answers.route(q),'relationship')
            self.assertFalse(answers.keywords(q))
            self.assertTrue(answers.broad(q))
        self.assertEqual(answers.keywords('Find “Be”'),{'be'})
        self.add([(0,20,'Be','foreground'),(30,20,'Before','foreground')])
        self.assertEqual(len(self.ask('Find “Be”')['facts']),1)

    def test_p02(self):
        probe.populate(self.c,False)
        r=self.ask(probe.QUESTION)
        self.assertEqual([s['label'] for s in r['members']],probe.LABELS[:4])
        self.assertFalse(r['ambiguous'])
        self.assertEqual(r['measurement']['literal'],194)
        self.assertNotIn('Cricket',str(r['facts']))

    def test_p03(self):
        probe.populate(self.c,False)
        self.c.hosted()
        self.ask(probe.QUESTION)
        self.c.ask('dismiss')
        self.c.step('invalidate')
        first=self.ask('When did I first see it?')
        self.assertIn('09:00',str(first['facts']))
        self.assertEqual(self.ask('How long did I spend on it?')['measurement']['seconds'],376)
        self.assertIn('09:02',str(self.ask('When did a title first contain ‘photography’?')['facts']))
        self.assertEqual(len(self.batches),1)

    def test_p04(self):
        probe.populate(self.c,False)
        for q in ('Photography par kitna time bitaya?', 'How long on photography?'):
            self.c.ask('cancel')
            r=self.ask(q)
            self.assertEqual(r['measurement']['seconds'],376)
            self.assertEqual([s['label'] for s in r['members']],probe.LABELS[:4])
        self.assertEqual(self.ask('How long on "photography"?')['measurement']['seconds'],194)
        self.assertIn('7 min 16 s',str(self.ask('How long in total?')))
        self.assertEqual(len(self.batches),2)

    def test_p05(self):
        probe.populate(self.c,False)
        r=self.ask('How long on photography?')
        def toggle(reply):
            return self.c.ask('adjust',revision=reply['revision'],index=2)
        revised=toggle(r)
        self.assertEqual(revised['measurement']['seconds'],245)
        self.assertEqual(toggle(revised)['measurement']['seconds'],376)
        self.assertEqual(len(self.batches),1)
        ids={row['label']:row['ref'] for row in self.c.jobs[0]['rows']}
        self.c.a.book.separate.add(frozenset(ids[probe.LABELS[i]] for i in (1,2)))
        self.c.ask('cancel')
        self.assertEqual(self.ask('How long on photography?')['measurement']['seconds'],245)

    def test_p06(self):
        probe.populate(self.c,False)
        self.add([(600,5,'Photography draft','foreground')])
        self.assertEqual(self.ask('How long on "photography"?')['measurement']['seconds'],199)
        # Rebuild the fictional data, changing only the five-second visit.
        prep = self.c.request('prepare-forget',scope={'everything':True})
        self.c.request('confirm-forget',ticket=prep['ticket'])
        self.c.wait(lambda: not self.c.a.cleaning)
        self.c.enable()
        probe.populate(self.c,False)
        self.add([(-33000,5,'Photography draft','foreground')])
        self.assertEqual(self.ask('How long on "photography"?')['measurement']['seconds'],194)

    def test_p07(self):
        spans=[(0,50,'foreground'),(25,45,'foreground'),(5,10,'idle'),(8,15,'unknown')]
        self.add([(a,b,'Meadow',k) for a,b,k in spans])
        sets=[set().union(*(range(a,a+b) for a,b,k in spans if (k=='foreground')==fg)) for fg in (True,False)]
        result=self.ask('How long on "Meadow"?')['measurement']
        self.assertEqual(result['seconds'],len(sets[0]-sets[1]))
        self.assertEqual((result['overlap'],result['blocked']),(25,18))

    def test_p08(self):
        probe.populate(self.c,False)
        self.assertIn(probe.LABELS[3],str(self.ask('What was I doing before cricket highlights?')['facts']))
        self.assertFalse(self.batches)

    def test_p09(self):
        probe.populate(self.c,False)
        local=self.ask(probe.QUESTION)
        self.c.hosted()
        remote=self.ask(probe.QUESTION)
        self.assertEqual(local['members'],remote['members'])
        self.assertEqual(self.batches[0],self.batches[1])
        self.assertEqual(len(self.batches[1]),5)
        for label in probe.LABELS[2:]:
            self.assertNotIn(label,remote['preview'])
        self.c.http.assert_not_called()

    def test_p10(self):
        probe.populate(self.c,True)
        self.c.hosted()
        r=self.ask('Summarize my activities today')
        day=r['overview']
        self.assertEqual((day['visits'],day['seconds'],day['distinct'],day['embedded']),(420,2461,408,12))
        self.assertEqual(day['groups'][0]['seconds'],825)
        self.assertEqual(sum(g['seconds'] for g in day['groups'])+day['other'],2461)
        self.assertIn('garden',day['groups'][0]['label'])
        self.assertNotIn('825',r['preview'])
        self.assertEqual(self.c.approve(r,dict(interpretations=[],suggestion=None))['overview'],day)

    def test_p11(self):
        from tests.test_phase5_quality import PhaseFive
        live=PhaseFive()
        self.addCleanup(live.doCleanups)
        live.setUp()
        a=live.add('Garden poster',2)
        b=live.add('Concert poster',3)
        for key,title in ((a,'First'),(b,'Second')):
            live.activity(action='create',revision=live.activity()['revision'],name=title,items=[key])
        reply=live.ask(question='Show posters')
        self.assertTrue(reply['ambiguous'])
        self.assertIn('Which',live.ask(question='How long on it?')['status'])
        live.ask(question='garden')
        self.assertIn('2 min',str(live.ask(question='How long on it?')['facts']))

    def test_p12(self):
        probe.populate(self.c,False)
        self.c.hosted()
        for failure in (TimeoutError(),OSError(),{'embeddings':[]}):
            self.embed.side_effect=[failure]
            r=self.ask('How long on photography?')
            self.assertEqual(r['measurement']['seconds'],194)
            self.assertIn('Keyword',r['answer']['fallback'])
            # Search fallback is separate from the selected answer writer.
            self.assertIn('ticket',r)
            self.assertNotIn('194',r['preview'])
            self.assertEqual(r['reply']['state'], 'review')
            self.c.ask('cancel')
        self.c.http.assert_not_called()

    def test_p13(self):
        probe.populate(self.c,False)
        self.c.hosted()
        r=self.ask(probe.QUESTION)
        self.c.h.context['deadline']-=91
        self.c.ask('confirm',ticket=r['ticket'])
        self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],376)
        self.c.ask('cancel')
        self.assertIsNone(self.c.h.prior)
        self.assertIn('Which',self.ask('How long on it?')['status'])
        self.c.http.assert_not_called()

    def test_p14(self):
        for i,(q,seed,related,negative,other) in enumerate([
                ('cycling','Cycling commute','Derailleur alignment','Car commute','Gear shift invoice'),
                ('bread','Bread starter','Sourdough hydration','Starter motor','Water supply'),
                ('travel','Travel itinerary','Train departure board','Board meeting','Departure email')]):
            labels=[seed,negative,related,other]
            self.add([(i*300+j*40,30,t,'foreground') for j,t in enumerate(labels)])
            self.scores=dict(zip(labels,(.97,.57,.86,.19)))
            r=self.ask('How long on '+q+'?')
            self.assertEqual({m['label'] for m in r['members'] if m['included']},{seed,related})
            self.assertEqual(r['measurement']['seconds'],60)

    def test_p15(self):
        probe.populate(self.c,False)
        r=self.ask(probe.QUESTION)
        actual={m['label'] for m in r['members'] if m['included']}
        self.assertEqual(actual,set(probe.LABELS[:4]))
        self.assertEqual(sum(d for _,d,_,t in probe.VISITS if t in actual),376)
        self.assertEqual(len(self.batches),1)

    def test_relationship_uses_same_members_and_no_chat(self):
        probe.populate(self.c,False)
        for q in probe.RELATED+['What goes together?']:
            result=self.ask(q)
            self.assertEqual(result['measurement']['seconds'],376)
            self.assertEqual([m['label'] for m in result['members']],probe.LABELS[:4])
            self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],376)
        self.c.http.assert_not_called()

    def test_tentative_requires_confirmation_and_invalidates_review(self):
        probe.populate(self.c,False)
        self.scores[probe.LABELS[2]]=.61
        self.c.hosted()
        result=self.ask(probe.QUESTION)
        self.assertEqual(result['measurement']['seconds'],245)
        self.assertTrue(result['members'][2]['possible'])
        revised=self.c.ask('adjust',index=2,revision=result['revision'])
        self.assertNotIn('ticket',revised)
        self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],376)
        self.c.ask('confirm',ticket=result['ticket'])
        self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],376)
        self.c.http.assert_not_called()

    def test_direct_foreground_in_period_and_retention(self):
        self.add([(10770,60,'Boundary','foreground'),(10810,15,'Boundary','idle')])
        self.assertEqual(self.ask('How long on Boundary this morning?')['measurement']['seconds'],30)
        self.assertEqual(self.ask('How long on Boundary this afternoon?')['measurement']['seconds'],15)
        self.assertNotIn('Boundary',str(self.c.h.prior))
        prep = self.c.request('prepare-forget',scope={'everything':True})
        self.c.request('confirm-forget',ticket=prep['ticket'])
        self.assertIsNone(self.c.h.prior)
        self.c.wait(lambda: not self.c.a.cleaning)
        self.assertIn('Which',self.ask('How long on it?')['status'])

    def test_named_and_followup_use_same_embedding_question(self):
        probe.populate(self.c,False)
        for question in (probe.QUESTION,'Photography par kitna time bitaya?', 'How long on photography?'):
            self.c.ask('cancel')
            self.ask(question)
            self.assertEqual(json.loads(self.embed.call_args.args[1])['input'][0],'photography')

    def test_day_support_survives_narrow_valid_prose(self):
        probe.populate(self.c,True)
        self.c.hosted()
        r=self.ask('Summarize my activities today')
        result=self.c.approve(r,dict(interpretations=[dict(
            text='The titles suggest an interest in mirrorless cameras.',
            evidence=['e1'])],suggestion=None))
        self.assertTrue(result['ai'])
        self.assertIn('41 min 1 s',result['answer']['fact'])
        self.assertIn('mirrorless',result['answer']['interpretation'])
        self.assertNotIn('garden',str(result['facts']))

    def test_two_sessions_lone_inferred_match_not_joined(self):
        self.add([(0,40,'Notebook index','foreground')])
        self.add([(50,20,'Catalog entries','foreground')])
        self.scores={'Notebook index':.95,'Catalog entries':.98}
        r=self.ask('How long on notebook?')
        self.assertEqual(r['measurement']['seconds'],40)
        self.assertEqual(self.ask('What was I doing before Catalog entries?')['facts'],[])

    def test_repeated_phrase_day_and_group_boundaries(self):
        self.add([(i*30,25,label,'foreground') for i,label in enumerate(
            ['Autumn picnic menu','Autumn picnic supplies']*3+['Supplies invoice'])])
        r=self.ask('Summarize my activities today')
        self.assertEqual(r['overview']['groups'][0]['seconds'],150)
        self.assertEqual(r['overview']['groups'][0]['visits'],6)
        self.assertEqual(r['overview']['seconds'],175)

    def test_reference_budget_and_first(self):
        self.add([(i*10,8,'Sorting notes','foreground') for i in range(110)])
        r=self.ask('How long on sorting?')
        self.assertIn('Partial',r['answer']['fact'])
        self.assertTrue(self.c.h.prior['partial'])
        self.assertIn('09:00',str(self.ask('When did I first see it?')['facts']))
        self.assertIn('Partial',self.ask('How long on it?')['answer']['fact'])

    def test_why_counts_excluded_seconds_without_double_counting(self):
        self.add([(0,45,'Tango music','foreground'),(30,30,'Tango steps','foreground')])
        r=self.ask('How long on tango?')
        self.assertEqual(r['measurement']['seconds'],60)
        self.assertEqual(r['measurement']['overlap'],15)
        revised=self.c.ask('adjust',revision=r['revision'],index=0)
        self.assertEqual(revised['measurement']['seconds'],30)
        self.assertEqual(revised['measurement']['excluded'],30)
        self.assertEqual(revised['members'][0]['recorded'],45)

    def test_rejected_inference_and_app_only(self):
        self.add([(0,50,'Sailing practice','foreground'),(70,15,'Harbor location','foreground')])
        def vectors(url,body):
            return {'embeddings': [[1.,0.]]+[
                [.8,.6] if label.startswith('Sailing') else [.80,-.6]
                for label in json.loads(body)['input'][1:]]}
        self.embed.side_effect=vectors
        r=self.ask('How long on sailing?')
        self.assertEqual(r['measurement']['seconds'],50)
        self.assertTrue(r['members'][1]['possible'])
        self.c.ask('cancel')
        self.c.s.timeline.mode='apps'
        self.assertEqual(self.ask('How long on unseen0?')['measurement']['seconds'],50)
        self.assertEqual(self.embed.call_count,1)

    def test_competing_goals_and_corrections_without_literal_seed(self):
        from companion import intelligence
        from doodle_hybrid import Evidence
        rows = [Evidence('a',0,'Orange',group='one'),Evidence('b',1,'Yellow',group='two')]
        scores = {'a':(.92,1.),'b':(.9,.89)}
        self.assertTrue(intelligence.resolve(rows,scores).ambiguous)
        scores['b'] = (.6,.8)
        self.assertEqual(intelligence.resolve(rows,scores).accepted,{'a'})

    def test_quoted_period_is_data_and_date_changes_require_a_new_subject(self):
        self.add([(0,20,'Evening','foreground')])
        r=self.ask('Find “Evening”')
        self.assertEqual(r['measurement']['seconds'],20)
        self.assertNotIn('evening',r['scope'])
        self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],20)
        self.assertIn('Which',self.ask('How long on it yesterday?')['status'])

    def test_duplicate_label_one_embedding_distinct_visits(self):
        self.add([(i*120,50,'Pottery basics','foreground') for i in range(8)])
        r=self.ask('How much time did I spend on pottery?')
        self.assertEqual(self.batches,[['Pottery basics']])
        self.assertEqual(len(r['members']),8)
        self.assertEqual(r['measurement']['seconds'],400)
        self.assertEqual(len(self.ask('When did I first see it?')['facts']),1)
        self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],400)
