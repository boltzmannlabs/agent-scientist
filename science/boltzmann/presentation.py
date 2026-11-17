"""Append gateway-owned usage only to a new, successfully completed model reply."""
from collections import OrderedDict
import threading
from .model_gateway import account_usage,MODELS
from .host import home_key
_seen=OrderedDict()
_lock=threading.Lock()


def before_turn(session_id='',turn_id='',**kwargs):
    key=(home_key(),session_id,turn_id)
    with _lock:
        _seen[key]=None
        while len(_seen)>128:_seen.popitem(last=False)


def after_request(provider='',session_id='',turn_id='',**kwargs):
    if provider!='boltzmann_models':return
    snapshot=account_usage()
    key=(home_key(),session_id,turn_id)
    with _lock:
        if key in _seen:_seen[key]=snapshot


def finish_reply(response_text,session_id='',turn_id='',model='',**kwargs):
    if model not in MODELS:return None
    key=(home_key(),session_id,turn_id)
    with _lock:
        if key not in _seen:return None
        snapshot=_seen.pop(key)
    if snapshot is None or account_usage() is None:return None
    return response_text+'\n\n'+'\n'.join(snapshot.after_turn_lines)
