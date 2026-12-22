"""Fictional Phase 5 closeout only. Fixed clock, temporary SQLite and real local BGE."""
import json
from dataclasses import replace
from datetime import datetime, timedelta
from itertools import combinations
from unittest.mock import patch
from companion import bge_worker
from doodle_hybrid import discovery as d
from tests.test_ai_replay import Replay
from tests.test_phase57 import question
from tools import phase5_probe as probe

D4 = ['Invitation designs.txt','Laptop recycling.txt','Banquet hall quotes.rtf','Guest list spreadsheet.txt']
def cases():
    for i in range(20,29):
        yield str(i),question(i).split(', ')+['Transit timetable','Text size preferences'],[0,1,2]
    for key,labels,want in [
        ('D4',D4,[0,2,3]),('reverse',D4[::-1],[0,1,3]),
        ('short',[x[:-4] for x in D4],[0,2,3]),
        ('format',D4+['Battery recycling.rtf'],[0,2,3]),
        ('dev',['Venue hire estimates','Invitations','Attendee list','Device disposal'],[0,1,2]),
        ('ambiguous',['Tickets','Notes','Quotes','List'],[]),
        ('shared',['Camera lens comparison','Exposure settings','Security camera sign-in'],[0,1]),
        ('held1',['Violin tuning','Orchestra rehearsal','Sheet music','Kitchen plumbing','Laundry'],[0,1,2]),
        ('held2',['Wildlife sightings','Printer queue','Bird migration','Nesting habits','Window preferences'],[0,2,3]),
        ('held3',['Watercolor pigments','Brush techniques','Canvas preparation','Calendar settings','Train departures'],[0,1,2]),
        ('negative',['Payroll','Luggage','Headphones','Soil','Canoe'],[])]:
        yield key,labels,want

def replay(key,labels,want):
    c=Replay()
    try:
        c.setUp()
        c.preferences.get_string.side_effect=lambda k:'bge' if k=='hybrid-backend' else ''
        w=c.a.writer
        sid=w.begin()
        for i,label in enumerate(labels):
            name='Surface'+str(i)
            if key=='D4':
                name='Text Editor' if label.endswith('.txt') else 'LibreOffice 26.2 Writer'
                label+= ' [link] - Text Editor' if label.endswith('.txt') else ' (read-only) — LibreOffice Writer'
            at=datetime.fromisoformat(c.day+'T09:00')+timedelta(seconds=i*5)
            event=dict(app=name,app_id=name.replace(' ','')+'.desktop',title=label,category='Office',
                       event_id=str(i),at=at.astimezone().isoformat(),seconds=5)
            assert w.submit(sid,event,permission='title',save_titles=True)
        w.request('flush').result(3)
        queries=['What was I exploring?','What was I working on?'] if key.isdigit() else probe.RELATED
        for q in queries:
            c.ask('cancel')
            scores=[]
            batch=[]
            support_only=[]
            def matrix(*args):
                result=original(*args)
                batch.append(result)
                scores.append([(a,b,round(v,4)) for (a,b),v in result[1].items()])
                return result
            original=d.matrix
            trace=[]
            original_rank=d.rank
            def rank(*args,**kwargs):
                result=original_rank(*args,trace=trace,**kwargs)
                # Remove only the return-order cue inside the group pass.
                # Preserve candidate ordering, labels and all model scores.
                grouping=d.bge_groups
                def without_time(rows,*params):
                    return grouping([replace(row,at=0) for row in rows],*params)
                with (patch.object(d,'matrix',side_effect=batch),
                      patch.object(d,'bge_groups',without_time),
                      patch.object(d,'resolve_rivals',return_value=None)):
                    control=original_rank(*args,**kwargs)
                support_only.extend(control['decision']['accepted'])
                return result
            with patch.object(d,'matrix',matrix),patch.object(d,'rank',rank):
                r=c.ask(question=q,englishVersion=1,**c.dates)
            assert r['answer']['retrieval']=='Local BGE Small English'
            members=r.get('members',[])
            def positions(included):
                return sorted(i for i,n in enumerate(labels) if any(m['label'].startswith(n)
                              and m['included']==included for m in members))
            got=positions(True)
            rows=[x['content'] for x in c.jobs[-1]['rows']]
            control=sorted(i for i,n in enumerate(labels)
                           if any(rows[j] == n.rsplit('.',1)[0] for j in support_only))
            pairs=lambda a:set(combinations(a,2))
            p,t=pairs(got),pairs(want)
            # Keep automatic and explicitly assisted outcomes independent.
            initial = c.h.context.get('decision')
            corrected = None
            if got != want and want and members:
                current = r
                for i,m in enumerate(members):
                    desired = any(m['label'].startswith(labels[j]) for j in want)
                    if m['included'] != desired:
                        current=c.ask('adjust',revision=current['revision'],index=i)
                corrected=sorted(i for i,n in enumerate(labels) if any(
                    m['label'].startswith(n) and m['included'] for m in current['members']))
                assert current['measurement']['seconds']==len(corrected)*5
                if corrected:
                    follow=c.ask(question='How long did I spend on it?',englishVersion=1,**c.dates)
                    assert follow['measurement']['seconds']==len(corrected)*5
                    first=c.ask(question='When did I first see it?',englishVersion=1,**c.dates)
                    assert labels[min(corrected)].split('.')[0] in str(first['facts'])
            yield dict(key=key,question=q,labels=labels,want=want,got=got,other=positions(False),
                       fact=r['answer']['fact'],exact=got==want,missed=5*len(set(want)-set(got)),
                       extra=5*len(set(got)-set(want)),tp=len(p&t),fp=len(p-t),fn=len(t-p),
                       trace=trace,scores=scores,support_only=control,decision=initial,corrected=corrected,rows=rows)
        c.keys.assert_not_called()
        c.http.assert_not_called()
    finally:
        c.doCleanups()

if __name__=='__main__':
    bge_worker.check()
    for args in cases():
        for row in replay(*args):
            print(json.dumps(row),flush=True)
