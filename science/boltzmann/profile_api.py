"""SCI browser profile builder, using the same native publication path as the CLI."""
from pathlib import Path
from . import profiles,services
from .host import get_home,read_config,profile_scope


def options():
    rows=[]
    from .auth import current_key
    for key,row in services.catalog().items():
        rows.append({'key':key,**{k:v for k,v in row.items() if k not in {'manifest','config'}},
                     'credential_ready':bool(current_key()) if row['name']=='boltzmann' else not services.required_secrets(row)})
    config=read_config()
    return {'skills':[{'name':name,'description':'Scientific workflow instructions','origin':'SCI distribution'} for name in profiles.scientific_skills()],
      'services':rows,'environment':{'backend':config.get('terminal',{}).get('backend','local'),'docker_image':config.get('terminal',{}).get('docker_image','')},
      'source_home':str(get_home()),'config_fingerprint':services.fingerprint(config),
      'shared_llm_login':True,'persona':'Agent Scientist, built by Boltzmann Labs. Select tools and validate scientific evidence.'}


def create(body):
    config=read_config()
    if body.get('config_fingerprint')!=services.fingerprint(config):raise ValueError('Settings changed during review; refresh the profile builder.')
    choices=[];modules=[];key=None
    for selected in body.get('services',[]):
        item=services.catalog().get(selected['kind']+':'+selected['name'])
        if not item:raise ValueError('Unknown service selection.')
        if item['kind']=='mcp':
            raw=services.reviewed_mcp(item['name'],selected.get('discovery_token',''),selected.get('tools',[]))
            choices.append({'kind':'mcp','name':item['name'],'config':raw,'verified':True})
        else:
            if not selected.get('approve_scope'):raise ValueError('Review the plugin-wide permission scope.')
            if item['name']=='boltzmann':
                if not body.get('approve_boltzmann_validation'):raise ValueError('Approve credential validation first.')
                from .auth import current_key
                key=body.get('boltzmann_api_key') or current_key()
                if not key:raise ValueError('A Boltzmann API key is required for this profile.')
                modules=['*']
                choices.append({'kind':'plugin','name':item['name'],'config':item['config'],'verified':True})
            else:
                from .profile_plugins import new_selection
                choices.append(new_selection(item))
    sources=[]
    for item in body.get('sources',[]):
        location=item.get('location','');access=item.get('access')
        if access not in {'reference','read-local','model'}:raise ValueError('Invalid source access.')
        if not location.startswith(('https://','http://')) and not Path(location).expanduser().exists():raise ValueError('Source path does not exist.')
        sources.append({'reference':location,'access':access})
    name=body['name'];home=profiles.create(name,skills=body.get('skills',[]),modules=modules,new_key=key,services=choices,sources=sources)
    return {'ok':True,'name':name,'path':str(home),'skills':body.get('skills',[]),'services':body.get('services',[]),
            'sources':body.get('sources',[]),'environment':config.get('terminal',{}).get('backend','local')}
