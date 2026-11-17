"""SCI patches preserve the upstream deadline and strict-config boundaries."""
import inspect
from types import SimpleNamespace

import pytest


def test_bridged_deadline_keeps_native_floor_and_transport_ownership(science_home, monkeypatch):
    from tools.registry import registry
    if 'deadline_floor' not in inspect.signature(registry.register).parameters:
        pytest.skip('Earlier upstream does not expose declared deadline floors')
    from agent import tool_executor, tool_dispatch_helpers
    name = 'sci_upgrade_deadline_fixture'
    entry = registry.register(name=name, toolset='fixture', schema={'name': name},
                              handler=lambda **kwargs: None, deadline_floor=lambda args: args['budget'],
                              execution_timeout=0)
    seen = []
    original = tool_dispatch_helpers._extend_tool_timeout
    def extend(tool, value):
        seen.append((tool, value))
        return original(tool, value)
    monkeypatch.setattr(tool_dispatch_helpers, '_extend_tool_timeout', extend)
    monkeypatch.setattr(tool_executor, '_resolve_sequential_tool_timeout', lambda: 20)
    monkeypatch.setattr(tool_executor, '_NEVER_PARALLEL_TOOLS', {'tool_call'})
    marker = object()
    monkeypatch.setattr(tool_executor, '_run_agent_tool_execution_middleware', lambda *a, **kw: marker)
    try:
        result = tool_executor._run_sequential_tool_execution_middleware(
            SimpleNamespace(), function_name='tool_call',
            function_args={'name': name, 'arguments': {'budget': 900}},
            effective_task_id='fixture-task', tool_call_id='fixture-call', execute=lambda: None)
        assert result is marker
        assert seen == [(name, 905)]
        assert original(name, 905) is None
    finally:
        registry.deregister(name)


def test_shared_config_view_keeps_strict_root_validation_and_profile_scope(science_home, monkeypatch):
    from hermes_cli import config_effective
    if 'root_is_mapping' not in inspect.getsource(config_effective.load_user_config_effective):
        pytest.skip('Earlier upstream does not track normalized cached root shape')
    from plugins.boltzmann.host import profile_scope
    observed = []
    view = config_effective.config_view
    def observe(config, *, home=None):
        observed.append(home)
        return view(config, home=home)
    monkeypatch.setattr(config_effective, 'config_view', observe)
    a, b = science_home/'profiles/a', science_home/'profiles/b'
    for home in (a, b, a):
        home.mkdir(parents=True, exist_ok=True)
        path = home/'config.yaml'
        path.write_text('model:\n  default: fixture-model\n')
        with profile_scope(home):
            assert config_effective.load_user_config_effective(path, fail_closed=True)['model']['default'] == 'fixture-model'
            assert config_effective.load_user_config_effective(path, fail_closed=True)['model']['default'] == 'fixture-model'
            assert observed[-2:] == [home, home]
            path.write_text('[invalid, mapping, root]\n')
            config_effective.load_user_config_effective(path)
            count = len(observed)
            with pytest.raises(TypeError, match='root is not a mapping'):
                config_effective.load_user_config_effective(path, fail_closed=True)
            assert len(observed) == count, 'Rejected configuration must not reach the SCI view'
