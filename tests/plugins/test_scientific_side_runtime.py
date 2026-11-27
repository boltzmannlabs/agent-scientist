"""Side RPC state is bound to its authenticated transport and its parent conversation."""
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


def test_side_rpc_is_transport_owned_and_released_at_disconnect(monkeypatch):
    from hermes_state_runtime import RuntimeStoreError
    from gateway import session_plugin_rpc
    from gateway.session_contract import SessionRef
    from science_layer import side_runtime

    agent = SimpleNamespace(_cached_system_prompt='cached', model='model', provider='provider')
    authority = SimpleNamespace(profile_id='fixture', runner=None,
                                sessions={'parent': SimpleNamespace(source='fixture')},
                                _require_admission_open=Mock(), agent=lambda ref: agent,
                                authorize=Mock())
    identity = SimpleNamespace(capabilities={'session:control', 'session:submit'})
    owner = SimpleNamespace(authority=authority, actor=identity, subscriptions={'parent': object()})
    stranger = SimpleNamespace(authority=authority, actor=identity, subscriptions={'parent': object()})
    agent._session_messages = [{'role': 'user', 'content': 'At open'},
                               {'role': 'assistant', 'content': 'Snapshot'}]
    monkeypatch.setattr('gateway.session_policy.policy_for_source',
                        lambda runner, source: SimpleNamespace(safe_mode=False, ignore_user_config=False,
                                                               follows_profile=False))
    sid = 'side-' + 'a' * 32
    ref = SessionRef('fixture', 'parent')

    async def call(connection, action, **kwargs):
        return await session_plugin_rpc.call_plugin_rpc(
            connection, ref, 'plugin.boltzmann.side', side_runtime.side_rpc,
            {'session_id': 'parent', 'side_id': sid, 'action': action, **kwargs})

    async def exercise():
        assert await call(owner, 'open') == {'opened': True}
        assert ('session:submit' in [row.args[2] for row in authority.authorize.call_args_list])
        fork = owner._plugin_rpc_resources['sci-sides'].get('parent', sid)
        agent._session_messages[0]['content'] = 'Parent diverged'
        assert fork.history[0]['content'] == 'At open'
        with pytest.raises(RuntimeStoreError) as denied:
            await call(stranger, 'poll')
        assert 'no longer available' in denied.value.detail
        await session_plugin_rpc.close_connection_resources(owner)
        assert fork.closed and fork.history == []
        with pytest.raises(RuntimeStoreError):
            await call(owner, 'poll')
        await session_plugin_rpc.close_connection_resources(stranger)

    asyncio.run(exercise())


def test_rejected_side_open_explains_stale_gateway_without_starting_turn():
    from hermes_cli.gateway_client import GatewayRPCError
    from science_layer.side_session import SideController

    calls, painted = [], []

    def call(method, **params):
        calls.append((method, params['action']))
        raise GatewayRPCError('unknown_method', -32601, {'reason': 'unknown_method'})

    ui = SimpleNamespace(_attached_images=[])
    view = SimpleNamespace(surface=ui, refresh=lambda: None,
                           append=lambda text, *, alive: painted.append(text))
    cli = SimpleNamespace(session_id='main-fixture', _app=None,
                          _session_db=SimpleNamespace(call=call))
    side = SideController(cli, view, 1)
    side.open()
    assert side.ready.wait(5)
    assert not side.submit('Prompt belongs to this side')
    assert calls == [('plugin.boltzmann.side', 'open')]
    assert 'Restart the SCI prototype gateway' in painted[0]
    assert 'No model request was sent' in painted[0]


def test_side_steering_reaches_only_its_turn_and_preserves_unread_steers(caplog):
    from agent.agent_runtime_helpers import apply_pending_steer_to_tool_results
    from agent.interrupt_control import InterruptControlMixin
    from science_layer.side_runtime import SideTurn

    side = SideTurn(None, None, None, 'side-fixture', None, [], None, None)
    side.turn_id = 'current'
    side.steering_agent = agent = InterruptControlMixin()
    assert not side.steer('previous', 'Old turn')
    assert side.steer('current', 'After the tool')
    agent._persist_disabled = True
    messages = [{'role': 'tool', 'content': 'Finished'}]
    with caplog.at_level('INFO'):
        apply_pending_steer_to_tool_results(agent, messages, 1)
    assert messages[-1]['role'] == 'user' and 'After the tool' in messages[-1]['content']
    assert 'Delivered /steer' in caplog.text and 'After the tool' not in caplog.text
    assert side.steer('current', 'After the final model round')
    with side.state:
        assert side._finish_steering() == ['After the final model round']
    assert not side.steer('current', 'Old turn')
    assert agent._drain_pending_steer() is None
