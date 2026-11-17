"""Application behavior: native layout, safe side snapshots and atomic profile publication."""
from pathlib import Path
import json
import pytest
from science_layer.cli import ScientistCLI
from science_layer.side_session import snapshot_payload
from plugins.boltzmann import profiles,services
from plugins.boltzmann.host import profile_scope,update_config


def test_side_snapshot_is_complete_prefix_without_parent_mutation(science_home):
    from hermes_state import SessionDB
    db=SessionDB(db_path=science_home/'state.db')
    try:
        db.create_session('parent','cli',model='qwen',model_config={'provider':'boltzmann_models'})
        db.append_messages_batch('parent',[{'role':'user','content':'Parent request'}, {'role':'assistant','content':'Completed answer'},
            {'role':'user','content':'Pending work'}, {'role':'assistant','content':'','tool_calls':[{'id':'pending','type':'function','function':{'name':'terminal','arguments':'{}'}}]}])
        before=db.get_messages_as_conversation('parent',repair_alternation=False)
        payload=snapshot_payload(db,'parent','side-'+'a'*32)
        normalized,errors=db._validate_import_payload([payload])
        assert not errors
        assert [message['content'] for message in payload['messages']]==['Parent request','Completed answer']
        assert db.get_messages_as_conversation('parent',repair_alternation=False)==before
        assert payload['model_config']['_side_from']=='parent'
        assert payload['id']!='parent' and not db.get_session(payload['id'])
    finally:db.close()


def test_profile_publication_rejects_unverified_services_and_keeps_source(science_home):
    from plugins.boltzmann.host import read_config
    from hermes_cli.profiles import get_profile_dir
    from hermes_cli.config_defaults import DEFAULT_CONFIG
    update_config(lambda config:config.update(_config_version=DEFAULT_CONFIG['_config_version'],terminal={'backend':'local','docker_volumes':['private:/private']}))
    before=(science_home/'config.yaml').read_bytes()
    with pytest.raises(ValueError,match='setup'):
        profiles.create('unverified',services=[{'name':'unsafe','kind':'mcp','config':{},'verified':False}])
    assert not get_profile_dir('unverified').exists()
    assert (science_home/'config.yaml').read_bytes()==before
    home=profiles.create('reviewed',services=[{'name':'fixture','kind':'mcp','config':{'url':'https://example.test/mcp','tools':{'include':['lookup']}},'verified':True}])
    with profile_scope(home):
        config=read_config()
        assert config['mcp_servers']['fixture']['tools']['include']==['lookup']
        assert config['terminal']['docker_volumes']==[]
        from dotenv import dotenv_values
        assert not any(dotenv_values(home/'.env').values())
    assert (science_home/'config.yaml').read_bytes()==before
