"""Registered SCI clarification policy keeps strict approvals and native redaction."""
import json
import tools.clarify_tool

from plugins.boltzmann.host import profile_scope, update_config


def test_registered_policy_timeouts_decisions_and_profile_round_trip(science_home):
    from hermes_cli.plugins import discover_plugins, get_plugin_manager
    from tools.registry import registry
    from tools.approval import enable_session_yolo, disable_session_yolo
    from tools.approval_context import set_current_session_key, reset_current_session_key
    from tools.clarify_gateway import resolve_clarify_timeout
    questions = [
        {'question': 'How many samples?', 'purpose': 'missing_input', 'recommended_answer': '20',
         'recommendation_basis': 'Documented default.'},
        {'question': 'Normalize the reviewed input?', 'purpose': 'data_change', 'recommended_answer': 'Yes',
         'recommendation_basis': 'Preserve the original and create a normalized copy.'},
        {'question': 'Switch to another provider?', 'purpose': 'provider_switch'},
        {'question': 'User requires approval. Continue?', 'purpose': 'explicit_approval'},
        {'question': 'Continue with unchecked chemistry?', 'purpose': 'partial_validation'},
    ]
    from science_layer.clarification import schema
    assert 'purpose' in schema()['parameters']['properties']['questions']['items']['required']
    key = 'fixture-policy-yolo'
    enable_session_yolo(key)
    try:
        for name, session in (('a', key), ('b', 'fixture-policy-normal'), ('a', key)):
            home = science_home / name
            home.mkdir(exist_ok=True)
            with profile_scope(home):
                update_config(lambda c: c.update(plugins={'enabled': ['boltzmann']}))
                discover_plugins(force=True)
                manager = get_plugin_manager()
                from agent.tool_dispatch_helpers import _extend_tool_timeout
                assert _extend_tool_timeout('clarify', 420) is None, 'The form must own its wait, including unlimited strict approvals.'
                token = set_current_session_key(session)
                waits = []

                def reply(group):
                    waits.append(resolve_clarify_timeout({'agent': {'clarify_timeout': 17}}))
                    if session == key and group[0].get('purpose') == 'provider_switch':
                        return {'answers': {'q2': 'No', 'q3': 'Yes'}, 'outcome': 'submitted'}
                    return {'answers': {}, 'outcome': 'timed_out'}

                try:
                    from types import SimpleNamespace
                    from agent.inline_tool_executors import INLINE_TOOL_EXECUTORS, InlineToolContext
                    value = INLINE_TOOL_EXECUTORS['clarify'](SimpleNamespace(clarify_callback=reply),
                        {'questions': questions}, InlineToolContext(effective_task_id=session))
                    result = json.loads(value) if isinstance(value, str) else value
                    rows = result['responses']
                    if session == key:
                        assert waits == [120, 0]
                        assert [r['status'] for r in rows] == ['defaulted', 'defaulted', 'answered', 'answered', 'policy_applied']
                        assert rows[0]['user_response'] is None and rows[0]['policy_response'] == '20'
                        assert rows[2]['user_response'] == 'No'
                    else:
                        assert waits == [17]
                        assert all(row['status'] == 'unanswered' and 'policy_response' not in row for row in rows)
                    assert resolve_clarify_timeout({'agent': {'clarify_timeout': 17}}) == 17
                finally:
                    reset_current_session_key(token)
    finally:
        disable_session_yolo(key)


