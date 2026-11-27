"""Reviewed SCI setup over native Hermes profile publication and navigation."""
from copy import deepcopy
from pathlib import Path
import shlex

from plugins.boltzmann import profiles
from plugins.boltzmann.host import get_home, profile_scope, read_config
from .skill_add import Cancelled


def _name(ui, initial=''):
    from hermes_cli.profiles import validate_profile_name, get_profile_dir
    name = initial or ui.ask('Name your science profile:')
    while True:
        validate_profile_name(name)
        if name in {'main', 'default'}:
            raise ValueError('Choose a new name, not main/default.')
        if not get_profile_dir(name).exists():
            return name
        ui.choose(f'{name} already exists; nothing will be overwritten.', ['Rename', 'Cancel'])
        name = ui.ask('New profile name:')


def choose_sources(ui, initial=(), *, allow_edit=True):
    from urllib.parse import urlsplit
    result = [dict(row) for row in initial]
    while True:
        options = ['Done', 'Add file/folder', 'Add URL']
        if result:
            options.extend((['Edit source access'] if allow_edit else []) + ['Remove a source'])
        action = ui.choose(f'Optional sources: {len(result)} added' + ('. No source content is read during setup.' if allow_edit else ''), [*options, 'Cancel'])
        if action == 'Done':
            return result
        if action in {'Edit source access', 'Remove a source'}:
            labels = {f'{i + 1}. {row["reference"]} [{row["access"]}]': i for i, row in enumerate(result)}
            index = labels[ui.choose('Select a source; original files stay untouched.', [*labels, 'Cancel'])]
            if action == 'Remove a source':
                result.pop(index)
                continue
        else:
            value = ui.ask('Source path or public HTTPS URL:').strip().strip('\"').strip("'")
            parsed = urlsplit(value)
            if action == 'Add URL':
                if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
                    ui.show('Use a public HTTPS reference without credentials, query strings or fragments.')
                    continue
            else:
                if parsed.scheme in {'https', 'http'}:
                    ui.show('Choose Add URL for an HTTPS reference.')
                    continue
                path = Path(value).expanduser().resolve()
                if not (path.is_file() or path.is_dir()):
                    ui.show('That local file or folder does not exist.')
                    continue
                value = str(path)
            result.append({'reference': value, 'access': 'reference-only'})
            index = len(result) - 1
        ui.show('Adding a source does not read, download, index or upload it. Access choices are agent instructions, '
                'not filesystem sandbox rules. Local processing does not allow sending contents to a model.')
        modes = {'Reference only': 'reference-only', 'Allow local reading/processing': 'read-local',
                 'Allow relevant contents to selected model': 'model'}
        result[index]['access'] = modes[ui.choose('Source access', [*modes, 'Cancel'])]


def _has_boltzmann(services):
    return any((row['kind'], row['name']) == ('plugin', 'boltzmann') for row in services)


def _credential(ui, home, configured, required):
    from .profile_credentials import CredentialChoice, choose
    return choose(ui, target_home=home, configured=configured) if required else CredentialChoice('unchanged' if configured else 'unconfigured')


def _review(ui, draft, *, update, initial):
    from .profile_credentials import selected_services_text
    terminal, credential = draft['terminal'], draft['credential']
    boltzmann_tools = 'all tools enabled after save' if _has_boltzmann(draft['services']) else 'not selected'
    ui.show(f'Profile: {draft["name"]}\nSkills: {", ".join(draft["skills"]) or "none"}\n'
            f'Boltzmann scientific tools: {boltzmann_tools}\n'
            f'Tools/MCPs/plugins: {selected_services_text(draft["services"])}\nSources/access: {draft["sources"] or "none"}\n'
            f'Environment: {terminal.get("backend", "local")}\nWorkspace: {terminal.get("cwd", "profile workspace")}\n'
            f'Credential: {credential.label}; values hidden.')
    if update:
        selected = {row['kind'] + ':' + row['name'] for row in draft['services']}
        old = set(initial.get('science', {}).get('services', []))
        ui.show(f'Integrations added: {sorted(selected - old)}; disabled: {sorted(old - selected)}. '
                'Persona, environment, workspace, history and memory are preserved. Deselecting disables access; '
                'shared software is not uninstalled. Changes apply to a new conversation.')
    else:
        ui.show('Only reviewed capabilities and approved credentials are copied. LLM login uses existing shared '
                'authentication. Scientific dependencies are not automatically installed. No research jobs run during setup.')


