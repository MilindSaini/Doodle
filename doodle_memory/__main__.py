"""Offline demonstration and local history utility."""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from . import History, Writer, default_root

def demo():
    with TemporaryDirectory() as temp:
        base=datetime(2026,12,16,10,tzinfo=timezone(timedelta(hours=5,minutes=30)))
        now=[base.timestamp()+86400]
        writer=Writer(Path(temp)/'history',clock=lambda:now[0],zone=base.tzinfo)
        writer.ready.result(3)
        token=writer.begin()
        for i,(app,title,seconds) in enumerate([
                ('VS Code','JWTAuthFilter.java — DemoStore',540),
                ('Brave','JWT authentication reference',180),
                ('Terminal','This title must never be stored',60)]):
            e=dict(event_id=f'e{i}',app_id=app.lower().replace(' ','')+'.desktop',
                   app=app,category=('Development','WebBrowser','TerminalEmulator')[i],title=title,at=(base+timedelta(minutes=i*10)).isoformat(),
                   seconds=seconds,marked=i==0,goal='Fix JWT authentication',
                   next_step='Check the token expiry test',workspace=2,monitor=1)
            if not writer.submit(token,e,permission='app' if i==2 else 'title',
                                 save_titles=True,save_notes=True,terminal=i==2):
                raise RuntimeError('Demo input rejected')
        writer.request('close').result(3)
        with History(Path(temp)/'history',clock=lambda:now[0]) as db:
            print('Fictional activity after reopening the database:')
            print(db.summary())
            print(json.dumps(json.loads(db.context(day='2026-12-16')),indent=2))
            now[0]=base.timestamp()+8*86400
            print('After advancing the clock eight days:',db.summary())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['demo','reboot-demo','resume','summary','breakdown','day','search','context','purge','forget'])
    parser.add_argument('--day',help='Local date YYYY-MM-DD')
    parser.add_argument('--query',default='')
    parser.add_argument('--marked',action='store_true',help='Only marked evidence in context, day or search')
    parser.add_argument('--all',action='store_true')
    parser.add_argument('--confirm',action='store_true')
    parser.add_argument('--root',type=Path,default=default_root())
    a=parser.parse_args()
    if a.command=='demo': return demo()
    if a.command=='reboot-demo':
        from .reboot_demo import demo as reboot
        return reboot()
    if a.command in ('day','context','breakdown') and not a.day: parser.error('Supply --day')
    if a.command=='search' and not a.query.strip(): parser.error('Supply --query')
    if a.command=='forget' and (not a.confirm or bool(a.day)==a.all):
        parser.error('Use --confirm and exactly one of --day or --all')
    if not (a.root/'history.sqlite3').exists():
        if a.command!='purge': print('No database at this location.')
        return
    from companion.adapters import registered
    with History(a.root, registry=registered) as db:
        if a.command=='purge': return  # Opening performs cleanup.
        if a.command=='resume': result=db.resume()
        elif a.command=='summary': result=db.summary(a.day)
        elif a.command=='breakdown': result=db.breakdown(day=a.day)
        elif a.command=='context': result=json.loads(db.context(day=a.day,query=a.query,marked_only=a.marked))
        elif a.command=='forget': result={'deleted_spans':db.forget(day=a.day,everything=a.all)}
        else: result=db.recent(day=a.day,query=a.query,marked_only=a.marked)
        print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    os.umask(0o077)
    main()