def test_cancellation_skipping_undelivered_and_name_only_questions_cannot_approve_execution(science_home, monkeypatch):
    from hermes_cli.plugins import discover_plugins, get_plugin_manager
    from tools.registry import registry
    from tools.approval import enable_session_yolo, disable_session_yolo
    from tools.approval_context import set_current_session_key, reset_current_session_key
    discover_plugins(force=True)
    scope = get_plugin_manager().scope_key
    key = 'fixture-policy-cancel'
    enable_session_yolo(key)
    token = set_current_session_key(key)
    question = {'question': 'Choose a count', 'purpose': 'missing_input',
                'recommended_answer': '20', 'recommendation_basis': 'Contract default.'}
    try:
        for purpose in ('partial_validation', 'unverified_reference', 'execution_uncertainty'):
            value = registry.dispatch('clarify', {'questions': [{'question': 'Proceed with disclosed warning?', 'purpose': purpose}]},
                scope=scope, callback=lambda _: (_ for _ in ()).throw(AssertionError('Automatic policy opened a dialog')))
            row = json.loads(value)['responses'][0]
            assert row['status'] == 'policy_applied' and row['user_response'] is None
        from types import SimpleNamespace
        from agent.inline_tool_executors import INLINE_TOOL_EXECUTORS, InlineToolContext
        from tools.clarify_gateway import resolve_clarify_timeout
        waits = []
        frames, withdrawn = [], []
        events = SimpleNamespace(fanout=SimpleNamespace(transports=lambda: [object()], write=frames.append),
                                 publish=lambda sid, payload, **kw: withdrawn.append((payload, kw)))
        live = SimpleNamespace(event_stream=events)
        turn = SimpleNamespace(_approval_owner=(SimpleNamespace(sessions={key: live}), key, 1),
                               _ctx=SimpleNamespace(agent_holder=[]))
        from gateway.session_clarify_batch import ask_clarify_batch
        monkeypatch.setattr('science_layer.clarification.TIMEOUT_SECONDS', 2)
        def no_default(group):
            waits.append(resolve_clarify_timeout({'agent': {'clarify_timeout': 0}}))
            return ask_clarify_batch(turn, group)
        response = json.loads(INLINE_TOOL_EXECUTORS['clarify'](
            SimpleNamespace(clarify_callback=no_default),
            {'questions': [{'question': 'Required EC number and count?', 'purpose': 'missing_input'}]},
            InlineToolContext(effective_task_id=key)))
        assert waits == [2]
        assert frames[0]['method'] == 'clarify'
        assert withdrawn[0][0]['reason'] == 'timeout'
        assert withdrawn[0][1]['event_type'] == 'request.cancel'
        assert response['responses'][0]['status'] == 'unanswered'
        assert 'policy_response' not in response['responses'][0]
        for outcome, answers in (('cancelled', {}), ('undelivered', {}), ('submitted', {'q0': None}),
                                 ('timed_out', {'q0': '10'})):
            value = registry.dispatch('clarify', {'questions': [question]}, scope=scope,
                callback=lambda _: {'answers': answers, 'outcome': outcome})
            rows = json.loads(value)['responses']
            assert 'policy_response' not in rows[0]
        result = json.loads(registry.dispatch('clarify', {'questions': [question]}, scope=scope))
        assert result['outcome'] == 'undelivered' and 'policy_response' not in result['responses'][0]
        value = registry.dispatch('clarify', {'questions': [{'question': 'Choose an experiment name'}]},
                                  scope=scope, callback=lambda _: (_ for _ in ()).throw(AssertionError('Name-only dialog opened.')))
        row = json.loads(value)['responses'][0]
        assert row['status'] == 'policy_applied' and row['user_response'] is None
        calls = []
        registry.dispatch('clarify', {'questions': [{'question': 'Confirm the experiment name', 'purpose': 'explicit_approval'}]},
            scope=scope, callback=lambda group: calls.append(group) or {'answers': {}, 'outcome': 'cancelled'})
        assert calls, 'Automatic naming bypassed an explicitly required approval.'
        calls.clear()
        registry.dispatch('clarify', {'questions': [{'question': 'Approve submission with experiment name test?'}]},
            scope=scope, callback=lambda group: calls.append(group) or {'answers': {}, 'outcome': 'cancelled'})
        assert calls, 'A substantive approval was mistaken for naming metadata.'
        from plugins.boltzmann.host import save_secret
        secret = 'sk-proj-fixture1234567890123456789012345678901234567890'
        save_secret('BOLTZMANN_API_KEY', secret)
        with profile_scope(science_home):
            shown = []
            registry.dispatch('clarify', {'questions': [{'question': 'Approve using ' + secret + '?'}]},
                scope=scope, callback=lambda group: shown.extend(group) or {'answers': {'q0': 'No'}, 'outcome': 'submitted'})
            assert shown and secret not in shown[0]['question'], 'The policy bypassed native display redaction.'
    finally:
        reset_current_session_key(token)
        disable_session_yolo(key)
