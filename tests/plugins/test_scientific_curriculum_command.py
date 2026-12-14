"""`/curriculum` terminal command tests: zero-confirmation start, management subcommands, and dispatch."""
import json
from types import SimpleNamespace

from plugins.boltzmann.host import profile_scope
from science_layer import curriculum, curriculum_ledger as ledger


class UI:
    def __init__(self, *answers):
        self.answers = iter(answers)
        self.messages = []
        self.choose_calls = 0
        self.ask_calls = 0

    def choose(self, title, choices):
        self.choose_calls += 1
        return next(self.answers)

    def ask(self, *_args):
        self.ask_calls += 1
        return next(self.answers)

    def show(self, message):
        self.messages.append(message)


def cli():
    return SimpleNamespace(session_id='fixture', _agent_running=False, _pending_agent_seed=None)


def test_command_line_parsing():
    parse = curriculum.parse
    assert parse('/curriculum') == ('start', None, '')
    assert parse('/curriculum design anticancer peptides') == ('start', None, 'design anticancer peptides')
    assert parse('/curriculum start design anticancer peptides') == ('start', None, 'design anticancer peptides')
    assert parse('/curriculum status') == ('status', None, '')
    assert parse('/curriculum status 20261214') == ('status', '20261214', '')
    assert parse('/curriculum list') == ('list', None, '')
    assert parse('/curriculum steer focus on solubility') == ('steer', None, 'focus on solubility')
    assert parse('/curriculum steer 20261214-120000-ab12 focus on solubility') == (
        'steer', '20261214-120000-ab12', 'focus on solubility')
    assert parse('/curriculum pause 20261214 taking a break') == ('pause', '20261214', 'taking a break')
    assert parse('/curriculum resume') == ('resume', None, '')
    assert parse('/curriculum stop done') == ('stop', None, 'done')
    assert parse('/curriculum report latest') == ('report', 'latest', '')
    assert 'video' not in curriculum.SUBCOMMANDS


def test_single_query_starts_immediately_without_confirmation(science_home):
    with profile_scope(science_home):
        agent, ui = cli(), UI()
        run = curriculum.run(agent, '/curriculum design peptides with promising anticancer activity', ui=ui)
    assert ui.choose_calls == 0 and ui.ask_calls == 0
    assert run.parent == science_home / 'outputs/curriculum'
    spec = json.loads((run / 'goal.json').read_text(encoding='utf-8'))
    assert spec['goal'] == 'design peptides with promising anticancer activity'
    assert spec['budget'] == {'subgoals': 6, 'consecutive_failures': 3}
    assert spec['jobs'] == 'ask' and spec['session_id'] == 'fixture'
    seed = agent._pending_agent_seed
    assert seed.startswith(f'Curriculum run: {run.resolve()}. Read the skill at ')
    assert f'{curriculum._skill_root() / "SKILL.md"} and follow it exactly.' in seed
    assert f'`{curriculum.BACKEND} status {run.resolve()}`' in seed
    assert 'never edit its files by hand' in seed
    assert 'LLM-as-a-Judge' in seed
    assert ui.messages[-1] == f'Curriculum started (up to 6 subgoals). Run folder: {run}'


def test_no_arg_asks_once_and_starts_without_confirmation(science_home):
    with profile_scope(science_home):
        agent, ui = cli(), UI('design small molecules binding to D2 dopamine receptor')
        run = curriculum.run(agent, '/curriculum', ui=ui)
    assert ui.ask_calls == 1 and ui.choose_calls == 0
    assert json.loads((run / 'goal.json').read_text(encoding='utf-8'))['goal'] == (
        'design small molecules binding to D2 dopamine receptor')
    assert agent._pending_agent_seed is not None


