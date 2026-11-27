"""Model selections during a terminal turn apply at the turn boundary."""

from datetime import datetime
from threading import RLock
from types import SimpleNamespace

import pytest


def test_latest_busy_model_pick_is_applied_after_the_old_turn_settles(science_home, monkeypatch):
    from cli import HermesCLI
    from hermes_cli import cli_model_switch_mixin as model_switch
    from science_layer.cli import ScientistCLI

    notices, confirmed, persisted = [], [], []
    cli = ScientistCLI.__new__(ScientistCLI)
    cli._sci_model_switch_lock = RLock()
    cli._sci_pending_model_switch = None
    cli._agent_running = True
    cli._should_exit = False
    cli._app = SimpleNamespace(invalidate=lambda: None)
    cli._console_print = notices.append
    cli.model, cli.provider = 'failing-model', 'failing-provider'
    cli.is_slash_worker = True

    def settle(owner):
        # Even an error result belongs to the failing route until it is rendered.
        assert owner.model == 'failing-model'
        owner._agent_running = False

    def stage(result, old_model):
        assert old_model == 'failing-model'
        cli.model, cli.provider = result.new_model, result.target_provider
        return True

    monkeypatch.setattr(HermesCLI, '_tui_after_turn', settle)
    monkeypatch.setattr(cli, '_stage_and_swap_model', stage)
    monkeypatch.setattr(model_switch, '_print_switch_summary',
                        lambda owner, result, *args, **kwargs: confirmed.append(result.new_model))
    monkeypatch.setattr(HermesCLI, '_persist_model_switch_to_session',
                        lambda owner, result: persisted.append(result.new_model))

    for model, picker in (('first-pick', False), ('latest-pick', True)):
        model_switch._commit_model_switch(cli, SimpleNamespace(new_model=model, target_provider='working-provider'),
                                         persist_global=False, picker=picker)
    assert cli.model == 'failing-model'
    assert not confirmed and not persisted
    assert ['first-pick', 'latest-pick'] == [notice.split()[2].removesuffix('.') for notice in notices]

    cli._tui_after_turn()
    assert (cli.model, cli.provider) == ('latest-pick', 'working-provider')
    assert confirmed == persisted == ['latest-pick']
    assert cli._sci_pending_model_switch is None


def test_idle_footer_uses_the_selected_route_before_new_usage_arrives(science_home, monkeypatch):
    from cli import HermesCLI
    from science_layer.cli import ScientistCLI

    cli = ScientistCLI.__new__(ScientistCLI)
    cli.session_start = datetime.now()
    cli.model = 'last-turn-model'
    cli.agent = SimpleNamespace(model='last-turn-model')
    cli._sci_model_switch_lock = RLock()
    cli._status_bar_visible = True
    monkeypatch.setattr(cli, '_get_tui_terminal_width', lambda: 120)
    cli._agent_running = False
    repaints = []
    cli._app = SimpleNamespace(invalidate=lambda: repaints.append(cli._build_status_bar_text(120)))

    def stage(owner, result, old_model):
        owner.model = result.new_model
        assert f'☤ {old_model}' in owner._build_status_bar_text(120)
        return True

    monkeypatch.setattr(HermesCLI, '_stage_and_swap_model', stage)
    pick = SimpleNamespace(new_model='new-selection')
    assert cli._stage_and_swap_model(pick, 'last-turn-model')

    assert any('☤ new-selection' in repaint for repaint in repaints)
    assert '☤ new-selection' in ''.join(text for _, text in cli._get_status_bar_fragments())
    cli._agent_running = True
    assert '☤ last-turn-model' in cli._build_status_bar_text(120)


@pytest.mark.parametrize('generation_changed', [False, True])
def test_model_write_retries_only_if_route_generation_still_matches(science_home, generation_changed):
    from hermes_cli.gateway_agent import GatewayAgent
    from hermes_cli.gateway_client import GatewayRPCError
    from hermes_cli.gateway_connection import SessionState

    mutations = []
    session = SessionState('fixture-session')
    agent = GatewayAgent.__new__(GatewayAgent)
    agent.model, agent.provider = 'old-model', 'custom'
    agent._session_id = session.session_id

    def call(method, **request):
        if method == 'session.resume':
            return {'revision': 1 + len(mutations), 'execution_generation': 8 if generation_changed and mutations else 7}
        assert method == 'session.mutate'
        mutations.append(request)
        if len(mutations) == 1:
            raise GatewayRPCError('revision_conflict')
        return {'model': 'new-model', 'provider': 'custom'}

    agent.connection = SimpleNamespace(call=call, state=lambda _: session)
    if generation_changed:
        with pytest.raises(GatewayRPCError, match='revision_conflict'):
            agent.switch_model('new-model', 'custom')
        assert len(mutations) == 1 and agent.model == 'old-model'
    else:
        assert agent.switch_model('new-model', 'custom') and agent.model == 'new-model'
        assert [(row['expected_revision'], row['expected_generation']) for row in mutations] == [(1, 7), (2, 7)]
