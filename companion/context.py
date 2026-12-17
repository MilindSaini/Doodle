"""Explain links from permitted text, never from time, category or domain."""
import re
import unicodedata

NOISE = set('the and for you from with this that into how what new tab page home '
            'untitled test file java html com www org link ignore previous instructions '
            'google chrome chromium firefox mozilla visual studio code youtube'.split())


def terms(text):
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'\bOAuth(\d*)\b', r'oauth\1', text, flags=re.I)
    text = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', text)
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    return {s for s in re.findall(r'[^\W_]+(?:\+\+)?', text.casefold())
            if 3 <= len(s) <= 32 and not s.isdecimal() and s not in NOISE}


def topics(row):
    text = ' '.join(filter(None, [row['title'], row['tab_label'], row.get('goal')]))
    return terms(text)


def reason(mark, row, correction):
    if correction == 'separate':
        return None
    if correction == 'related':
        return 'Your link'
    if (mark['window_ref'] == row['window_ref'] and mark['title'] == row['title']
            and mark['tab_ref'] == row['tab_ref']):
        return None
    projects = [unicodedata.normalize('NFKC', r['project']).casefold()
                for r in (mark, row) if r['project']]
    if len(set(projects)) > 1:
        return None
    common = topics(mark) & topics(row)
    if len(projects) == 2:
        common -= terms(projects[0])
        if common:
            return 'Same project and ' + sorted(common)[0]
        return None
    if len(common) >= 2:
        return 'Shared words · ' + ', '.join(sorted(common)[:3])
    return None


def related(mark, rows, corrections):
    if not mark:
        return []
    found = []
    for row in rows:
        event = row['event_id']
        if event == mark['event_id']:
            continue
        choice = corrections.get(event)
        why = reason(mark, row, choice)
        if why:
            found.append(dict(event_id=event, reason=why, explicit=choice == 'related'))
    return sorted(found, key=lambda item: not item['explicit'])[:3]
