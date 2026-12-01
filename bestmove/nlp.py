"""Optional local Ollama language model: selects evidence, never invents facts."""
import json, os, threading, hashlib, time
from urllib.request import Request, urlopen
from .explain import coach_text

_gate=threading.BoundedSemaphore(1)
_cache={}
_lock=threading.Lock()
_last_failure=0.0

def coach(report,question):
    global _last_failure
    url=os.getenv('BESTMOVE_NLP_URL','').strip().rstrip('/')
    model=os.getenv('BESTMOVE_NLP_MODEL','').strip()
    if not url or not model: return {**coach_text(report,question),'method':'local language rules','model_enabled':False}
    key=hashlib.sha256(json.dumps([model,report,question],sort_keys=True).encode()).hexdigest()
    with _lock:
        if key in _cache: return _cache[key]
        cooling=time.monotonic()-_last_failure<30 if _last_failure else False
    if cooling or not _gate.acquire(blocking=False):
        return {**coach_text(report,question),'method':'local language rules (model busy or unavailable)','model_enabled':True}
    try:
        ids=[e['id'] for e in report['evidence'] if e['id'] not in ('score','limits')]
        if not ids: return {**coach_text(report,question),'method':'local language rules','model_enabled':True}
        schema={'type':'object','properties':{'evidence_ids':{'type':'array','items':{'type':'string','enum':ids},'maxItems':5}},'required':['evidence_ids'],'additionalProperties':False}
        prompt={'question':question,'evidence':report['evidence'],'instruction':'Select up to five relevant evidence IDs in teaching order. Do not create facts, give chess advice beyond the evidence, or output text. Include both lines when useful.'}
        data={'model':model,'stream':False,'format':schema,'messages':[{'role':'system','content':'You organize verified chess evidence into a concise answer. Return only the requested JSON.'},{'role':'user','content':json.dumps(prompt,ensure_ascii=False)}],'options':{'temperature':0,'num_predict':160}}
        req=Request(url+'/api/chat',data=json.dumps(data).encode(),headers={'Content-Type':'application/json'},method='POST')
        with urlopen(req,timeout=20) as response: raw=json.loads(response.read(65536))
        parsed=json.loads(raw['message']['content'])
        order=parsed['evidence_ids']
        if not isinstance(order,list) or not order or len(order)>5 or any(not isinstance(x,str) or x not in ids for x in order): raise ValueError('Invalid evidence selection')
        result={**coach_text(report,question,order=list(dict.fromkeys(order))),'method':'Ollama evidence selection: '+model,'model_enabled':True}
        with _lock:
            if len(_cache)>=512: _cache.pop(next(iter(_cache)))
            _cache[key]=result
        return result
    except Exception:
        with _lock: _last_failure=time.monotonic()
        return {**coach_text(report,question),'method':'local language rules (model unavailable)','model_enabled':True}
    finally: _gate.release()
