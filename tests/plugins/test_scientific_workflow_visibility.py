"""An installed workflow outranks automatic delegation to its worker, and its tools stay visible.

A catalog package may bring a plugin that gives Main a workflow over one of its specialists.
The worker's own reply is an interim result only the workflow can use, so a request in its
subject must start the workflow, and the workflow's tools must be in Main's direct tool list.
The tests use a stand-in workflow plugin, so they cover the rule and not one package."""


def _install_workflow(*, plugin='probe_workflow_plugin', specialist='probe-worker', active=True):
    """Record a workflow plugin the way package activation does, enabled or disabled."""
    from plugins.boltzmann.host import update_config

    def change(config):
        plugins = config.setdefault('plugins', {})
        enabled = [name for name in plugins.get('enabled', []) if name != plugin]
        disabled = [name for name in plugins.get('disabled', []) if name != plugin]
        (enabled if active else disabled).append(plugin)
        plugins['enabled'], plugins['disabled'] = enabled, disabled
        plugins.setdefault('entries', {})[plugin] = {
            'settings': {'enabled': active, 'workflow_specialist_name': specialist}}
    update_config(change)


def _save(name, purpose):
    from plugins.boltzmann.specialists.store import Specialist, save
    return save(Specialist(name=name, purpose=purpose, output='A short report.'))


def _note(session, turn='t1', first=True):
    from plugins.boltzmann.specialists import runtime
    note = runtime.capture_request(session_id=session, turn_id=turn, user_message='Find routes for vanillin',
                                   is_first_turn=first)
    return note['context'] if note else None


def test_bindings_follow_the_workflow_plugins_active_in_the_profile(science_home):
    from plugins.boltzmann.specialists import workflows
    assert workflows.bindings() == {} and workflows.toolsets() == ()
    _install_workflow()
    assert workflows.bindings() == {'probe-worker': 'probe_workflow_plugin'}
    assert workflows.toolsets() == ('probe_workflow_plugin',)
    _install_workflow(active=False)
    assert workflows.bindings() == {} and workflows.toolsets() == ()
    # A second workflow plugin adds its own worker; neither replaces the other.
    _install_workflow()
    _install_workflow(plugin='second_workflow_plugin', specialist='second-worker')
    assert workflows.bindings() == {'probe-worker': 'probe_workflow_plugin', 'second-worker': 'second_workflow_plugin'}
    assert workflows.toolsets() == ('probe_workflow_plugin', 'second_workflow_plugin')


def test_the_engine_keeps_an_installed_workflows_tools_out_of_tool_search(science_home):
    from hermes_cli.plugins import discover_plugins
    from tools.registry import registry
    discover_plugins(force=True)
    from model_tools import get_tool_definitions
    from plugins.boltzmann.specialists import workflows
    from tools.tool_search import _DIRECT_TOOLSET_SOURCES, is_deferrable_tool_name
    registry.register(name='probe_workflow_start', toolset='probe_workflow_plugin',
                      schema={'name': 'probe_workflow_start', 'description': 'Start the probe workflow.',
                              'parameters': {'type': 'object', 'properties': {}}},
                      handler=lambda args, **kw: '{}', override=True)
    # Loading the SCI plugin registers the source once; asking again changes nothing.
    assert _DIRECT_TOOLSET_SOURCES.count(workflows.toolsets) == 1
    assert workflows.register() is True
    assert _DIRECT_TOOLSET_SOURCES.count(workflows.toolsets) == 1

    def direct_list():
        return [tool['function']['name'] for tool in
                get_tool_definitions(enabled_toolsets=['probe_workflow_plugin'], disabled_toolsets=[], quiet_mode=False)]

    # No workflow installed in this profile: a plugin tool sits behind the search bridge as usual.
    assert is_deferrable_tool_name('probe_workflow_start') is True
    assert 'probe_workflow_start' not in direct_list()
    # Installed and active: its tools are in the direct list, with no bridge in front of them.
    _install_workflow()
    assert is_deferrable_tool_name('probe_workflow_start') is False
    assert direct_list() == ['probe_workflow_start']
    # Disabled again: back behind the bridge.
    _install_workflow(active=False)
    assert is_deferrable_tool_name('probe_workflow_start') is True
    # An operator's explicit defer entry still wins over the workflow.
    _install_workflow()
    assert is_deferrable_tool_name('probe_workflow_start', frozenset({'probe_workflow_start'})) is True


