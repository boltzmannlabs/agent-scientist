"""Server-owned output limits and budget shrink reach the real native compressor."""
from plugins.boltzmann import auth, onboarding
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope, update_config


def test_route_output_reservation_survives_startup_and_switches(science_home, monkeypatch):
    from agent import model_metadata
    from run_agent import AIAgent
    from plugins.boltzmann.model_gateway import endpoint
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'verified'))
    monkeypatch.setattr(auth, 'validate_api_key', lambda key: True)
    monkeypatch.setattr(model_metadata, 'fetch_endpoint_model_metadata', lambda *a, **kw: {
        name: {'context_length': 131072, 'max_completion_tokens': 8192} for name in ('codex', 'qwen')})
    for name in ('a', 'b', 'a'):
        home = science_home / name
        home.mkdir(exist_ok=True)
        with profile_scope(home):
            update_config(lambda c: c.update(model={'provider': 'boltzmann_models', 'default': 'codex'},
                auxiliary={'title': {'enabled': False}}, compression={'enabled': False}))
            onboarding.login(token='fixture-' + name)
            agent = AIAgent(model='codex', provider='boltzmann_models', api_key='fixture-' + name,
                base_url=endpoint(), max_tokens=512, enabled_toolsets=[], quiet_mode=True,
                skip_context_files=True, skip_memory=True, skip_background_review=True)
            try:
                assert agent.max_tokens == 512
                assert agent.context_compressor.max_tokens == 8192, 'Codex ignores the caller cap on the gateway.'
                for model, reserved in (('qwen', 512), ('codex', 8192)):
                    agent.switch_model(model, 'boltzmann_models', api_key='fixture-' + name,
                                       base_url=endpoint(), api_mode='chat_completions')
                    assert agent.context_compressor.max_tokens == reserved
            finally:
                agent.close()


def test_budget_shrink_preflights_before_the_first_request_and_keeps_post_summary_latch(science_home):
    from agent.context_compressor import ContextCompressor
    cc = ContextCompressor(model='large-fixture', config_context_length=250000, max_tokens=8192,
                           provider='custom', quiet_mode=True)
    cc.update_model('small-fixture', 98304, provider='custom', max_tokens=4096)
    pressure = cc.threshold_tokens + 100
    assert not cc.should_defer_preflight_to_real_usage(pressure)
    cc.awaiting_real_usage_after_compression = True
    assert cc.should_defer_preflight_to_real_usage(pressure)
    cc.update_from_response({'prompt_tokens': 1000, 'completion_tokens': 10, 'total_tokens': 1010})
    assert cc.should_defer_preflight_to_real_usage(pressure)
