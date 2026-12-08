"""SCI's select-sections-first service setup for a new native profile."""
from copy import deepcopy
import re

from plugins.boltzmann import services, tooluniverse_research
from plugins.boltzmann.research_provider_defaults import DETAILS, needs_biomcp_setup
from plugins.boltzmann.profile_setup_services import setup_boltzmann, setup_mcp, progress
from .skill_add import Cancelled
from .skill_add_status import WizardInputTimeout


def _default(ui, name, config):
    if name == 'tooluniverse' and tooluniverse_research.needs_managed_setup(config):
        ui.show(f'ToolUniverse: prepare pinned tooluniverse=={tooluniverse_research.VERSION} in a managed, isolated environment. '
                'This downloads executable third-party code. Approved downloads remain after cancellation. '
                'Review the individual research operations before saving access.')
        ui.choose('Approve managed ToolUniverse installation?', ['Install dependencies', 'Cancel'])
        with progress(ui, 'ToolUniverse installation'):
            return services.prepare_mcp(name, config, approve_network=True, approve_local_execution=True)
    if needs_biomcp_setup(name, config):
        ui.show(DETAILS[name])
        ui.choose('Approve managed BioMCP installation?', ['Install dependencies', 'Cancel'])
        with progress(ui, 'BioMCP installation'):
            return services.prepare_mcp(name, config, approve_network=True, approve_local_execution=True)
    if name == 'pubmed':
        ui.show('PubMed uses the public third-party MCP at https://pubmed.caseyjhand.com/mcp. '
                'It is not an NCBI-operated endpoint; no local server dependency is needed.')
    elif name in DETAILS:
        ui.show(DETAILS[name])
    return config


def _plugin(ui, row):
    from plugins.boltzmann.profile_plugins import new_selection
    selected = new_selection(row)
    manifest = row['manifest']
    ui.show(f'Plugin {row["name"]}: {manifest.description}\nTools: {", ".join(manifest.provides_tools)}\n'
            f'Complete plugin permission scope: {", ".join(manifest.capabilities) or "standard plugin execution"}. '
            'Plugin code has host access. No per-tool isolation is promised. Installed code is reused; '
            'removing or changing that installation affects this profile. Authentication/execution is not tested here.')
    ui.choose('Enable this installed plugin with its complete permission scope?', ['Approve plugin', 'Cancel'])
    selected['credential_choice'] = 'none'
    selected['tools'] = list(manifest.provides_tools)
    return selected


def choose(cli, ui, home, config, scratch):
    priority = {'tooluniverse':0, 'boltzmann':1}
    options = dict(sorted(services.catalog().items(), key=lambda item:(
        priority.get(re.sub(r'[^a-z0-9]', '', item[1]['name'].lower()), 2), item[0].lower())))
    selected = []
    # Both independent selection sections finish before credentials, dependency
    # installation or discovery. This is the original SCI creation sequence.
    for kind, title in (('mcp', 'MCP connections'), ('plugin', 'Plugins (plugin-wide permissions)')):
        labels = {}
        for key, row in options.items():
            if row['kind'] != kind:
                continue
            origin = 'default setup' if kind == 'mcp' and row['name'] not in config.get('mcp_servers', {}) else 'source available'
            description = ('MCP: ' + DETAILS.get(row['name'], 'explicit tool selection after approved discovery') if kind == 'mcp'
                           else 'Plugin-wide access: ' + row['description'])
            labels[key] = description + f' [{origin}]'
        selected.extend(ui.many(title, labels))
    result = []
    for key in selected:
        row = options[key]
        prepared_config = None
        while True:
            try:
                if row['kind'] == 'mcp':
                    if prepared_config is None:
                        raw = deepcopy(row['config'])
                        if (row['name'] not in config.get('mcp_servers', {}) or
                            row['name'] == 'tooluniverse' and tooluniverse_research.needs_managed_setup(raw)):
                            raw = _default(ui, row['name'], raw)
                        prepared_config = raw
                    prepared = setup_mcp(cli, ui, home, row['name'], prepared_config, scratch)
                elif row['name'] == 'boltzmann':
                    prepared = setup_boltzmann(cli, ui, home, row['manifest'])
                else:
                    prepared = _plugin(ui, row)
                if getattr(cli, '_science_cancel', None) is not None and cli._science_cancel.is_set():
                    raise Cancelled()
                if prepared is not None:
                    if not isinstance(prepared, dict):
                        prepared = dict(kind=prepared.kind, name=prepared.name, config=prepared.config,
                            secrets=prepared.secrets, tools=prepared.tools, verified=prepared.verified,
                            credential_choice=prepared.credential_choice, oauth_home=prepared.oauth_home,
                            **({'toolsets':prepared.toolsets} if prepared.toolsets else {}),
                            **({'plugin_source':prepared.plugin_path} if prepared.plugin_path else {}))
                    result.append(prepared)
                break
            except (Cancelled, WizardInputTimeout, KeyboardInterrupt, EOFError):
                raise
            except Exception as error:
                cancel = getattr(cli, '_science_cancel', None)
                if cancel is not None and cancel.is_set():
                    if not isinstance(error, InterruptedError):
                        ui.show('Cancellation requested, but connection/probe cleanup could not be verified. '
                                'Review the service’s process state before retrying.')
                    raise Cancelled() from None
                from hermes_cli.mcp_config import redact_mcp_probe_text
                if isinstance(error, ValueError):
                    ui.show(redact_mcp_probe_text(str(error)))
                ui.show('Any software already installed remains available; approved partial downloads or remote authorizations may remain.')
                action = ui.choose(f'{row["name"]}: setup failed or is unsupported. No access granted. '
                    'Retry credential/setup review, remove this service, or cancel.', ['Retry', 'Remove service', 'Cancel'])
                if action == 'Remove service':
                    break
    return result
