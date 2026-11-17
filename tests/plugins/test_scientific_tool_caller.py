"""Native discovery bridges retain a live caller without sharing it across workers."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from tools.caller_context import tool_caller,current_caller
from tools.registry import registry


def test_registry_passes_context_caller_and_restores_after_nested_dispatch(science_home):
    seen=[]
    name='sci_fixture_live_caller'
    registry.register(name=name,toolset='fixture',schema={'name':name,'parameters':{'type':'object'}},
                      handler=lambda args,**kw:seen.append(kw.get('parent_agent')) or 'ok')
    outer,inner=object(),object()
    try:
        with tool_caller(outer):
            registry.dispatch(name,{})
            with tool_caller(inner):registry.dispatch(name,{})
            registry.dispatch(name,{})
        registry.dispatch(name,{})
        assert seen==[outer,inner,outer,None] and current_caller() is None
    finally:registry.deregister(name)


def test_native_worker_context_keeps_concurrent_callers_independent(science_home):
    barrier=Barrier(2)
    def run(owner):
        with tool_caller(owner):
            barrier.wait(timeout=5)
            return current_caller() is owner
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=[pool.submit(run,object()),pool.submit(run,object())]
        assert all(result.result(timeout=10) for result in results)
    assert current_caller() is None
