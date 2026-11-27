"""Original SCI creation sequence over the native Hermes profile publisher."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
import shutil
import tempfile
import threading

from plugins.boltzmann import profiles
from plugins.boltzmann.host import get_home, read_config, state_root
from .skill_add import Cancelled


@contextmanager
def review_workspace(ui):
    root = state_root()/'profile-reviews'
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='sci-profile-review-', dir=root))
    try:
        yield scratch
    finally:
        from tools.mcp_tool_config import _close_mcp_stderr_logs
        from hermes_constants import hermes_home_key
        from .skill_add_status import WizardInputTimeout
        _close_mcp_stderr_logs(scope=hermes_home_key(scratch))
        while True:
            try:
                shutil.rmtree(scratch)
                break
            except OSError:
                ui.show(f'Temporary setup cleanup could not remove {scratch}. This does not undo a saved profile. '
                        'The folder may contain staged credentials. Close any process using it before retrying cleanup, '
                        'or remove it manually later.')
                try:
                    action = ui.choose('Clean up temporary setup files?', ['Retry cleanup', 'Keep temporary files for now'])
                except (Cancelled, KeyboardInterrupt, EOFError, WizardInputTimeout):
                    break
                if action != 'Retry cleanup':
                    break


def create_reviewed(cli, name, ui):
    from .profile_wizard import _name, choose_sources
    from .profile_creation_services import choose
    from .environment_wizard import prepare
    from plugins.boltzmann.services import fingerprint
    from hermes_cli.profiles import get_profile_dir
    from hermes_cli.config import is_managed
    if is_managed():
        raise ValueError('Profile creation is administrator-managed in this installation.')
    profiles.reviewed_model_seed(read_config())
    name = _name(ui, name)
    home = get_profile_dir(name)
    source = get_home()
    original = deepcopy(read_config())
    reviewed = fingerprint(original)
    ui.show(f'Source profile: {source}. Only reviewed skills, services and approved credentials will be copied. '
            'LLM login uses the existing shared authentication mechanism.')
    from tools.skills_hub_models import _parse_frontmatter
    labels={}
    for skill,path in profiles.scientific_skills().items():
        metadata=_parse_frontmatter((path/'SKILL.md').read_text(encoding='utf-8-sig'))
        origin='profile-local' if path.is_relative_to(source/'skills') else 'bundled default'
        labels[skill]=' '.join(str(metadata.get('description') or skill).split())+f' [{origin}]'
    skills = ui.many('Scientific skills', labels)
    cli._science_cancel = threading.Event()
    try:
        with review_workspace(ui) as scratch:
            selected = choose(cli, ui, source, original, scratch)
            boltzmann = next((row for row in selected if (row['kind'], row['name']) == ('plugin', 'boltzmann')), None)
            key = boltzmann['secrets']['BOLTZMANN_API_KEY'] if boltzmann is not None else None
            modules = ['*'] if boltzmann is not None else []
            sources = choose_sources(ui, allow_edit=False)
            terminal = prepare(ui, original, home)
            if terminal.get('backend') == 'docker':
                ui.show('Approved local sources are mounted read-only under /sources. Reference-only entries are not mounted.')
            tools = ', '.join(f'{row["name"]} ({len(row.get("tools", []))} tools; credentials: '
                f'{row.get("credential_choice", "none")}, values hidden)' for row in selected) or 'none'
            ui.show(f'Create profile {name}?\nSkills: {", ".join(skills) or "none"}\nTools: {tools}\n'
                    f'Environment: {terminal["backend"]}\nWorkspace: {home/"workspace"}\nSources/access: {sources or "none"}\n'
                    'Selected skill instructions will be available. Specialist scientific dependencies are not automatically installed. '
                    'Routing/collaboration remains opt-in; original profile settings and conversation stay unchanged.')
            model = profiles.initial_model(original, has_boltzmann_key=bool(key))
            if model == {'provider': 'unconfigured'}:
                ui.show('This profile starts without a model. Use /boltzmann_login to connect Boltzmann or /model to choose a connected provider.')
            ui.choose(f'Create profile “{name}”?', ['Create profile', 'Cancel'])
            if cli._science_cancel.is_set():
                raise Cancelled()
            saved = profiles.create(name, skills=skills, modules=modules, sources=sources, new_key=key,
                services=selected, reviewed_terminal=terminal, expected_source_fingerprint=reviewed)
        ui.show(f'Created {name}: {saved}. Selected capabilities enabled; no --prepare command needed. '
                'Scientific software requirements still apply. No research jobs ran during setup.')
        return saved, name, home
    finally:
        cli._science_cancel = None