def test_cancel_and_running_agent_guard_leave_filesystem_untouched(science_home):
    from science_layer.skill_add import Cancelled

    class CancelUI(UI):
        def ask(self, *_args):
            raise Cancelled()

    with profile_scope(science_home):
        agent, ui = cli(), CancelUI()
        assert curriculum.run(agent, '/curriculum', ui=ui) is None
        assert ui.messages[-1] == 'Curriculum cancelled. Nothing was queued.'
        assert agent._pending_agent_seed is None
        assert not (science_home / 'outputs').exists()

        agent._agent_running = True
        ui = UI()
        for cmd in ('/curriculum do something', '/curriculum resume', '/curriculum steer change it'):
            assert curriculum.run(agent, cmd, ui=ui) is None
        assert len(ui.messages) == 3 and agent._pending_agent_seed is None


def test_status_pause_resume_steer_stop_report_and_list(science_home):
    with profile_scope(science_home):
        agent, ui = cli(), UI()
        run = curriculum.run(agent, '/curriculum design soluble binders', ui=ui)
        agent._pending_agent_seed = None

        assert curriculum.run(agent, '/curriculum status', ui=ui) is None
        assert f'Curriculum · {run.name} · In progress' in ui.messages[-1]

        curriculum.run(agent, '/curriculum pause', ui=ui)
        assert ledger.snapshot(run)['state'] == 'paused'
        assert 'Paused because: pause by the user' in ui.messages[-1]

        curriculum.run(agent, '/curriculum report', ui=ui)
        assert (run / 'report.md').is_file()
        assert ui.messages[-1].startswith(f'Report written: {run.resolve()}/report.md')
        assert agent._pending_agent_seed is None

        assert curriculum.run(agent, '/curriculum resume ' + run.name, ui=ui) == run
        assert ledger.snapshot(run)['state'] == 'running'
        assert 'The user resumed this run.' in agent._pending_agent_seed
        assert ui.messages[-1] == f'Curriculum resumed. Run folder: {run.resolve()}'

        agent._pending_agent_seed = None
        curriculum.run(agent, '/curriculum stop done for now', ui=ui)
        assert ledger.snapshot(run)['state'] == 'stopped' and agent._pending_agent_seed is None

        assert curriculum.run(agent, '/curriculum steer allow 8 subgoals', ui=ui) == run
        snap = ledger.snapshot(run)
        assert snap['state'] == 'running' and snap['pending_steers'] == ['ST01']
        assert 'allow 8 subgoals' in agent._pending_agent_seed
        assert ui.messages[-1] == f'Steer queued. Run folder: {run.resolve()}'

        curriculum.run(agent, '/curriculum list', ui=ui)
        assert ui.messages[-1] == f'{run.name} · in progress · design soluble binders'


def test_command_is_registered_completed_and_dispatched(science_home, monkeypatch):
    from cli import HermesCLI
    from science_layer.cli import ScientistCLI
    from science_layer.command_completion import COMMAND_ARGUMENTS
    from tui_gateway.command_discovery import command_catalog

    assert '/curriculum' in dict(command_catalog()['pairs'])
    assert [name for name, _ in COMMAND_ARGUMENTS['/curriculum']] == ['start', *curriculum.SUBCOMMANDS]

    seen, ui = [], UI()
    original = curriculum.run
    monkeypatch.setattr(curriculum, 'run', lambda instance, command: seen.append(command) or original(instance, command, ui=ui))
    with profile_scope(science_home):
        agent = ScientistCLI.__new__(ScientistCLI)
        agent.__dict__.update(cli().__dict__)
        queued = HermesCLI._tui_run_slash_input(agent, '/curriculum design D2 ligands')
        assert queued is not None and 'design D2 ligands' in queued
        assert agent._pending_agent_seed is None
        assert HermesCLI._tui_run_slash_input(agent, '/curriculum status') is None
    assert seen == ['/curriculum design D2 ligands', '/curriculum status']
    assert ui.messages[-2].startswith('Curriculum started (up to 6 subgoals).')
    assert ui.messages[-1].startswith('Curriculum · ')
