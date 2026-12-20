"""Exercise real Doodle service logic using a temporary database and simulated providers."""
from tests.test_live_regressions import Solar, FIRST, SECOND, TEXT, STEP


def replay():
    scenario = Solar()
    try:
        scenario.setUp()
        scenario.add(FIRST,12)
        scenario.add(SECOND,20)
        scenario.hosted()
        scenario.http.side_effect = scenario.transport
        review = scenario.ask(question='What connects these activities?')
        scenario.http.assert_not_called()
        result = scenario.ask('confirm',ticket=review['ticket'])
        scenario.ask('dismiss')
        scenario.step('invalidate')
        first = scenario.ask(question='When did I first see it?')
        total = scenario.ask(question='How long?')
        scenario.add('Cinema listings',5)
        scenario.ask('confirm',ticket=scenario.ask(question='solar')['ticket'])
        paths = [c.args[1] for c in scenario.http.call_args_list]
        return {
            'solar.explanation': result['answer']['interpretation'],
            'solar.suggestion': result['answer']['suggestion'],
            'solar.first': FIRST in first['answer']['fact'] and scenario.first in first['answer']['fact'],
            'solar.duration': total['answer']['fact'],
            'nvidia.simulated_catalogue_calls': sum(path.endswith('/models') for path in paths),
            'nvidia.simulated_generation_calls': sum(path.endswith('/chat/completions') for path in paths),
        }
    finally:
        scenario.doCleanups()


def check(report):
    expected = {
        'solar.explanation': TEXT, 'solar.suggestion': STEP, 'solar.first': True,
        'solar.duration': '0 min 32 s of recorded foreground time.',
        'nvidia.simulated_catalogue_calls': 1, 'nvidia.simulated_generation_calls': 2,
    }
    for name, want in expected.items():
        if report.get(name) != want:
            raise AssertionError(f'{name} · expected {want!r}, got {report.get(name)!r}')


if __name__ == '__main__':
    print('Fictional activity and simulated NVIDIA replies. No desktop or network access.')
    results = replay()
    check(results)
    for case, value in results.items():
        print(f'PASS  {case} · {value}')
