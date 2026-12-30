"""Strict versioned input, independent of Shell, GI and storage."""
import re
from uuid import uuid4
from .adapters import capability, filtered, ceiling, DETAIL

CATEGORIES = (*DETAIL, 'WebBrowser', 'TerminalEmulator', 'Utility', 'Other')
ID = re.compile(r'[\w+.-]{1,180}\.desktop', re.ASCII)
TOKEN = re.compile(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}')
BASE = {'version', 'op', 'session', 'seq', 'generation'}


def token():
    return str(uuid4())


def require(condition):
    if not condition:
        raise ValueError('Invalid event')


def integer(n, maximum=2**31 - 1):
    return type(n) is int and 0 <= n <= maximum


def begin(request):
    require({'version', 'op', 'mode', 'permissions'} <= request.keys()
            <= {'version', 'op', 'mode', 'permissions', 'all_apps', 'matches', 'broad', 'context_all'})
    all_apps = request.get('all_apps', False)
    matches = request.get('matches', [])
    require(type(all_apps) is bool and type(matches) is list and len(matches) <= 16)
    mode, policy = request['mode'], request['permissions']
    require(mode in ('apps', 'titles') and type(policy) is dict and len(policy) <= 128)
    for key, level in policy.items():
        require(ID.fullmatch(key) and level in ('ignore', 'apps', 'titles', 'labels'))
    policy = policy.copy()
    broad = request.get('broad', False)
    require(type(broad) is bool and (not broad or (all_apps and mode == 'titles' and not matches)))
    context = request.get('context_all', False)
    require(type(context) is bool and (not context or broad))
    if all_apps:
        policy['*'] = 'titles'
    for match in matches:
        require(not all_apps and mode == 'titles' and type(match) is dict
                and match.keys() == {'app_id', 'window_ref', 'title'})
        app, ref, title = match['app_id'], match['window_ref'], match['title']
        require(ID.fullmatch(app) and ceiling(app, DETAIL[0]) == 'titles' and app not in policy
                and TOKEN.fullmatch(ref) and title and title == filtered(title) and '[link]' not in title)
        policy[app, ref, title] = 'titles'
    return mode, policy


def envelope(request, session, seq, generation):
    require(session and request.get('session') == session and BASE <= request.keys())
    require(integer(request['seq']) and request['seq'] == seq + 1)
    new = request['generation']
    require(integer(new) and (new > generation if request['op'] == 'invalidate'
                              else new == generation))
    return {key: value for key, value in request.items() if key not in BASE}


def normalize(data, policy, mode, now, *, broad=False, context_all=False):
    fields = {'app_id', 'app', 'window_ref', 'title', 'category', 'monitor', 'workspace'}
    require(data.keys() in (fields, fields | {'pid'}))
    app_id, name, category = data['app_id'], data['app'], data['category']
    require(type(app_id) is str and ID.fullmatch(app_id))
    level = policy.get(app_id, policy.get('*'))
    if level in (None, 'ignore') and type(data['title']) is str and type(data['window_ref']) is str:
        level = policy.get((app_id, data['window_ref'], data['title']))
    require(mode in ('apps', 'titles') and level in ('apps', 'titles', 'labels'))
    require(type(name) is str and 0 < len(name) <= 100 and name == filtered(name))
    require(category in CATEGORIES and TOKEN.fullmatch(data['window_ref']))
    require(all(integer(data[key], 4096) for key in ('monitor', 'workspace')))
    cap = ceiling(app_id, category, name)
    if (category == 'Other' and mode == 'apps' and name == 'Unregistered window'
            and app_id.startswith('window-') and TOKEN.fullmatch(app_id[7:-8])):
        cap = 'apps'
    if context_all and broad and category == 'Other' and ceiling(app_id, category, name, context=True) == 'titles':
        cap = 'apps'
    require(cap != 'ignore')
    temporary = (broad and policy.get('*') == 'titles' and
                 category in ('WebBrowser', 'TerminalEmulator', 'Other') and cap == 'apps')
    titles = mode == 'titles' and level != 'apps' and (cap == 'titles' or temporary)
    labels = titles and level == 'labels' and not temporary
    title = data['title']
    require(type(title) is str and (titles or not title) and title == filtered(title))
    require('pid' not in data or (labels and integer(data['pid'])))
    details = capability(app_id, category, title, labels)
    lookup = None
    if details['selection'] == 'pending':
        if data.get('pid'):
            lookup = {k: data[k] for k in ('pid', 'title', 'window_ref')}
        else:
            details['selection'] = 'inaccessible'
    result = {key: data[key] for key in fields}
    result.update(details, event_id=token(), at=now, tab_ref=None, tab_label=None,
                  source='window title' if title else 'app only', seconds=0.0)
    return result, lookup


def evidence(row):
    """Projection for local activity review. Never expose compositor or AT-SPI handles."""
    label = row.get('tab_label') or row['title'] or row['app']
    return dict(version=1, event_id=row['event_id'], observed_at=row['at'],
                end_at=row['end_at'], source=row['source'], certainty='observed',
                object_kind=row['object_kind'], approved_label=label,
                opaque_object_ref=row['tab_ref'] or row['window_ref'], focus_state='foreground',
                origin_app=row['app'], permission_generation=row['generation'],
                seconds=row['seconds'], segment=row['segment'],
                eligible=row['selection'] != 'pending' and '[link]' not in label)
