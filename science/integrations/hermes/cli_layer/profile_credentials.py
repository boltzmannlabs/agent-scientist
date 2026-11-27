"""Explicit key choices and read-only authentication recovery for profile drafts."""
from dataclasses import dataclass,field
from plugins.boltzmann.host import get_home
from plugins.boltzmann.auth import current_key


@dataclass(frozen=True)
class CredentialChoice:
    mode:str='unconfigured'
    key:str|None=field(default=None,repr=False)

    @property
    def label(self):
        return {'unchanged':'keep this profile’s saved key','reuse':'copy the reviewed source-profile key',
                'new':'new profile key','unconfigured':'Boltzmann tools not selected; saved credentials retained'}[self.mode]


def choose(ui,*,target_home=None,configured=False):
    # Snapshot the selected source key. Rotation in the reviewed source profile during
    # review must not copy a different key than the one the user approved.
    existing=current_key()
    options=[]
    if configured:options.append('Keep this profile’s saved key')
    if existing and not (configured and target_home==get_home()):options.append('Use existing profile key')
    options.extend(['Enter new profile key','Leave Boltzmann unconfigured','Cancel'])
    answer=ui.choose('Boltzmann credential for this profile; existing means a private copy from the reviewed source profile. Values stay hidden.',options)
    if answer=='Keep this profile’s saved key':return CredentialChoice('unchanged')
    if answer=='Use existing profile key':return CredentialChoice('reuse',existing)
    if answer=='Enter new profile key':return CredentialChoice('new',ui.secret('BOLTZMANN_API_KEY','New profile Boltzmann API key'))
    return CredentialChoice()


def recover(ui,error,choice,*,target_home=None,configured=False):
    ui.show(str(error)+' Your reviewed selections are retained. No rejected credential was saved.')
    answer=ui.choose('Boltzmann verification failed. How should this draft continue?',
                     ['Retry verification','Choose another credential','Remove Boltzmann tools','Cancel'])
    if answer=='Retry verification':return choice
    if answer=='Choose another credential':return choose(ui,target_home=target_home,configured=configured)
    return CredentialChoice()


def selected_services_text(services):
    rows=[]
    for service in services:
        label=service['kind']+':'+service['name']
        scope=', '.join(service['config'].get('tools',{}).get('include',[])) if service['kind']=='mcp' else 'plugin-wide access'
        if service['kind']=='mcp' and not scope:scope='existing native permissions; not an explicit tool allowlist'
        rows.append(label+' ('+scope+'; '+service['verification']+')' if service.get('verification') else label+' ('+scope+')')
    return '; '.join(rows) or 'none'
