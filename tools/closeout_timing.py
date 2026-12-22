"""Fictional clock trace in milliseconds. No session bus or active desktop."""
import json
from tests.test_recovery import RecoveryTests, T


def replay(visits=20, duration=5000, scheduling=0, transport=0):
    case = RecoveryTests()
    try:
        case.setUp()
        def at(ms):
            case.mono = ms / 1000
            case.wall = T + case.mono
        total = 0
        for i in range(visits):
            focus = i * (duration + transport)
            boundary = focus + duration
            stable = focus + 450
            approved = stable + scheduling
            ack = approved + transport
            trace = dict(focus=focus, stable=None, permission=None, ack=None, start=None,
                         boundary=boundary, confirmed_end=None, written=0)
            if ack < boundary:
                at(ack)
                case.start()
                trace.update(stable=stable, permission=approved, ack=ack, start=ack)
                for tick in range(ack+30000,boundary,30000):
                    at(tick)
                    case.tracker.checkpoint('editor','foreground').result(3)
                at(boundary+transport)
                case.tracker.finish(transport_ms=transport).result(3)
                saved = round(case.read()[0]['seconds']*1000)
                assert saved == boundary-ack
                total += saved
                trace.update(confirmed_end=boundary, written=saved)
            trace['display_s'] = round(total/1000)
            yield trace
        assert sum(round(r['focus_seconds']*1000) for r in case.read('summary')) == total
    finally:
        case.doCleanups()


if __name__ == '__main__':
    for options in [dict(visits=1,duration=300), {}, dict(visits=1,duration=60000),
                    dict(visits=2,scheduling=25,transport=10)]:
        for event in replay(**options):
            print(json.dumps(event))
