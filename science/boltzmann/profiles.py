"""Science selections saved through native Hermes profiles, with isolated private state."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import os
from .host import get_home, profile_scope, read_config, update_config, save_secret, PluginState, scientific_persona
from .auth import KEY_NAME, current_key, authorize_saved_key
from .nodeapi_helpers import authenticate_api_key
from .authentication import CredentialVerificationError


def root_home():
    from hermes_constants import get_default_hermes_root
    root=get_default_hermes_root(home=get_home()).resolve()
    if not root.is_relative_to(get_home().parents[2] if 'profiles' in get_home().parts else get_home()):
        raise PermissionError('Profile registry is outside this prototype.')
    return root


def list_profiles():
    from hermes_cli.profiles import list_profile_names,get_profile_dir
    return [{'name':'main','path':str(root_home()),'active':get_home()==root_home()},*[
        {'name':'profile:main' if name=='main' else name,'path':str(get_profile_dir(name)),'active':get_home()==get_profile_dir(name).resolve()}
        for name in list_profile_names() if name!='default']]


def resolve_home(name):
    from hermes_cli.profiles import get_profile_dir
    if name in {'main','default'}:return root_home()
    return get_profile_dir('main' if name=='profile:main' else name)


def scientific_skills(home=None):
    root=Path(__file__).resolve().parents[2]/'skills/sci-science'
    result={path.parent.name:path.parent for path in root.rglob('SKILL.md')}
    owner=Path(home).resolve() if home else get_home()
    from .host import prototype_root
    if not owner.is_relative_to(prototype_root()/'data'):raise PermissionError('Skill owner is outside the prototype.')
    for path in (owner/'skills').rglob('SKILL.md'):
        if path.is_symlink() or not path.resolve().is_relative_to(owner):continue
        result[path.parent.name]=path.parent
    return result


def install_selected_skills(home,names,*,catalog=None):
    available=catalog if catalog is not None else scientific_skills()
    unknown=set(names)-set(available)
    if unknown:raise ValueError('Unknown scientific skills: '+', '.join(sorted(unknown)))
    # Review every resource before copying any selected skill. A safe SKILL.md
    # alone does not make nested symlinks an approved source.
    pending=[]
    for name in names:
        target=Path(home)/'skills'/name
        if target.is_symlink():raise ValueError('Skill destination cannot be a symbolic link.')
        if target.exists():continue
        source=Path(available[name])
        if source.is_symlink() or not source.is_dir():raise ValueError('Skill source must be a regular directory.')
        for directory,dirs,files in os.walk(source,followlinks=False):
            for entry in [*dirs,*files]:
                resource=Path(directory)/entry
                if resource.is_symlink() or not (resource.is_file() or resource.is_dir()):
                    raise ValueError('Skill resources cannot contain symbolic links or special files: '+str(resource))
        pending.append((source,target))
    for source,target in pending:shutil.copytree(source,target)
    return sorted(set(available)-set(names))


def create(name,*,skills=(),modules=(),reuse_key=False,new_key=None,sources=(),services=None):
    from hermes_cli.profiles import create_profile,validate_profile_name,get_profile_dir
    from .services import environment
    validate_profile_name(name)
    destination=get_profile_dir(name).resolve()
    if not destination.is_relative_to(root_home()/'profiles'):raise PermissionError('Unsafe profile path')
    if destination.exists():raise FileExistsError('Profile already exists')
    skill_catalog=scientific_skills()
    if set(skills)-set(skill_catalog):raise ValueError('Unknown scientific skill selection')
    _validate_modules(modules)
    seed=deepcopy(read_config());key=current_key() if reuse_key else new_key
    terminal=environment(seed,destination)
    from .profile_environment import prepare as prepare_environment
    terminal=prepare_environment(terminal)
    persona=scientific_persona()+'\n\nScientific tools use this profile’s authorization. Sources are reference locations, not automatic reading/upload approvals.'
    if modules and not key:raise ValueError('Selected Boltzmann modules require a validated profile key.')
    if key:
        verified=authenticate_api_key(key)
        if not verified.authenticated:raise CredentialVerificationError(verified.message)
    def prepare(staging):
        from .profile_plugins import installed_links
        with installed_links(staging,services):pass
        # Native profiles carry the selected names; distribute their presentation
        # resources too so GUI-created profiles do not fall back to upstream gold.
        for folder,selected in [('skins',seed.get('display',{}).get('skin')),
                                ('dashboard-themes',seed.get('dashboard',{}).get('theme'))]:
            if not selected or Path(selected).name!=selected:continue
            source=get_home()/folder/(selected+'.yaml')
            if source.is_file() and not source.is_symlink():
                target=staging/folder/source.name;target.parent.mkdir(exist_ok=True)
                shutil.copy2(source,target)
        with profile_scope(staging):
            config={k:deepcopy(seed[k]) for k in ('_config_version','telemetry','model','display','dashboard','compression','auxiliary') if k in seed}
            config.update(terminal=terminal,plugins={'enabled':['boltzmann']},
                platform_toolsets={'cli':['hermes-cli',*(['boltzmann'] if modules else [])]},
                science={'skills':list(skills),'modules':list(modules),'services':[item['kind']+':'+item['name'] for item in services or ()],'sources':[dict(s) if isinstance(s,dict) else {'reference':s,'access':'reference-only'} for s in sources]})
            config['skills']={'disabled':install_selected_skills(staging,skills,catalog=skill_catalog)}
            config['mcp_servers']={}
            for service in services or ():
                if not service.get('verified'):raise ValueError('Selected service has not completed setup.')
                kind=service['kind'];service_name=service['name']
                if kind=='mcp':
                    config['mcp_servers'][service_name]=deepcopy(service['config'])
                elif kind=='plugin':
                    if service_name not in config['plugins']['enabled']:config['plugins']['enabled'].append(service_name)
                    config['plugins'].setdefault('entries',{})[service_name]=deepcopy(service.get('config',{}))
                else:raise ValueError('Unsupported service kind.')
                config['platform_toolsets']['cli'].extend(service_toolsets(service))
                for secret,value in service.get('secrets',{}).items():save_secret(secret,value)
            config['platform_toolsets']['cli']=list(dict.fromkeys(config['platform_toolsets']['cli']))
            update_config(lambda target:(target.clear(),target.update(config)))
            (staging/'workspace').mkdir(exist_ok=True)
            if key:
                import hashlib
                from hermes_constants import hermes_home_key
                save_secret(KEY_NAME,key)
                digest=hashlib.sha256(f'{hermes_home_key(destination)}\0{key}'.encode()).hexdigest()
                PluginState('boltzmann').set('authorization',digest)
    return create_profile(name,no_alias=True,no_skills=True,prepare_staging=prepare,
        soul=persona)


def _validate_modules(modules):
    from .contracts import ContractStore
    known={m['id'] for m in ContractStore().catalog['modules']}
    if set(modules)-known-{'*'}:raise ValueError('Unknown Boltzmann scientific module selection')


def service_toolsets(service):
    if 'toolsets' in service:return service['toolsets']
    return [('mcp-'+service['name']) if service['kind']=='mcp' else service['name']]


def update(name,*,skills=None,modules=None,sources=None,reuse_key=False,new_key=None,services=None,expected_fingerprint=None,reviewed_services=None):
    from hermes_cli.profiles import get_profile_dir
    from .services import fingerprint
    from . import profile_transactions as transaction
    from .host import home_key
    import re,hashlib
    home=resolve_home(name)
    if not home.is_dir():raise FileNotFoundError('Profile does not exist')
    skill_catalog={**scientific_skills(),**scientific_skills(home)}
    if modules is not None:_validate_modules(modules)
    if skills is not None and set(skills)-set(skill_catalog):raise ValueError('Unknown scientific skill selection')
    if any(not item.get('verified') for item in services or ()):raise ValueError('Selected services must complete their supported setup checks.')
    key=current_key() if reuse_key else new_key
    if key:
        verified=authenticate_api_key(key)
        if not verified.authenticated:raise CredentialVerificationError(verified.message)
    with profile_scope(home):
        transaction.recover()
        config=deepcopy(read_config())
        if expected_fingerprint and fingerprint(config)!=expected_fingerprint:
            raise ValueError('Profile configuration changed during review. Reopen the editor.')
        from .auth import available
        if modules and not key and not available():raise ValueError('Selected modules require this profile’s authorized Boltzmann key.')
        expected={name:transaction.read(home/name) for name in transaction._ALLOWED}
        science=config.setdefault('science',{})
        if skills is not None:
            disabled=install_selected_skills(home,skills,catalog=skill_catalog)
            from .profile_skills import apply
            apply(config,skills,skill_catalog,disabled)
            science['skills']=list(skills)
        if modules is not None:science['modules']=list(modules)
        if sources is not None:science['sources']=[dict(row) if isinstance(row,dict) else {'reference':row,'access':'reference-only'} for row in sources]
        if services is not None:
            prior=set(science.get('services',[]))
            reviewed=set(reviewed_services) if reviewed_services is not None else prior|{s['kind']+':'+s['name'] for s in services}
            selected={s['kind']+':'+s['name'] for s in services}
            plugins=config.setdefault('plugins',{});enabled=set(plugins.get('enabled',[]));disabled=set(plugins.get('disabled',[]))
            toolsets=list(config.setdefault('platform_toolsets',{}).get('cli',['hermes-cli']))
            for identity in reviewed-selected:
                kind,_,service_name=identity.partition(':')
                if kind=='mcp' and service_name in config.get('mcp_servers',{}):config['mcp_servers'][service_name]['enabled']=False
                if kind=='plugin' and service_name!='boltzmann':enabled.discard(service_name);disabled.add(service_name)
                toolsets=[value for value in toolsets if value not in {service_name,'mcp-'+service_name}]
            for service in services:
                service_name=service['name']
                if service['kind']=='mcp':config.setdefault('mcp_servers',{})[service_name]=deepcopy(service['config'])
                else:
                    enabled.add(service_name);disabled.discard(service_name)
                    plugins.setdefault('entries',{})[service_name]=deepcopy(service.get('config',{}))
                toolsets.extend(service_toolsets(service))
            plugins['enabled']=sorted(enabled|{'boltzmann'});plugins['disabled']=sorted(disabled-{'boltzmann'})
            config['platform_toolsets']['cli']=list(dict.fromkeys(toolsets))
            science['services']=sorted((prior-reviewed)|selected)
        if modules is not None:
            toolsets=config.setdefault('platform_toolsets',{}).setdefault('cli',['hermes-cli'])
            if modules and 'boltzmann' not in toolsets:toolsets.append('boltzmann')
            elif not modules:config['platform_toolsets']['cli']=[name for name in toolsets if name!='boltzmann']
        secrets={name:value for service in services or () for name,value in service.get('secrets',{}).items()}
        if key:secrets[KEY_NAME]=key
        replacements={}
        if secrets:
            text=(expected['.env'] or b'').decode()
            for variable,value in secrets.items():
                if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',variable) or not isinstance(value,str):raise ValueError('Invalid credential slot.')
                lines=[line for line in text.splitlines() if not re.match(rf'^\s*(?:export\s+)?{re.escape(variable)}\s*=',line)]
                text='\n'.join([*lines,f'{variable}={json.dumps(value)}'])+'\n'
            replacements['.env']=text.encode()
        if key:
            state_path='plugin-data/agent-plugin-boltzmann-07d90381/state.json'
            state=json.loads(expected[state_path] or b'{}')
            state['authorization']=hashlib.sha256(f'{home_key()}\0{key}'.encode()).hexdigest()
            replacements[state_path]=(json.dumps(state,indent=2)+'\n').encode()
        replacements['config.yaml']=(json.dumps(config,indent=2)+'\n').encode()
        from .profile_plugins import installed_links
        with installed_links(home,services):transaction.publish(replacements,expected)
    return home


def list_command(args='',**kwargs):
    return '\n'.join(('* ' if p['active'] else '  ')+p['name'] for p in list_profiles())


def create_command(args='',**kwargs):
    import shlex
    from hermes_cli.secret_prompt import masked_secret_prompt
    name=args.strip() or input('Profile name: ').strip()
    skills=input('Scientific skill names (comma separated; blank for none): ').strip().split(',')
    skills=[s.strip() for s in skills if s.strip()]
    modules=input('Boltzmann module IDs (comma separated; * for all; blank for none): ').strip().split(',')
    modules=[m.strip() for m in modules if m.strip()]
    reuse=False;key=None
    if modules:
        choice=input('Boltzmann credential: existing/new/omit: ' if current_key() else 'Boltzmann credential: new/omit: ').strip().lower()
        if choice=='existing' and current_key():reuse=True
        elif choice=='new':key=masked_secret_prompt('Profile Boltzmann API key: ')
        elif choice=='omit':modules=[]
        else:return 'Creation cancelled: choose an available credential option.'
    print(f'Create {name}: skills={skills}, modules={modules}; separate workspace; credentials hidden.')
    if input('Create profile? [y/N]: ').lower()!='y':return 'Creation cancelled.'
    home=create(name,skills=skills,modules=modules,reuse_key=reuse,new_key=key)
    return f'Created native profile {name}: {home}. Open it with sci-prototype -p {name}. No prepare command is needed.'


def capability_guard(tool_name,tool_args=None,**kwargs):
    selected=read_config().get('science',{}).get('modules')
    if not tool_name.startswith('boltzmann_') or selected is None:return None
    args=tool_args or kwargs.get('args') or {}
    job=args.get('job_name')
    if not selected:return {'action':'block','message':'Boltzmann is not selected for this profile.'}
    if job and '*' not in selected:
        from .contracts import ContractStore
        if ContractStore().tool(job).get('module_id') not in selected:
            return {'action':'block','message':'This scientific module is not selected for this profile.'}
    return None
