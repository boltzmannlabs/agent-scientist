"""The browser model picker saves supported effort as future profile defaults."""
from pathlib import Path
import pytest
from plugins.boltzmann.host import profile_scope,read_config,update_config
from plugins.boltzmann.profiles import create
from hermes_cli.model_switch import ModelSwitchResult


def test_main_effort_roundtrip_is_scoped_and_unrelated_preferences_survive(science_home,monkeypatch):
    from hermes_cli.web_server_config import _apply_model_assignment_sync
    from hermes_cli.web_routers.models import get_auxiliary_models
    from hermes_cli import profiles
    monkeypatch.setattr(profiles,'_get_default_hermes_home',lambda:science_home)
    monkeypatch.setattr(profiles,'_get_profiles_root',lambda:science_home/'profiles')
    monkeypatch.setattr('hermes_cli.free_tier_bootstrap.reconcile_record',lambda:None)
    a=create('effort-a');b=create('effort-b')
    for home,effort in ((a,'high'),(b,'low'),(a,None)):
        with profile_scope(home):
            update_config(lambda c:c.setdefault('agent',{}).update(show_reasoning=False))
            result=_apply_model_assignment_sync('main','custom:fixture','fixture','','',reasoning_effort=effort,
                prepared=('',ModelSwitchResult(success=True,new_model='fixture',target_provider='custom:fixture',api_mode='chat_completions')))
            assert result['ok']
            assert read_config()['agent']['reasoning_effort']==effort
            assert read_config()['agent']['show_reasoning'] is False
            view=get_auxiliary_models(profile=home.name)
            assert view['main']['reasoning_effort']==(effort or '')
    with profile_scope(b):assert read_config()['agent']['reasoning_effort']=='low'


def test_invalid_effort_is_rejected_before_any_saved_configuration_changes(science_home):
    from hermes_cli.web_server_config import _apply_model_assignment_sync
    from fastapi import HTTPException
    before=(science_home/'config.yaml').read_bytes()
    with pytest.raises(HTTPException):
        _apply_model_assignment_sync('main','custom:fixture','fixture','','',reasoning_effort='invalid effort')
    assert (science_home/'config.yaml').read_bytes()==before
