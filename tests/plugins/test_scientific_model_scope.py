"""Live library reads and frozen session routes remain separate under multiplex scope."""
from copy import deepcopy
from plugins.boltzmann.host import profile_scope,update_config


def test_effective_reader_tracks_library_changes_without_mutating_a_frozen_route(science_home):
    from plugins.boltzmann import profiles
    from hermes_cli.main_provider_setup import _save_custom_provider
    from hermes_cli.providers import custom_provider_slug
    from hermes_cli.config_effective import load_user_config_effective
    from hermes_cli.runtime_provider import frozen_runtime_config,resolve_runtime_provider
    from agent.secret_scope import set_multiplex_active
    a=profiles.create('scope-a');b=profiles.create('scope-b')
    _save_custom_provider('http://127.0.0.1:19001/v1',api_key='fixture-original',model='fixture',name='Shared scoped')
    provider=custom_provider_slug('Shared scoped')
    with profile_scope(a):
        frozen=load_user_config_effective();before=deepcopy(frozen)
    update_config(lambda c:c['custom_providers'][0].update(base_url='http://127.0.0.1:19002/v1',api_key='fixture-updated'))
    set_multiplex_active(True)
    try:
        for home in (a,b,a):
            with profile_scope(home):
                current=load_user_config_effective()
                assert current['custom_providers'][0]['base_url']=='http://127.0.0.1:19002/v1'
                assert resolve_runtime_provider(requested=provider)['api_key']=='fixture-updated'
        with profile_scope(a),frozen_runtime_config(frozen):
            runtime=resolve_runtime_provider(requested=provider)
            assert runtime['base_url']=='http://127.0.0.1:19001/v1' and runtime['api_key']=='fixture-original'
        assert frozen==before
    finally:set_multiplex_active(False)


def test_profile_endpoint_and_key_override_stays_paired_during_library_reads(science_home):
    from plugins.boltzmann import profiles
    from hermes_cli.main_provider_setup import _save_custom_provider
    from hermes_cli.config_effective import load_user_config_effective
    from hermes_cli.runtime_provider import resolve_runtime_provider
    from hermes_cli.providers import custom_provider_slug
    from agent.secret_scope import get_secret_str,set_multiplex_active
    a=profiles.create('override-a');b=profiles.create('override-b')
    _save_custom_provider('http://127.0.0.1:19001/v1',api_key='fixture-main',model='fixture',name='Shared scoped')
    (b/'.env').write_text('MODEL_SLOT=fixture-b\n')
    with profile_scope(b):
        update_config(lambda c:c.update(custom_providers=[{'name':'Shared scoped','base_url':'http://127.0.0.1:19003/v1','key_env':'MODEL_SLOT','model':'fixture'}]))
    set_multiplex_active(True)
    try:
        for home,key,url in [(a,'fixture-main','http://127.0.0.1:19001/v1'),(b,'fixture-b','http://127.0.0.1:19003/v1'),(a,'fixture-main','http://127.0.0.1:19001/v1')]:
            with profile_scope(home):
                config=load_user_config_effective()
                assert config['custom_providers'][0]['base_url']==url
                runtime=resolve_runtime_provider(requested=custom_provider_slug('Shared scoped'))
                assert runtime['api_key']==key and runtime['base_url']==url
                assert get_secret_str('MODEL_SLOT','')==('fixture-b' if home==b else '')
    finally:set_multiplex_active(False)
