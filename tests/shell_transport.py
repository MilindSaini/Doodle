

# Appended only to a temporary test copy by tests.shell_smoke.
def request(connection, path, data=None, key=None, limit=None):
    assert connection.host == '127.0.0.1' and not key
    if path == '/api/status':
        return {'cloud':{'disabled':True}}
    if path == '/api/tags':
        return {'models':[{'name':'fixture:1b'}]}
    if path == '/api/show':
        return {'details':{'format':'gguf'},'capabilities':['completion']}
    assert path == '/api/chat'
    from pathlib import Path
    import resource
    spy = Path.home()/'fixture-calls'
    previous = spy.read_text().splitlines() if spy.exists() else []
    with spy.open('a') as stream:
        stream.write(json.dumps([data.decode(),resource.getrusage(resource.RUSAGE_SELF).ru_maxrss])+'\n')
    assert json.loads(data)['model'] == 'fixture:1b'
    packet = json.loads(json.loads(data)['messages'][1]['content'])
    if previous and json.loads(previous[-1])[0] == data.decode():
        # Only a second approved attempt gets the invented claim.
        bad = dict(message='You submitted the application.') if packet.get('task') == 'general' else dict(
            interpretations=[dict(text='You completed a booking.',evidence=['e1'])],suggestion=None)
        return {'message':{'content':json.dumps(bad)}}
    if packet.get('task') == 'general':
        assert set(packet) == {'task','question'}
        return {'message':{'content':json.dumps(dict(message='A terrarium is a miniature garden in glass.'))}}
    aliases = [r['id'] for r in packet['observations'] if r['label'].startswith('Rainwater')]
    assert len(aliases) == 2
    tank = next(r['id'] for r in packet['observations'] if 'tank sizes' in r['label'])
    answer = dict(interpretations=[dict(text='The titles suggest a likely interest in collecting rainwater.',
                                        evidence=aliases)],
                  suggestion=dict(text='You could revisit the tank-size page.',evidence=[tank]))
    return {'message':{'content':json.dumps(answer)}}
