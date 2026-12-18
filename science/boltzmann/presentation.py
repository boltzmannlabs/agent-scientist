"""Append gateway-owned usage only to a new, successfully completed model reply."""
from collections import OrderedDict
import threading
from .model_gateway import latest_gateway_usage
from .host import home_key
from .provider_routing import format_provenance_footer
_seen=OrderedDict()
_tools=OrderedDict()
_session_tools=OrderedDict()
_lock=threading.Lock()


def before_turn(session_id='',turn_id='',**kwargs):
    key=(home_key(),session_id,turn_id)
    with _lock:
        _seen[key]=None
        _tools.setdefault(key,[])
        while len(_seen)>128:_seen.popitem(last=False)
        while len(_tools)>128:_tools.popitem(last=False)


def record_tool_use(tool_name='',session_id='',turn_id='',**kwargs):
    if not tool_name:return None
    home=home_key()
    key=(home,session_id,turn_id)
    skey=(home,session_id)
    with _lock:
        bucket=_tools.get(key)
        if bucket is None:
            bucket=[]
            _tools[key]=bucket
        bucket.append(tool_name)
        sbucket=_session_tools.get(skey)
        if sbucket is None:
            sbucket=[]
            _session_tools[skey]=sbucket
        sbucket.append(tool_name)
        while len(_tools)>128:_tools.popitem(last=False)
        while len(_session_tools)>128:_session_tools.popitem(last=False)
    return None


def after_request(provider='',session_id='',turn_id='',**kwargs):
    if provider!='boltzmann_models':return
    snapshot=latest_gateway_usage()
    key=(home_key(),session_id,turn_id)
    with _lock:
        if key in _seen:_seen[key]=snapshot


def finish_reply(response_text,session_id='',turn_id='',model='',platform='',**kwargs):
    home=home_key()
    key=(home,session_id,turn_id)
    skey=(home,session_id)
    with _lock:
        if key not in _seen:return None
        snapshot=_seen.pop(key)
        tool_names=_tools.pop(key,[])
        session_fallback=_session_tools.pop(skey,[])
        if not tool_names and session_fallback:
            tool_names=session_fallback
    text=response_text
    changed=False
    if str(platform or '').strip().lower()!='subagent':
        provenance=format_provenance_footer(text,tool_names)
        if provenance:
            text=text+'\n\n'+provenance
            changed=True
    if snapshot is not None and latest_gateway_usage() is not None:
        text=text+'\n\n'+'\n'.join(snapshot.after_turn_lines)
        changed=True
    return text if changed else None