def _update_and_save(cli, args='', ui=None):
    from .wizards import Wizard
    from .service_wizard import selections
    from .profile_credentials import recover as recover_credential
    from .skill_add_status import WizardInputTimeout
    from plugins.boltzmann.authentication import CredentialVerificationError
    from plugins.boltzmann.services import fingerprint
    from hermes_cli.config import is_managed
    ui = ui or Wizard(cli)
    saved, credential, services = (None, None, [])
    try:
        if is_managed():
            raise ValueError('Profile changes are administrator-managed in this installation.')
        words = shlex.split(args)
        if len(words) > 1:
            raise ValueError('Usage: /Update_profile ["profile-name"]')
        name = words[0] if words else ''
        ui.show(f'Reviewed source profile: main ({get_home()}). Only selected capabilities and explicitly approved credentials are copied.')
        rows = profiles.list_profiles()
        name = name or ui.choose('Profile to update', [row['name'] for row in rows] + ['Cancel'])
        if name == 'default':
            name = 'main'
        row = next((row for row in rows if row['name'] == name), None)
        if row is None:
            raise ValueError('Profile does not exist. Use /profile_list to see available profiles.')
        home = Path(row['path'])
        if (home / 'science-profile.json').exists():
            raise ValueError('This restricted legacy profile needs its existing repair/migration workflow. No isolation settings changed.')
        with profile_scope(home):
            original = deepcopy(read_config())
        reviewed_fingerprint = fingerprint(original)
        from plugins.boltzmann import profile_transactions as transaction
        persona_fingerprint = transaction.digest(transaction.read(home / 'SOUL.md'))
        current = original.get('science', {})
        catalog = profiles.scientific_skills()
        catalog.update(profiles.scientific_skills(home))
        from plugins.boltzmann.profile_skills import selected
        with profile_scope(home):
            defaults = selected(original, catalog)
        draft = {'name': name, 'home': home}
        draft['skills'] = ui.many('Scientific skills', catalog, defaults)
        draft['services'] = selections(ui, original, target_home=home)
        reviewed_services = list(ui.reviewed_services)
        configured = False
        from plugins.boltzmann.auth import available
        with profile_scope(home):
            configured = available()
        from plugins.boltzmann.model_endpoints import PROVIDER_NAMES
        model = original.get('model')
        needs_key = isinstance(model, dict) and model.get('provider') in PROVIDER_NAMES

        def choose_key():
            draft['credential'] = _credential(ui, home, configured, _has_boltzmann(draft['services']) or needs_key)
        choose_key()
        draft['sources'] = choose_sources(ui, current.get('sources', ()))
        draft['terminal'] = deepcopy(original.get('terminal', {}))

        def edit_integrations():
            nonlocal reviewed_services
            had_boltzmann = _has_boltzmann(draft['services'])
            draft['services'] = selections(ui, original, target_home=home, draft_services=draft['services'])
            reviewed_services = list(ui.reviewed_services)
            if not had_boltzmann and _has_boltzmann(draft['services']) and not needs_key:
                choose_key()

        edits = {'Edit skills': lambda: draft.update(skills=ui.many('Scientific skills', catalog, draft['skills'])), 'Edit integrations': edit_integrations, 'Edit credentials': choose_key, 'Edit sources': lambda: draft.update(sources=choose_sources(ui, draft['sources']))}
        while True:
            credential, services = (draft['credential'], draft['services'])
            if credential.mode == 'unconfigured':
                services = [row for row in services if (row['kind'], row['name']) != ('plugin', 'boltzmann')]
            _review(ui, {**draft, 'services': services}, update=True, initial=original)
            if needs_key and credential.mode == 'unconfigured' and (not configured):
                ui.show('The saved Boltzmann model needs /boltzmann_login before chat can run. No replacement provider will be selected.')
            action = ui.choose('Save these profile settings? Changes apply to the next session.', ['Save', *edits, 'Cancel'])
            if action != 'Save':
                edits[action]()
                continue
            try:
                new_key = credential.key if needs_key or _has_boltzmann(services) else None
                if new_key:
                    from plugins.boltzmann.authentication import AUTHENTICATE_URL, PLATFORM_URL
                    ui.show(f'Get a Boltzmann API key at {PLATFORM_URL}. Verification sends the selected key only to {AUTHENTICATE_URL}; read-only authentication, 15-second limit, no scientific job.')
                    ui.choose('Approve Boltzmann credential validation and reviewed publication?', ['Validate key and save', 'Cancel'])
                kwargs = dict(skills=draft['skills'], sources=draft['sources'], new_key=new_key, services=services)
                saved = profiles.update(name, **kwargs, expected_fingerprint=reviewed_fingerprint, reviewed_services=reviewed_services, expected_persona_fingerprint=persona_fingerprint)
                break
            except CredentialVerificationError as error:
                draft['credential'] = recover_credential(ui, error, credential, target_home=home, configured=configured)
        name, home = (draft['name'], draft['home'])
        ui.show(f'Saved native profile {name}: {saved}. Current conversation unchanged. Capability changes apply to a new conversation.')
        return (saved, name, home)
    except (Cancelled, WizardInputTimeout, KeyboardInterrupt, EOFError):
        ui.show(f'Profile {saved.name} remains saved; navigation cancelled.' if saved else 'Setup cancelled. No profile configuration saved. Approved downloads or remote OAuth grants may remain.')
        return True
    except (ValueError, OSError, PermissionError) as error:
        from hermes_cli.mcp_config import redact_mcp_probe_text
        text = str(error)
        values = [credential.key] if credential and credential.key else []
        values.extend((value for row in services for value in row.get('secrets', {}).values()))
        for value in values:
            if isinstance(value, str) and value:
                text = text.replace(value, '[hidden]')
        ui.show(('Profile saved, but navigation stopped: ' if saved else 'Setup stopped: ') + redact_mcp_probe_text(text))
        return True




