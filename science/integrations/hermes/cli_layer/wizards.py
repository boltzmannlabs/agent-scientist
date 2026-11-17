"""SCI setup uses the host clarify panel; raw stdin never competes with its UI."""
from pathlib import Path
from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope,read_config
from plugins.boltzmann.specialists import store

from .skill_add import Cancelled

class Wizard:
    def __init__(self,cli):self.cli=cli
    def show(self,text):self.cli._console_print(str(text))
    def ask(self,question,choices=(),*,allow_blank=False):
        result=self.cli._clarify_callback([{'qid':'sci_setup','question':question,'choices':list(choices),'multi_select':False,'allow_other':True}])
        answers=result.get('answers',{})
        value=answers.get('sci_setup')
        if result.get('outcome')=='submitted' and allow_blank and 'sci_setup' in answers and value is None:return ''
        if result.get('outcome')!='submitted' or not isinstance(value,str):raise Cancelled()
        value=value.strip()
        if not value and not allow_blank:raise Cancelled()
        return value
    def secret(self,name,prompt):
        import queue,time
        cli=self.cli
        if not getattr(cli,'_app',None):
            from hermes_cli.secret_prompt import masked_secret_prompt
            value=masked_secret_prompt(prompt+': ')
            if not value:raise Cancelled()
            return value
        cli._capture_modal_input_snapshot()
        answers=queue.Queue()
        cli._secret_state={'var_name':name,'prompt':prompt,'metadata':{},'response_queue':answers}
        cli._secret_deadline=time.monotonic()+120
        cli._app.invalidate()
        try:
            value=answers.get(timeout=120)
            if not isinstance(value,str) or not value.strip():raise Cancelled()
            return value.strip()
        except queue.Empty:raise Cancelled()
        finally:
            cli._secret_state=None;cli._secret_deadline=0
            cli._restore_modal_input_snapshot();cli._app.invalidate()

    def choose(self,question,choices):
        while True:
            value=self.ask(question,choices)
            if value=='Cancel':raise Cancelled()
            if value in choices:return value
            self.show('Select a listed choice, or cancel.')
    def many(self,title,options,selected=()):
        from .selection import select_science_items
        from tools.skills_hub_models import _parse_frontmatter
        descriptions={}
        for name,value in options.items():
            if isinstance(value,Path):
                metadata=_parse_frontmatter((value/'SKILL.md').read_text(encoding='utf-8-sig'))
                description=metadata.get('description','Scientific skill')
            elif isinstance(value,dict):description=value.get('description','Configured integration')
            else:description=value
            descriptions[name]=' '.join(str(description).split())
        return sorted(select_science_items(self,title,descriptions,selected=set(selected)&set(options)))


def _profile_sources(ui,current):
    references=[row['reference'] for row in current.get('sources',())]
    while True:
        action=ui.choose('Optional sources: references only, with no automatic reading or upload.',
                        ['Keep sources','Add source reference','Remove source reference','Cancel'])
        if action=='Keep sources':return references
        if action=='Add source reference':
            value=ui.ask('Local file/folder path or public HTTPS URL; saved as a reference only.')
            if not value.startswith('https://') and not Path(value).expanduser().exists():
                ui.show('That local path does not exist.');continue
            if value not in references:references.append(value)
        elif references:
            references.remove(ui.choose('Remove which source?',references+['Cancel']))


