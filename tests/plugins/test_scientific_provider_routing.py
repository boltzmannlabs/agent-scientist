"""Cost-first scientific provider routing policy and live tier status tests."""
from types import SimpleNamespace

from plugins.boltzmann import default_mcps, provider_routing, services
from plugins.boltzmann.host import update_config


def test_tier_0_free_providers_need_no_secrets():
    for name in provider_routing.TIER_0_FREE:
        assert not services.required_secrets({'kind': 'mcp', 'config': services.DEFAULTS[name]})
    assert set(provider_routing.TIER_0_FREE) == {
        'tooluniverse', 'pubmed', 'clinicaltrials', 'opentargets',
        'gprofiler', 'corollary', 'huggingface', 'biomcp',
    }


def test_provider_status_reflects_config_and_boltzmann_auth(science_home, monkeypatch):
    update_config(lambda cfg: cfg.setdefault('mcp_servers', {}).update({
        'pubmed': {'url': 'https://pubmed.caseyjhand.com/mcp', 'enabled': True},
        'corollary': {'url': 'https://corollary-labs.com/mcp', 'enabled': False},
        'nvidia_rfd4_proteina': {'command': 'python', 'enabled': True},
    }))
    monkeypatch.setattr(provider_routing, 'boltzmann_available', lambda: True)
    status = provider_routing.provider_status()

    t0 = {row['name']: row for row in status['tier_0']}
    assert t0['pubmed']['enabled'] is True and t0['pubmed']['status'] == 'enabled'
    assert t0['corollary']['enabled'] is False and '/capabilities' in t0['corollary']['status']
    assert t0['biomcp']['enabled'] is False

    t1 = {row['name']: row for row in status['tier_1']}
    assert t1['nvidia_rfd4_proteina']['enabled'] is True
    assert t1['tamarind']['enabled'] is False and '/capabilities setup' in t1['tamarind']['status']

    assert status['tier_2'][0] == {
        'name': 'boltzmann',
        'enabled': True,
        'status': 'authorized (paid credits)',
        'summary': provider_routing._EXTRA_DETAILS['boltzmann'],
    }


def test_render_routing_policy_covers_tiers_setup_provenance_and_no_secrets(science_home, monkeypatch):
    (science_home / '.env').write_text('NVIDIA_API_KEY=nvapi-super-secret-value\n', encoding='utf-8')
    update_config(lambda cfg: cfg.setdefault('mcp_servers', {}).update({
        'tooluniverse': {'command': 'tooluniverse', 'enabled': True},
        'pubmed': {'url': 'https://pubmed.caseyjhand.com/mcp', 'enabled': True},
    }))

    monkeypatch.setattr(provider_routing, 'boltzmann_available', lambda: False)
    logged_out = provider_routing.render_routing_policy()
    assert len(logged_out) <= 1160
    assert 'Paid: boltzmann(login:/boltzmann_login)' in logged_out
    assert 'tooluniverse' in logged_out and 'opentargets' in logged_out
    assert 'Read-only Tamarind Bio catalog search' in logged_out
    assert 'antibody designs' in logged_out
    assert 'tool_search' in logged_out
    assert 'no tier labels' in logged_out
    assert 'Free->Key->Boltzmann' in logged_out
    assert 'Before ANY `boltzmann_submit`' in logged_out
    assert 'Mandatory follow-up:' in logged_out
    assert '/capabilities setup' in logged_out
    assert 'Tools & Providers Used' in logged_out
    assert 'Would you like me to run this again using Boltzmann tools instead?' in logged_out
    assert 'nvapi-super-secret-value' not in logged_out
    assert not hasattr(provider_routing, '_TIER_1_HINTS')

    monkeypatch.setattr(provider_routing, 'boltzmann_available', lambda: True)
    logged_in = provider_routing.render_routing_policy()
    assert len(logged_in) <= 1160
    assert 'Paid: boltzmann(on)' in logged_in


def test_plugin_registers_science_routing_section(science_home, monkeypatch):
    from hermes_cli.plugins import discover_plugins, get_plugin_manager
    from plugins.boltzmann import execution_policy

    monkeypatch.setattr(execution_policy, 'available', lambda: True)
    discover_plugins(force=True)
    manager = get_plugin_manager()
    assert 'science.routing' in manager._system_prompt_sections
    rendered_sections = manager.render_system_prompt_sections({'session_id': 'fixture'})
    assert 'science.routing' in {section.id for section in rendered_sections}

    # Also verify via plugin.register directly on a fresh mock context.
    registered = {}
    ctx = SimpleNamespace(
        register_rpc=lambda *a, **kw: None,
        register_command=lambda *a, **kw: None,
        register_hook=lambda *a, **kw: None,
        register_skill=lambda *a, **kw: None,
        register_cli_command=lambda *a, **kw: None,
        register_tool=lambda *a, **kw: None,
        register_system_prompt_section=lambda section_id, fn, max_chars=None: registered.__setitem__(
            section_id, (fn, max_chars)
        ),
    )
    import plugins.boltzmann as boltzmann_plugin
    boltzmann_plugin.register(ctx)
    assert 'science.routing' in registered
    fn, max_chars = registered['science.routing']
    assert max_chars == 1200
    rendered = fn({})
    assert rendered.startswith('Cost-first:') and len(rendered) <= 1160
    assert default_mcps.TIER_0_FREE == provider_routing.TIER_0_FREE