def profile_wizard(cli, args='', update=False, ui=None):
    """Main supplies reviewed capability sources; navigation keeps its owning scope."""
    from .wizards import Wizard
    from .skill_add_status import WizardInputTimeout
    ui = ui or Wizard(cli)
    try:
        source_home = profiles.root_home()
        with profile_scope(source_home):
            if update:
                result = _update_and_save(cli, args, ui)
            else:
                words = shlex.split(args)
                if len(words) > 1:raise ValueError('Usage: /Create_profile ["profile-name"]')
                from .profile_creation import create_reviewed
                result = create_reviewed(cli, words[0] if words else '', ui)
    except (Cancelled, WizardInputTimeout, KeyboardInterrupt, EOFError):
        ui.show('Profile creation cancelled. No profile published. Approved downloads or remote OAuth grants may remain.')
        return True
    except (ValueError, OSError, PermissionError) as error:
        from hermes_cli.mcp_config import redact_mcp_probe_text
        ui.show('Setup stopped: ' + redact_mcp_probe_text(str(error)))
        return True
    if not isinstance(result, tuple):
        return result
    saved, name, home = result
    try:
        if update:
            if home.resolve() == get_home().resolve():
                action = ui.choose('Apply saved changes in a fresh conversation?', ['Keep current conversation', 'Start new conversation', 'Cancel'])
                if action == 'Start new conversation':
                    return cli._sci_leave_view(home, 'main')
        elif ui.choose('Activate the new profile now?', ['Stay in current profile', 'Activate now', 'Cancel']) == 'Activate now':
            return cli._sci_activate(name)
        return True
    except (Cancelled, WizardInputTimeout, KeyboardInterrupt, EOFError):
        ui.show(f'Profile {name} remains saved; navigation cancelled.')
        return True
    except (ValueError, OSError, PermissionError) as error:
        from hermes_cli.mcp_config import redact_mcp_probe_text
        ui.show('Profile saved, but navigation stopped: ' + redact_mcp_probe_text(str(error)))
        return True
