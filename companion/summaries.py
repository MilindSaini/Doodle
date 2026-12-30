"""One preview, one consent, one cancellable request. No raw answers in memory."""
from datetime import date
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .events import integer, require, token
from . import configuration
from .inference import Gateway, TRIAL
from .providers import fixture, local_evidence
from .worker import Worker


def reserve(limit, root=None):
    """The sole service instance owns one date/count pair. Fail closed on corruption."""
    require(integer(limit, 100) and limit > 0)
    base = root or Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state')
    directory = base / 'where-was-i'
    require(directory.is_absolute() and not directory.is_symlink())
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(directory.stat().st_uid == os.getuid() and not directory.stat().st_mode & 0o077)
    path = directory / 'attempts.json'
    require(not path.is_symlink())
    today, count = date.today().isoformat(), 0
    if path.exists():
        require(path.is_file() and path.stat().st_size <= 128)
        stored = json.loads(path.read_text())
        require(integer(stored['count'], 100) and stored['date'] <= today)
        if stored['date'] == today:
            count = stored['count']
    require(count < limit)
    with NamedTemporaryFile(mode='w', dir=directory, delete=False) as f:
        json.dump(dict(date=today, count=count+1), f)
    os.replace(f.name, path)
    return count + 1


class Summaries:
    def __init__(self):
        self.worker = Worker()
        self.clear()

    def clear(self):
        self.worker.cancel()
        self.config = self.ticket = self.preferences = self.origin = self.source = None
        self.aliases = []
        self.state = {'status': 'Local rules'}

    def handle(self, op, data, timeline, notify):
        if op not in ('preview', 'confirm', 'rules'):
            return False
        try:
            if op == 'confirm':
                require(self.ticket and data == {'ticket': self.ticket} and self.config)
                self.confirm(timeline, notify)
            else:
                self.clear()
                if op == 'preview':
                    self.preview(data, timeline)
                else:
                    require(not data)
        except Exception:
            self.clear()
            self.state = {'status': 'Local rules · check model, marker, keyring or daily limit'}
        return True

    def preview(self, data, timeline):
        demo = data['demo']
        automatic_scope = data == {'demo': 'auto'}
        require(automatic_scope or type(demo) is bool)
        self.preferences = configuration.load()
        if data.keys() == {'demo'}:
            provider = self.preferences['default_provider']
            if provider == 'rules':
                self.state = {'status': 'Local rules · select a default in AI Models'}
                return
            if automatic_scope:
                # Older Shell clients must never silently substitute a connection test.
                demo = False
            settings = self.preferences['profiles'][provider]
            self.limit = self.preferences['daily_request_limit']
        else:
            # A Phase 3 Shell may still be loaded immediately after update.
            require(not configuration.path().exists() and
                    data.keys() == {'provider', 'model', 'demo', 'limit'})
            provider = {'local': 'ollama', 'hosted': 'openrouter'}[data['provider']]
            require(provider == 'ollama' or data['model'] == TRIAL)
            require(integer(data['limit'], 10) and data['limit'] > 0)
            self.limit = data['limit']
            settings = configuration.profile(provider, data['model'])
        if not demo and provider != 'ollama':
            self.state = {'status': 'Local rules · session topics require local Ollama'}
            return
        view = None if demo else (timeline.view(restricted=True) if getattr(timeline, 'broad', False) else timeline.view())
        automatic = bool(view and not view['mark'])
        if automatic:
            if not view['suggestions']:
                self.state = {'status': 'Mark work or visit two places sharing at least two topic words.'}
                return
            # Use a temporary reference for this single preview. Never create a user marker.
            view = dict(view, mark=view['recent'][0], links=view['suggestions'])
        if automatic_scope and not demo and not view['links']:
            self.state = {'status': 'No related places yet. Visit two permitted places with shared topics.'}
            return
        evidence = fixture() if demo else local_evidence(view)
        if automatic_scope and not demo:
            reference, *places = evidence['events']
            if not any(len(set(reference['topics']).intersection(row['topics'])) >= 2 for row in places):
                self.state = {'status': 'Not enough shared topics in the permitted titles or labels.'}
                return
        outgoing = Gateway(provider, settings).preview(evidence)
        self.ticket = token()
        self.config = dict(provider=provider, settings=settings, evidence=evidence)
        self.aliases = [] if demo else [r['event_id'] for r in view['links']]
        self.source = configuration.PROVIDERS[provider] + (' demo' if demo else ' · local model')
        if automatic:
            self.source += ' · latest place as reference'
        destination = settings['url'] or ('http://127.0.0.1:11434' if provider == 'ollama'
                                          else 'https://openrouter.ai/api/v1')
        warning = ''
        if provider == 'nvidia':
            destination = configuration.NVIDIA_URL
            warning = ' · NVIDIA credits may apply'
        elif provider == 'custom' or settings['paid']:
            warning = ' · charges possible'
        elif provider == 'openrouter':
            warning = ' · zero price required'
        destination += '/api/chat' if provider == 'ollama' else '/chat/completions'
        from . import native
        if provider in native.BASE:
            destination = native.BASE[provider] + native.path(provider, settings['model'])
            warning = ' · charges possible'
        self.origin = dict(source=self.source, model=settings['model'], demo=demo,
                           count=len(evidence['events']))
        self.state = dict(**self.origin, ticket=self.ticket, status=self.source + ' · ' + destination + warning +
                          f' · limit {self.limit}/day · review before sending',
                          preview=json.dumps(outgoing, ensure_ascii=False))

    def changed(self):
        if self.preferences is None:
            return False
        try:
            return self.preferences != configuration.load()
        except Exception:
            return True

    def confirm(self, timeline, notify):
        require(not self.changed())
        config, self.config = self.config, None
        ticket = self.ticket
        scope = timeline.session, timeline.generation
        self.state = dict(**self.origin, pending=True, stage='Sending request…',
                          status=self.source + ' · waiting')

        def done(result):
            if (ticket != self.ticket or not self.state.get('pending') or
                    scope != (timeline.session, timeline.generation)):
                return
            if self.changed():
                self.clear()
                notify([*scope, 'model', ticket])
                return
            if not isinstance(result, dict):
                result = {'status': 'Invalid response'}
            presentation = {}
            status = 'Local rules · optional model unavailable or unverified'
            try:
                links = result['links']
                require(type(links) is list and len(links) <= 3)
                events = {e['id']: e for e in config['evidence']['events']}
                reference = events['e1']
                checked, sentences = [], []
                for other, words in links:
                    # Bind the worker's checked words to this exact preview once more.
                    require(other != 'e1' and other in events)
                    shared = set(reference['topics']).intersection(events[other]['topics'])
                    require(len(words) == 2 and set(words) <= shared and len(set(words)) == 2)
                    first, second = reference['category'], events[other]['category']
                    noun = 'examples' if self.origin['demo'] else 'observations'
                    subject = (f'Two {first} {noun}' if first == second else
                               f'The {first} and {second} {noun}')
                    sentences.append(f'{subject} share “{words[0]}” and “{words[1]}”.')
                    target = self.aliases[int(other[1:])-2][:6] if self.aliases else other
                    checked.append(target + ' shares ' + ' and '.join(words) + ' with the reference')
                status = self.source + (' · Possible connection · ' + ' / '.join(checked)
                                        if checked else ' · no supported link returned')
                # Validation discards model prose. Describe only the checked intersections.
                if checked:
                    presentation = dict(**self.origin, kind='links', body=' '.join(sentences))
                stage = 'Model responded'
            except (KeyError, IndexError, TypeError, ValueError):
                stage = 'No verified response'
                if result.get('status') in ('Key rejected', 'Access denied', 'Credits required',
                        'Provider timed out', 'Rate limited', 'Provider offline', 'Invalid response',
                        'Endpoint or model unavailable', 'Save a valid key in the keyring first', 'Model missing from catalogue'):
                    status = 'Local rules · ' + result['status']
            if integer(result.get('tokens')):
                status += f" · {result['tokens']} tokens"
            self.state = {**presentation, 'stage': stage, 'status': status + f' · {attempt}/{self.limit} today'}
            notify([*scope, 'model', ticket])

        attempt = reserve(self.limit)
        self.worker.start('companion.inference', config, done, 70000)