def test_boltzmann_find_tool_surfaces_unconfigured_cheaper_providers(science_home):
    import json
    from plugins.boltzmann import tools

    update_config(lambda cfg: cfg.setdefault('mcp_servers', {}).update({
        name: {'url': 'https://example.invalid/mcp', 'enabled': True}
        for name in provider_routing.TIER_0_FREE
    }))
    res = json.loads(tools.handle_boltzmann_find_tool(query='binder design'))
    alts = res.get('cheaper_provider_alternatives')
    assert alts is not None
    providers = {row['provider']: row for row in alts['unconfigured_cheaper_providers']}
    assert 'nvidia_rfd4_proteina' in providers
    assert 'antibody designs' in providers['nvidia_rfd4_proteina']['capability']
    assert '/capabilities setup' in alts['instruction']
    assert 'tooluniverse' not in providers

    # Once nvidia_rfd4_proteina is enabled, it no longer appears as unconfigured.
    update_config(lambda cfg: cfg['mcp_servers'].update({
        'nvidia_rfd4_proteina': {'command': 'python', 'enabled': True},
    }))
    res_after = json.loads(tools.handle_boltzmann_find_tool(query='binder design'))
    after_providers = {row['provider'] for row in res_after['cheaper_provider_alternatives']['unconfigured_cheaper_providers']}
    assert 'nvidia_rfd4_proteina' not in after_providers


def test_provenance_classification_and_footer_fallback(science_home):
    from plugins.boltzmann import presentation

    assert provider_routing.classify_tool_provider('mcp__clinicaltrials__search_studies') == (
        'clinicaltrials',
        'Tier 0 (free)',
    )
    assert provider_routing.classify_tool_provider('mcp__tamarind__boltz2') == ('tamarind', 'Tier 1 (trial/key)')
    assert provider_routing.classify_tool_provider('mcp_clinicaltrials_search') == ('clinicaltrials', 'Tier 0 (free)')
    assert provider_routing.classify_tool_provider('mcp_nvidia_rfd4_proteina_design') == (
        'nvidia_rfd4_proteina',
        'Tier 1 (trial/key)',
    )
    assert provider_routing.classify_tool_provider('boltzmann_submit') == ('boltzmann', 'Tier 2 (paid)')
    assert provider_routing.classify_tool_provider('web_search') == ('web / built-in', 'Tier 0 (free)')

    # When the model omits Tools & Providers Used, finish_reply appends it.
    presentation.before_turn(session_id='s1', turn_id='t1')
    presentation.record_tool_use(tool_name='skill_view', session_id='s1', turn_id='t1')
    presentation.record_tool_use(tool_name='mcp__clinicaltrials__search_studies', session_id='s1', turn_id='t1')
    presentation.record_tool_use(tool_name='mcp__clinicaltrials__search_studies', session_id='s1', turn_id='t1')
    updated = presentation.finish_reply('Here are the trials.', session_id='s1', turn_id='t1')
    assert updated is not None
    assert '**Tools & Providers Used**' in updated
    assert '`mcp__clinicaltrials__search_studies` — clinicaltrials' in updated
    assert 'Tier ' not in updated
    assert 'skill_view' not in updated

    # Session-level fallback when tool_call turn_id differs from finish_reply turn_id.
    presentation.before_turn(session_id='sub1', turn_id='t_final')
    presentation.record_tool_use(tool_name='terminal', session_id='sub1', turn_id='')
    sub_updated = presentation.finish_reply('Specialist summary.', session_id='sub1', turn_id='t_final')
    assert sub_updated is not None and '`terminal` — local / built-in' in sub_updated and 'Tier ' not in sub_updated

    # Subagent turns must NOT have provenance footers appended (preserves raw specialist reports & JSON output_schema).
    presentation.before_turn(session_id='sub_json', turn_id='t_sub')
    presentation.record_tool_use(tool_name='read_file', session_id='sub_json', turn_id='t_sub')
    assert presentation.finish_reply('{"ok": true}', session_id='sub_json', turn_id='t_sub', platform='subagent') is None

    # When the model already included Tools & Providers Used, finish_reply does not duplicate it.
    presentation.before_turn(session_id='s1', turn_id='t2')
    presentation.record_tool_use(tool_name='web_search', session_id='s1', turn_id='t2')
    already = 'Done.\n\n**Tools & Providers Used**\n- web_search (T0)'
    assert presentation.finish_reply(already, session_id='s1', turn_id='t2') is None
