"""Reviewed coordinator creation copies instructions, never private state or authority."""
from types import SimpleNamespace
from plugins.boltzmann.host import profile_scope,read_config,update_config
from science_layer.omics_starter import ensure_omics,startup_notice
from science_layer.omics_foundation import foundation,bundles
from plugins.boltzmann.profiles import resolve_home,create


def test_omics_native_creation_preserves_main_and_existing_profile(science_home):
    from hermes_state import SessionDB
    update_config(lambda c:c.update(model={'provider':'custom:fixture','default':'fixture'}))
    (science_home/'.env').write_text('PRIVATE_SCIENTIFIC_KEY=fixture-do-not-copy\n')
    db=SessionDB(science_home/'state.db');db.create_session('main-history','cli')
    db.append_message('main-history','user','private main history');db.close()
    before={p.name:p.read_bytes() for p in (science_home/'config.yaml',science_home/'.env')}
    shown=[];ui=SimpleNamespace(show=shown.append,choose=lambda question,choices:choices[0])
    ensure_omics(ui);home=resolve_home('omics')
    with profile_scope(home):
        config=read_config()
        assert config['platform_toolsets']['cli']==['skills']
        assert config['plugins']['enabled']==[] and config['mcp_servers']=={}
        assert config['model']['default']=='fixture'
        expected={s['name'] for s in foundation()['skills']}
        assert {p.parent.name for p in (home/'skills').rglob('SKILL.md')}==expected
        assert not (home/'state.db').exists() and not (home/'auth.json').exists()
        assert 'PRIVATE_SCIENTIFIC_KEY' not in (home/'.env').read_text()
        assert 'foundation instruction skills present' in startup_notice(home)
    assert all((science_home/name).read_bytes()==data for name,data in before.items())
    # A user-created homonym is explicitly left untouched.
    other=create('other')
    with profile_scope(other):
        assert read_config()['platform_toolsets']['cli']!=['skills']
        ensure_omics(ui)
    assert (home/'SOUL.md').is_file()


def test_foundation_contracts_are_loadable_and_do_not_invent_capabilities(tmp_path):
    from jsonschema import Draft202012Validator,ValidationError
    import json,pytest
    for bundle in bundles():
        schema=json.loads(bundle.files['references/contracts.schema.json'])
        Draft202012Validator.check_schema(schema)
        claim=Draft202012Validator({**schema,'$ref':'#/$defs/EvidenceClaim'})
        claim.validate({'claim':'Possible association','type':'hypothesis','support':['artifact:fixture'],
                        'limitations':['Not causal evidence'],'confidence_rationale':'Exploratory'})
        with pytest.raises(ValidationError):claim.validate({'claim':'Proven','type':'proven'})
