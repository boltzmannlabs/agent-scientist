"""Named delegation waits for native completion and never consumes another turn's report."""
import json

from plugins.boltzmann.host import home_key, profile_scope, update_config
from plugins.boltzmann.specialists import runtime, store


def test_named_wait_uses_native_timeout_metadata_and_dispatch_stays_visible(science_home):
    from hermes_cli.plugins import discover_plugins
    from tools.registry import registry
    from tools.tool_search import is_deferrable_tool_name
    from agent.tool_dispatch_helpers import _extend_tool_timeout, _peel_bridge_call
    discover_plugins(force=True)
    assert registry.get_entry('sci_specialist_run') is not None
    # Dispatch is an affordance the model has to choose on its own: it is listed on every turn and
    # never held behind the tool-search bridge, where a matching request was answered without it.
    assert not is_deferrable_tool_name('sci_specialist_run')
    effective, _ = _peel_bridge_call('sci_specialist_run', {})
    assert _extend_tool_timeout(effective, 420.0) is None
    assert _extend_tool_timeout('read_file', 420.0) == 420.0
    from plugins.boltzmann.specialists.policy import SpecialistPolicy
    from plugins.boltzmann.specialists.extensions import capability_scope, install_parent_proxies
    private=science_home/'subagent-data/private-coordinator';private.mkdir(parents=True)
    entry=registry.get_entry('sci_specialist_run')
    policy=SpecialistPolicy('lead',str(science_home),'fixture',frozenset({'sci_specialist_run'}),
        frozenset(),frozenset({'reader'}),('lead',),float('inf'),execution_home=str(private))
    with capability_scope(private):
        install_parent_proxies(policy,[entry])
        assert _extend_tool_timeout('sci_specialist_run',420.0) is None


def test_default_specialist_keeps_running_beyond_old_deadline_but_explicit_limit_stops(science_home, monkeypatch):
    import tools.delegate_tool
    from hermes_cli.plugins import discover_plugins
    discover_plugins(force=True)
    created = store.save(store.Specialist('unlimited', 'Explain supplied inline text'))
    parsed = store.Specialist.parse({'name': 'from-data', 'purpose': 'Explain inline text'})
    store.save(parsed)
    explicit = store.save(store.Specialist('limited', 'Explain inline text', timeout_seconds=900))
    # A stored explicit deadline survives a load/save cycle unchanged.
    explicit = store.load(explicit.name)
    clock = runtime.time.monotonic()
    observed = {}
    def completed(goal, **kwargs):
        name = runtime._pending[runtime._TAG.match(goal)[1]]['item'].name
        session = 'deadline-fixture-' + name
        runtime.child_started(child_goal=goal, child_session_id=session, child_subagent_id='fixture-'+name)
        with monkeypatch.context() as patch:
            patch.setattr(runtime.time, 'monotonic', lambda: clock + 3600)
            observed[name] = runtime.guard('tool_search', {}, session_id=session)
        return json.dumps({'results': [{'status': 'completed', 'summary': 'Reviewed inline text'}]})
    monkeypatch.setattr(tools.delegate_tool, 'delegate_task', completed)
    for item in (created, parsed, explicit):
        parent = type('Parent', (), {'session_id':'parent-'+item.name,
            'enabled_toolsets':['science_specialists'], 'disabled_toolsets':[],
            'model':'fixture', 'provider':'fixture'})()
        runtime.run(item.name, 'Explain inline text', parent_agent=parent)
    assert observed['unlimited'] is None and observed['from-data'] is None
    assert 'deadline reached' in observed['limited']['message']


def test_delayed_report_keeps_admission_turn_and_profile_even_if_parent_advances(science_home, monkeypatch):
    import tools.delegate_tool
    class Parent:
        session_id = 'same-conversation'
        enabled_toolsets = ['file', 'science_specialists']
        disabled_toolsets = []
        model = 'fixture-model'
        provider = 'fixture-provider'

    def completed(**kwargs):
        if advance[0]:
            parent._current_turn_id = 'next-turn'
            runtime.capture_request(session_id=parent.session_id, turn_id='next-turn', user_message='Hi')
        return json.dumps({'results': [{'status': 'completed', 'exit_reason': 'completed',
                                      'summary': 'EXACT_REPORT_' + home_key()}]})

    monkeypatch.setattr(tools.delegate_tool, 'delegate_task', completed)
    a, b = science_home/'a', science_home/'b'
    for home in (a, b, a):
        home.mkdir(exist_ok=True)
        with profile_scope(home):
            update_config(lambda c: c.update(platform_toolsets={'cli': ['file', 'science_specialists']}))
            if not store.inventory()[0]:
                store.save(store.Specialist('reader', 'Read only the supplied text', tools=('read_file',)))
            parent = Parent()
            for late in (True, False):
                parent._current_turn_id = 'original-turn'
                runtime.capture_request(session_id=parent.session_id, turn_id='original-turn', user_message='Audit inline data')
                advance = [late]
                runtime.run('reader', 'Audit inline data', parent_agent=parent)
                if late:
                    assert runtime.exact_report('GREETING', session_id=parent.session_id, turn_id='next-turn') is None
                    assert runtime.exact_report('GREETING', session_id=parent.session_id, turn_id='original-turn') is None
                else:
                    assert runtime.exact_report('rewritten', session_id=parent.session_id,
                                                turn_id='original-turn') == 'EXACT_REPORT_' + home_key()
                    assert runtime.exact_report('second call', session_id=parent.session_id,
                                                turn_id='original-turn') is None
            # A queued worker inherits the dispatch context even if it starts
            # after the mutable parent has advanced to another user request.
            from contextvars import copy_context
            runtime.capture_request(session_id=parent.session_id,turn_id='queued-turn',user_message='Earlier request')
            queued=copy_context()
            parent._current_turn_id='next-turn'
            runtime.capture_request(session_id=parent.session_id,turn_id='next-turn',user_message='New request')
            result=json.loads(queued.run(runtime.run,'reader','Earlier request',parent_agent=parent))
            assert result['status']=='not_started' and result['origin_turn_id']=='queued-turn'
