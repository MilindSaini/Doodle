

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
    packet = json.loads(json.loads(data)['messages'][1]['content'])
    aliases = [r['id'] for r in packet['observations'] if r['label'].startswith('Rainwater')]
    assert len(aliases) == 2
    answer = dict(interpretations=[dict(text='The titles suggest a likely interest in collecting rainwater.',
                                        evidence=aliases)],
                  suggestion=dict(text='You could revisit the tank-size page.',evidence=aliases[-1:]))
    return {'message':{'content':json.dumps(answer)}}
