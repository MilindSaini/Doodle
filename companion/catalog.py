"""Normalize provider listings. Unknown capability or cost is never a positive match."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .configuration import check_model
from .events import integer, require


@dataclass(frozen=True)
class Model:
    id: str
    name: str
    cost: str
    context: int
    features: frozenset

    def matches(self, query='', cost='', features=(), minimum=0):
        text = (self.id + ' ' + self.name).casefold()
        return (all(t in text for t in query.casefold().split()) and
                (not cost or cost == self.cost) and self.context >= minimum
                and self.features.issuperset(features))

    def caption(self):
        context = f'{self.context:,} context' if self.context else 'context unknown'
        return ' · '.join([self.cost, context, *sorted(self.features)])


def price(pricing):
    try:
        values = [Decimal(str(pricing[k])) for k in ('prompt', 'completion')]
        values += [Decimal(str(pricing.get('request', 0)))]
        if all(n.is_finite() and n >= 0 for n in values):
            return 'Paid' if any(values) else 'Free'
    except (InvalidOperation, TypeError, KeyError):
        pass
    return 'Unknown price'


def remote(info):
    return any(info.get(k) for k in ('remote_host', 'remote_model', 'remote'))


def parse(provider, item):
    local = provider == 'ollama'
    model = check_model(provider, item['name' if local else 'id'])
    require(not local or not remote(item))
    arch = item.get('architecture') or {}
    caps = set(item.get('supported_parameters') or []) | set(item.get('capabilities') or [])
    features = set()
    if 'text' in (arch.get('output_modalities') or []) or 'completion' in caps:
        features.add('Text')
    if 'image' in (arch.get('input_modalities') or []) or 'vision' in caps:
        features.add('Vision')
    if caps.intersection({'reasoning', 'include_reasoning', 'thinking'}):
        features.add('Reasoning')
    if caps.intersection({'structured_outputs', 'response_format'}):
        features.add('Structured')
    context = item.get('context_length') or 0
    name = item.get('name') or model
    require(type(name) is str)
    return Model(model, ' '.join(name.split())[:120], 'Local' if local else price(item.get('pricing')),
                 context if integer(context) else 0, frozenset(features))


def normalize(provider, response):
    items = response['models' if provider == 'ollama' else 'data']
    require(isinstance(items, list) and len(items) <= 5000)
    models = {}
    for item in items:
        try:
            record = parse(provider, item)
            models[record.id] = record
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return sorted(models.values(), key=lambda m: m.id.casefold())