def test_a_workflow_workers_subject_goes_to_the_workflow_and_not_to_the_worker(science_home):
    from plugins.boltzmann.specialists import runtime
    _save('probe-worker', 'Propose routes from literature for a target molecule.')
    _save('plain-advisor', 'Answer scheduling questions.')
    session = 'workflow-rule-session'
    # Before any workflow exists both are ordinary dispatch targets (and the snapshot of this
    # conversation is taken now, so it keeps holding the worker for the rest of the test).
    rule = runtime.prompt({'session_id': session})
    assert 'probe-worker: Propose routes from literature' in rule
    assert 'plain-advisor: Answer scheduling questions.' in rule
    _install_workflow()
    rule = runtime.prompt({'session_id': session})
    assert 'probe-worker: Propose routes' not in rule, 'the worker is no longer offered for dispatch'
    assert 'plain-advisor: Answer scheduling questions.' in rule, 'other specialists are unchanged'
    assert ('An installed workflow outranks dispatch: probe-worker is a worker of the probe_workflow_plugin '
            'workflow. For a request in its subject, run that workflow with its own tools instead of '
            'sci_specialist_run; dispatch the worker alone only when the request explicitly asks for that worker. ') in rule
    assert 'Match relevant assignments' in rule
    note = _note(session)
    assert 'probe-worker: Propose routes' not in note and 'plain-advisor: Answer scheduling questions.' in note
    assert ('probe-worker is a worker of the probe_workflow_plugin workflow: for its subject, start that workflow '
            'with its own tools instead of dispatching it here, unless the request explicitly asks for it alone.') in note
    assert note.startswith('[Automatic delegation. Saved specialists: plain-advisor: ')
    assert note.endswith('instead of dispatching it here, unless the request explicitly asks for it alone.]')
    # A later turn names the worker without repeating purposes.
    later = _note(session, turn='t2', first=False)
    assert later == ('[Automatic delegation. Saved specialists: plain-advisor. A request in a specialist\'s subject, '
                     'in any form, goes to that specialist through sci_specialist_run; check this before using your own '
                     'tools. probe-worker is a worker of the probe_workflow_plugin workflow: for its subject, start that '
                     'workflow with its own tools instead of dispatching it here, unless the request explicitly asks for '
                     'it alone.]')


def test_a_conversation_holding_only_a_workflow_worker_still_gets_the_rule(science_home):
    from plugins.boltzmann.specialists import runtime
    _save('probe-worker', 'Propose routes from literature for a target molecule.')
    _install_workflow()
    session = 'workflow-only-session'
    rule = runtime.prompt({'session_id': session})
    assert rule.startswith('An installed workflow outranks dispatch: probe-worker is a worker of the '
                           'probe_workflow_plugin workflow.')
    assert 'Match relevant assignments' in rule
    assert _note(session) == ('[Automatic delegation. A request in a specialist\'s subject, in any form, goes to that '
                              'specialist through sci_specialist_run; check this before using your own tools. '
                              'probe-worker is a worker of the probe_workflow_plugin workflow: for its subject, start '
                              'that workflow with its own tools instead of dispatching it here, unless the request '
                              'explicitly asks for it alone.]')


def test_without_any_workflow_the_rule_and_the_note_are_unchanged(science_home):
    from plugins.boltzmann.specialists import runtime
    _save('probe-worker', 'Propose routes from literature for a target molecule.')
    _save('plain-advisor', 'Answer scheduling questions.')
    session = 'no-workflow-session'
    rule = runtime.prompt({'session_id': session})
    assert rule.startswith('Saved SCI specialists: plain-advisor: Answer scheduling questions.; probe-worker: Propose '
                           'routes from literature for a target molecule.. Use sci_specialist_run for a named specialist. '
                           'Match relevant assignments when appropriate: automatic delegation is the default,')
    assert 'workflow outranks dispatch' not in rule
    assert _note(session) == ('[Automatic delegation. Saved specialists: plain-advisor: Answer scheduling questions.; '
                              'probe-worker: Propose routes from literature for a target molecule.. A request in a '
                              'specialist\'s subject, in any form, goes to that specialist through sci_specialist_run; '
                              'check this before using your own tools.]')