def profile_wizard(cli,args='',update=False):
    ui=Wizard(cli)
    try:
        if update:
            rows=profiles.list_profiles();name=args.strip(' "') or ui.choose('Update which profile?',[r['name'] for r in rows]+['Cancel'])
            target=next((r for r in rows if r['name']==name),None)
            if target is None:raise ValueError('Profile does not exist. Use /profiles_list to see available profiles.')
            home=Path(target['path'])
            with profile_scope(home):current=read_config().get('science',{})
        else:
            name=args.strip(' "') or ui.ask('Unique profile name');current={}
            from hermes_cli.profiles import validate_profile_name,get_profile_dir
            validate_profile_name(name)
            if get_profile_dir(name).exists():raise ValueError('Profile already exists. Choose another name or use /Update_profile.')
        from .service_wizard import selections
        from plugins.boltzmann.services import fingerprint
        if update:
            with profile_scope(home):current_config=read_config()
        else:current_config={}
        reviewed_fingerprint=fingerprint(current_config)
        skill_catalog=profiles.scientific_skills()
        if update:skill_catalog.update(profiles.scientific_skills(home))
        from plugins.boltzmann.profile_skills import selected as selected_profile_skills
        if update:
            with profile_scope(home):skill_defaults=selected_profile_skills(current_config,skill_catalog)
        else:skill_defaults=()
        selected_skills=ui.many('Scientific skills',skill_catalog,skill_defaults)
        from plugins.boltzmann.contracts import ContractStore
        modules={module['id']:module.get('title',module['id']) for module in ContractStore().catalog['modules']}
        selected_services=selections(ui,current_config,target_home=home if update else None)
        boltzmann_selected=any(s['name']=='boltzmann' and s['kind']=='plugin' for s in selected_services)
        selected_modules=ui.many('Boltzmann scientific modules',modules,list(modules) if '*' in current.get('modules',()) else current.get('modules',())) if boltzmann_selected else []
        from .profile_credentials import CredentialChoice,choose as choose_credential,recover as recover_credential,selected_services_text
        from plugins.boltzmann.authentication import CredentialVerificationError
        from plugins.boltzmann.profile_environment import ImageUnavailable
        configured=False
        if update:
            from plugins.boltzmann.auth import available
            with profile_scope(home):configured=available()
        owner_config=current_config if update else read_config()
        needs_model_key=owner_config.get('model',{}).get('provider')=='boltzmann_models'
        credential=choose_credential(ui,target_home=home if update else None,configured=configured) if selected_modules or needs_model_key else CredentialChoice('unchanged' if configured else 'unconfigured')
        references=_profile_sources(ui,current)
        while True:
            if credential.mode=='unconfigured':
                selected_modules=[]
                selected_services=[s for s in selected_services if (s['kind'],s['name'])!=('plugin','boltzmann')]
            ui.show(f'Profile: {name}\nSkills: {selected_skills}\nScientific modules: {selected_modules}\nTools/MCPs/plugins: {selected_services_text(selected_services)}\nSources: {references} (references only)\nEnvironment: {owner_config.get("terminal",{}).get("backend","local")} with its own workspace\nCredential: '+credential.label)
            if needs_model_key and credential.mode=='unconfigured' and not configured:
                ui.show('The saved Boltzmann model needs /boltzmann_login before chat can run. No replacement provider will be selected.')
            if ui.choose('Save these profile settings?',['Save','Cancel'])!='Save':raise Cancelled()
            try:
                kwargs=dict(skills=selected_skills,modules=selected_modules,sources=references,new_key=credential.key,services=selected_services)
                if update:home=profiles.update(name,**kwargs,expected_fingerprint=reviewed_fingerprint,reviewed_services=ui.reviewed_services)
                else:home=profiles.create(name,**kwargs)
                break
            except CredentialVerificationError as error:
                credential=recover_credential(ui,error,credential,target_home=home if update else None,configured=configured)
            except ImageUnavailable as error:
                from .environment_wizard import recover as recover_environment
                recover_environment(ui,error)
        ui.show(f'Saved native profile {name}: {home}. Existing conversation state is retained; capability changes apply to a new conversation.')
        if not update:
            try:activate=ui.choose('Activate this profile now?',['Activate now','Stay here','Cancel'])
            except Cancelled:
                ui.show(f'Profile {name} remains saved. Activation cancelled; the current profile is unchanged.');return True
            if activate=='Activate now':return cli._sci_activate('profile:main' if name=='main' else name)
        return True
    except Cancelled:
        ui.show('Setup cancelled. No unreviewed settings were saved.');return True
    except (ValueError,OSError,PermissionError) as error:
        ui.show(f'Setup stopped: {error}');return True


def specialist_wizard(cli,args='',update=False):
    from .specialist_editor_state import SpecialistUI
    from .specialist_wizard import edit
    from .skill_add_status import WizardInputTimeout
    ui=SpecialistUI(cli)
    try:
        name=args.strip(' "') or None
        if update and not name:
            name=ui.choose('Update which specialist?',[*store.inventory()[0],'Cancel'])
        saved=edit(cli,ui,name=name,existing=store.load(name) if update else None)
        if saved:
            from .specialist_capabilities import enable_dispatch
            enable_dispatch()
        return True
    except (Cancelled,WizardInputTimeout):
        ui.show('Specialist draft retained in this CLI/profile. Reopen creation or editing to continue.');return True
    except (ValueError,OSError,PermissionError) as error:
        ui.show(f'Specialist setup stopped: {error}. Your draft is retained.');return True
