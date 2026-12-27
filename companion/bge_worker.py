"""Standalone isolated entry point and stdlib-only client for the private BGE pipe."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

REV = 'ea104dacec62c0de699686887e3f920caeb4f3e3'
SHA = 'bf64d05457cb391fa88d045faf5927a15ea36d96228ddf23ea970087afdc1197'
LIMIT = 16
ROOT = Path(os.getenv('XDG_DATA_HOME') or Path.home()/'.local/share')/'doodle-bge/phase5.8-v1'
ERRORS = {
    'missing':'BGE missing. Complete Section 12 setup.',
    'integrity':'BGE revision or checksum mismatch. Verify Section 12 files.',
    'runtime':'BGE runtime unavailable. Check venv packages and CPU provider.',
    'invalid':'Invalid BGE tokenizer, graph or scores. Run the Section 12 check.',
    'timeout':'BGE timed out. Run Check local readiness.',
}


class Unavailable(RuntimeError):
    pass


def backend(settings):
    value = (settings.get_string('hybrid-backend')
             if settings.props.settings_schema.has_key('hybrid-backend') else '')
    if value in ('keywords','minilm','bge'):
        return value
    return 'minilm' if settings.get_boolean('hybrid-minilm') else 'keywords'


def require(ok):
    if not ok:
        raise ValueError


def validate(data, count, named):
    require(data['revision'] == REV and data['order'] == list(range(count))
            and all(type(i) is int for i in data['order']))
    require(type(data['truncated']) is int and 0 <= data['truncated'] <= count+named)
    for key,size in [('query',count if named else 0),('pairs',count*(count-1)//2)]:
        values = data[key]
        require(type(values) is list and len(values)==size and
                all(type(x) in (float,int) and math.isfinite(x) and -1<=x<=1 for x in values))
    return data


def score(labels, topic=''):
    python = ROOT/'venv/bin/python'
    if not ROOT.is_absolute() or not python.is_file() or ROOT.is_symlink():
        raise Unavailable(ERRORS['missing'])
    try:
        require(0<len(labels)<=32 and all(type(x) is str and 0<len(x)<=300 for x in labels))
        payload = json.dumps(dict(labels=labels,topic=topic),ensure_ascii=False).encode()
        require(len(payload)<=65536)
        env = dict(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
                   TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1')
        result = subprocess.run([str(python),'-I','-B',str(Path(__file__).resolve())],
            input=payload,env=env,cwd='/',timeout=8,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,check=True)
        require(len(result.stdout)<=16384)
        data=json.loads(result.stdout)
        if data.get('error') in ERRORS:
            raise Unavailable(ERRORS[data['error']])
        return validate(data,len(labels),bool(topic))
    except subprocess.TimeoutExpired:
        raise Unavailable(ERRORS['timeout']) from None
    except (OSError,subprocess.SubprocessError):
        raise Unavailable(ERRORS['runtime']) from None
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError):
        raise Unavailable(ERRORS['invalid']) from None


def check():
    return score(['A musical instrument','A train timetable'],'travel')


def verify(directory):
    if directory.is_symlink() or any((directory/name).is_symlink() for name in
                                      ('REVISION','SHA256SUMS','model_int8.onnx','tokenizer.json')):
        return False
    if (directory/'REVISION').read_text().strip()!=REV:
        return False
    lines=(directory/'SHA256SUMS').read_text().splitlines()
    hashes={name:digest for digest,name in (line.split() for line in lines)}
    if hashes.get('model_int8.onnx')!=SHA or set(hashes)!={'tokenizer.json','model_int8.onnx'}:
        return False
    for name,digest in hashes.items():
        with (directory/name).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
                return False
    return True


def infer(directory, labels, topic):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(directory/'tokenizer.json'))
    pad=tok.token_to_id('[PAD]')
    require(pad is not None)
    tok.enable_padding(pad_id=pad,pad_token='[PAD]')
    tok.enable_truncation(max_length=128)
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=opt.inter_op_num_threads=1
    opt.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    for scope in ('intra_op','inter_op'):
        opt.add_session_config_entry('session.'+scope+'.allow_spinning','0')
    session=ort.InferenceSession(str(directory/'model_int8.onnx'),sess_options=opt,
                                 providers=['CPUExecutionProvider'])
    require(session.get_providers()==['CPUExecutionProvider'])
    types={'tensor(int64)':np.int64,'tensor(int32)':np.int32}
    def encode(texts):
        batch=tok.encode_batch(texts,add_special_tokens=True)
        values={'input_ids':[t.ids for t in batch],'attention_mask':[t.attention_mask for t in batch],
                'token_type_ids':[t.type_ids for t in batch]}
        feed={n.name:np.asarray(values[n.name],dtype=types[n.type]) for n in session.get_inputs()}
        require({'input_ids','attention_mask'}<=feed.keys())
        names={n.name for n in session.get_outputs()}
        key='last_hidden_state' if 'last_hidden_state' in names else 'sentence_embedding'
        require(key in names)
        y=np.asarray(session.run([key],feed)[0],dtype=np.float32)
        if key=='last_hidden_state':
            require(y.shape==(len(texts),len(batch[0].ids),384))
            y=y[:,0,:]
        require(y.shape==(len(texts),384) and np.isfinite(y).all())
        norms=np.linalg.norm(y,axis=1,keepdims=True)
        require(np.isfinite(norms).all() and (norms>0).all())
        return dict(zip(texts,y/norms)), sum(bool(t.overflowing) for t in batch)

    # Quantized activations depend on the batch. Keep the title matrix
    # invariant when a user rephrases a question about the same evidence.
    vectors, truncated = encode(list(dict.fromkeys(labels)))
    if topic and topic not in vectors:
        query, extra = encode([topic])
        vectors.update(query)
        truncated += extra
    x=np.stack([vectors[t] for t in labels])
    def compact(a):
        return [round(float(v),5) for v in np.clip(a,-1,1)]
    return dict(order=list(range(len(labels))),revision=REV,
                truncated=truncated,
                query=compact(x@vectors[topic]) if topic else [],
                pairs=compact((x@x.T)[np.triu_indices(len(labels),1)]))


def main():
    import ctypes
    import resource
    import signal
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    # Linux kills this child if the cancellable ranking process disappears.
    parent=os.getppid()
    require(parent>1 and ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and parent==os.getppid())
    def restrict(event,args):
        if event.startswith(('socket.','subprocess.','os.system')):
            raise PermissionError
    sys.addaudithook(restrict)
    directory=Path(sys.prefix).parent/'model'
    if not verify(directory):
        return {'error':'integrity'}
    data=json.loads(sys.stdin.buffer.read(65537))
    labels,topic=data['labels'],data['topic']
    require(0<len(labels)<=32 and all(isinstance(s,str) and len(s)<=300 for s in [topic,*labels]))
    return infer(directory,labels,topic)


if __name__=='__main__':
    try:
        result=main()
    except FileNotFoundError:
        result={'error':'missing'}
    except (ImportError,OSError):
        result={'error':'runtime'}
    except Exception:
        result={'error':'invalid'}
    print(json.dumps(result,separators=(',',':')))
