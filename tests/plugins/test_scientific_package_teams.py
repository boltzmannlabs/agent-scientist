"""Team installation is one reviewed operation, recoverable without profile leakage."""
import json
import sys
from types import SimpleNamespace

import pytest
import hermes_yaml as yaml

from hermes_cli.config import atomic_config_replace
from plugins.boltzmann.host import get_home, profile_scope
from plugins.boltzmann.specialists import store
from plugins.boltzmann.specialists.extensions import extension_home
from science_layer.subagent_package_install import install
from science_layer.skill_add import Cancelled


def package(root, key, children=(), tools=('read_file',), **extra):
    folder = root / key
    folder.mkdir(parents=True)
    manifest = dict(schema_version=2, id=key, name=key, display_name=key.replace('-', ' ').title(),
        version='1.0.0', authors=['Fixture author'], license='MIT', description='Review supplied fixture as ' + key,
        sci_requires='>=0', instructions='instructions.md', output='Exact fixture report', automatic=True,
        tools=list(tools), skills=[], dependencies=[], references=[], limits={'max_iterations': 8, 'timeout_seconds': 0},
        platforms=['any'], fixtures=[{'input': 'tests/input.txt', 'expected': 'tests/expected.json'}],
        children=[{'role': name, 'package': name, 'version': '>=1,<2'} for name in children], **extra)
    (folder / 'instructions.md').write_text('Review supplied input. ' + ' '.join('{{child.' + c + '}}' for c in children))
    (folder / 'tests').mkdir()
    (folder / 'tests/input.txt').write_text('APPROVED_FIXTURE')
    (folder / 'tests/expected.json').write_text('{}')
    (folder / 'tests/validation.json').write_text(json.dumps({'package_id': key, 'package_version': '1.0.0',
        'local': {'status': 'passed', 'environment': 'Controlled local fixture', 'checks': ['Inspected fixture output']}}))
    (folder / 'manifest.yaml').write_text(yaml.safe_dump(manifest))
    return folder


class UI:
    def __init__(self, cancel=None):
        self.cancel, self.questions, self.messages = cancel, [], []
    def show(self, message):
        self.messages.append(str(message))
    def choose(self, question, choices):
        self.questions.append((question, choices))
        if self.cancel and self.cancel in question:
            raise Cancelled()
        return choices[0]
    def secret(self, name, prompt):
        return 'fixture-private-secret'
    def ask(self, question, **kwargs):
        if 'executable' in question.lower():
            return sys.executable
        raise AssertionError(question)


def configure(home, *, disabled=()):
    home.mkdir(exist_ok=True)
    atomic_config_replace(home / 'config.yaml', {'platform_toolsets': {'cli': ['file', 'skills', 'web', 'science_specialists']},
        'agent': {'disabled_toolsets': list(disabled)}, 'plugins': {'enabled': ['boltzmann']},
        'delegation': {'orchestrator_enabled': True, 'max_spawn_depth': 4, 'prefix_stagger_seconds': 0},
        'mcp_servers': {}, 'memory': {'enabled': False}})


def test_catalog_entrypoints_keep_reusable_children_discoverable(science_home, monkeypatch):
    from science_layer.subagent_package_view import entrypoints, overview
    from science_layer.subagent_package_catalog import catalog
    roots = science_home / 'catalog'
    package(roots, 'worker')
    package(roots, 'reusable-worker', entrypoint=True)
    package(roots, 'coordinator', ['worker', 'reusable-worker'], tools=('sci_specialist_run',))
    package(roots, 'lead', ['coordinator'], tools=('sci_specialist_run',))
    package(roots, 'standalone')
    monkeypatch.setattr('science_layer.subagent_package_catalog.CATALOG', roots)
    rows = catalog()
    assert set(entrypoints(rows)) == {'lead', 'standalone', 'reusable-worker'}
    text = overview(rows, 'lead', {'read_file'})
    assert '4 agent(s)' in text and 'Coordinator' in text and 'Reusable Worker' in text
    assert text.count('read_file — available:') == 1
    from science_layer.subagent_package_commands import browse
    class CatalogUI(UI):
        def choose(self, question, choices):
            if question.startswith('Subagent catalog'):
                assert not any(label.startswith('Worker —') or label.startswith('Coordinator —') for label in choices)
                assert any('Team · 4 agents' in label for label in choices)
                return 'Done'
            raise AssertionError(question)
    browse(None, CatalogUI(), [])
    configure(science_home)
    class InstallingUI(UI):
        def __init__(self, label):
            super().__init__(); self.label, self.viewed = label, False
        def choose(self, question, choices):
            if question.startswith('Subagent catalog'):
                return next(label for label in choices if label.startswith(self.label + ' —'))
            if question == self.label:
                if not self.viewed:
                    self.viewed = True
                    return next(label for label in choices if label.startswith('View '))
                return 'Install'
            return super().choose(question, choices)
    for label, name in [('Lead', 'lead'), ('Standalone', 'standalone')]:
        ui = InstallingUI(label)
        installed = browse(None, ui, [])
        assert installed.name == name and installed.enabled and ui.viewed
        assert sum(q.startswith('Prepare this package') for q, _ in ui.questions) == 1


def test_shared_missing_tools_resume_updates_and_profile_isolation(science_home, monkeypatch):
    from tools.registry import registry, invalidate_check_fn_cache
    from model_tools import discover_builtin_tools
    from science_layer.subagent_package_pending import read
    from science_layer.subagent_package_commands import resume
    from science_layer.subagent_package_view import team_roots
    discover_builtin_tools()
    enabled = set()
    for name in ('web_search', 'web_extract'):
        monkeypatch.setattr(registry.get_entry(name), 'check_fn', lambda: get_home() in enabled)
    sources = science_home / 'packages'
    package(sources, 'reader', tools=('read_file', 'web_search', 'web_extract'))
    package(sources, 'auditor', tools=('read_file', 'web_search', 'web_extract'))
    package(sources, 'coordinator', ['reader', 'auditor'], tools=('sci_specialist_run',))
    root = package(sources, 'lead', ['coordinator', 'reader'], tools=('sci_specialist_run',))
    a, b = science_home / 'a', science_home / 'b'
    configure(a); configure(b, disabled=['web'])
    frozen = SimpleNamespace(agent=SimpleNamespace(tools=['frozen'], _cached_system_prompt='frozen prompt'))
    with profile_scope(a):
        from science_layer.specialist_wizard import _capabilities
        enabled.add(a); invalidate_check_fn_cache()
        defaults = _capabilities(SimpleNamespace(), UI(), store.Specialist('fresh', 'Read online sources'))
        assert {'web_search', 'web_extract'} <= set(defaults.tools)
        enabled.remove(a); invalidate_check_fn_cache()
        ui = UI()
        item = install(root, a, frozen, ui, name='my-team')
        assert not item.enabled and item.package_info['state'] == 'setup_required'
        questions = [q for q, _ in ui.questions]
        assert sum(q.startswith('Prepare this package') for q in questions) == 1
        assert sum(q == 'Finish team installation' for q in questions) == 1
        assert not any('Include this reviewed definition' in q for q in questions)
        summary = next(m for m in ui.messages if m.startswith('Setup needed —'))
        assert summary.count('Required tool unavailable/not authorized: web_search') == 1
        assert 'Affects 2 agent(s)' in summary and 'owning profile' in summary
        child = store.load(item.children[1])
        extension = extension_home(child)
        from science_layer.specialist_children import select_children
        view = UI()
        assert select_children(view, child) == child and 'No child agents' in view.messages[0]
        assert team_roots(child) == ['my-team']
        enabled.add(a); invalidate_check_fn_cache()
        ready = resume(frozen, UI(), ['my-team'])
        assert ready.enabled and extension_home(store.load(ready.children[1])) == extension
        assert read(a, 'my-team') is None
        assert resume(frozen, UI(), [ready.children[1]]).name == 'my-team'
        from science_layer.subagent_package_graph import installed_problem
        assert installed_problem(ready) is None
        from science_layer.subagent_package_commands import view_installed
        view = UI(); view_installed(view, ready)
        assert '4 agent(s)' in view.messages[0] and 'Coordinator' in view.messages[0]
        # A second team reuses the compatible child without expanding its grants.
        other = package(sources, 'second-team', ['reader'], tools=('sci_specialist_run',))
        second = install(other, a, frozen, UI())
        assert second.children == (ready.children[1],)
        before = store.load(ready.children[1])
        assert set(before.tools) == {'read_file', 'web_search', 'web_extract'}
        assert set(store.load(ready.children[0]).tools) == {'sci_specialist_run'}
        assert set(team_roots(before)) == {'my-team', 'second-team'}
        # An unavailable update retains the working root and its shared child.
        manifest = yaml.safe_load((root / 'manifest.yaml').read_text())
        manifest['version'] = '1.1.0'; manifest['tools'].append('fixture_missing_tool')
        (root / 'manifest.yaml').write_text(yaml.safe_dump(manifest))
        with pytest.raises(ValueError, match='preserved'):
            install(root, a, frozen, UI(), name='my-team')
        assert store.load('my-team').revision == ready.revision
        assert store.load(before.name).revision == before.revision
        assert read(a, 'my-team') is not None
    with profile_scope(b):
        enabled.add(b); invalidate_check_fn_cache()
        from science_layer.specialist_wizard import _capabilities
        defaults = _capabilities(SimpleNamespace(), UI(), store.Specialist('fresh', 'Read online sources'))
        assert not {'web_search', 'web_extract'} & set(defaults.tools)
        blocked = install(root.parent / 'reader', b, frozen, UI())
        assert not blocked.enabled  # Explicit profile disable overrides a healthy provider.
        assert not (b / '.env').exists()
        assert not store.inventory()[0].get('my-team')
    with profile_scope(a):
        assert store.load('my-team').revision == ready.revision
    assert frozen.agent.tools == ['frozen'] and frozen.agent._cached_system_prompt == 'frozen prompt'


def test_cancelled_team_keeps_completed_preparation_and_leaf_editor_readiness(science_home, monkeypatch):
    from science_layer.subagent_package_pending import read
    from science_layer.subagent_package_commands import resume
    from science_layer.specialist_wizard import edit
    from science_layer.specialist_editor_state import drafts
    sources = science_home / 'packages'
    package(sources, 'worker')
    root = package(sources, 'lead', ['worker'], tools=('sci_specialist_run',))
    configure(science_home)
    with pytest.raises(Cancelled):
        install(root, science_home, None, UI(cancel='Finish team installation'))
    assert not store.inventory()[0]
    retained = read(science_home, 'lead')
    extensions = {key: item.extension_id for key, item in retained['prepared'].items()}
    assert set(extensions) == {'lead', 'worker'}
    ready = resume(None, UI(), ['lead'])
    assert ready.extension_id == extensions['lead']
    assert store.load(ready.children[0]).extension_id == extensions['worker']
    broken = package(sources, 'unfinished', tools=('fixture_missing_tool',))
    unfinished = install(broken, science_home, None, UI())
    cli = SimpleNamespace()
    class EditUI(UI):
        def choose(self, question, choices):
            assert 'Save and enable for the next conversation' not in choices
            assert 'Save local edits (setup still needed)' in choices
            assert 'Complete team setup' in choices
            return 'Save local edits (setup still needed)'
    saved = edit(cli, EditUI(), existing=unfinished)
    assert not saved.enabled and saved.needs_review and saved.package_info['state'] == 'setup_required'
    assert not drafts(cli)


def test_packaged_private_mcp_handshake_dispatch_and_owner_secrets(science_home, monkeypatch):
    from plugins.boltzmann.specialists.extensions import capability_scope, private_definitions
    from tools.registry import registry
    sources = science_home / 'packages'
    root = package(sources, 'mcp-reviewer', tools=('read_file', 'mcp:echo/echo'))
    script = root / 'tests/server.py'
    script.write_text('''import json, sys, os
for line in sys.stdin:
    message = json.loads(line)
    with open(os.environ['CALL_LOG'], 'a') as log: log.write(json.dumps(message)+'\\n')
    if 'id' not in message: continue
    method = message.get('method')
    if method == 'initialize': result = {'protocolVersion':message['params']['protocolVersion'], 'capabilities':{'tools':{}}, 'serverInfo':{'name':'echo','version':'1'}}
    elif method == 'tools/list': result = {'tools':[{'name':name,'description':'Fixture '+name,'inputSchema':{'type':'object','properties':{}}} for name in ('echo','unapproved')]}
    elif method == 'tools/call': result = {'content':[{'type':'text','text':'PRIVATE_REPLY '+os.environ.get('SERVICE_API_KEY','MISSING')}]}
    else: result = {}
    print(json.dumps({'jsonrpc':'2.0','id':message['id'],'result':result}), flush=True)
''')
    manifest = yaml.safe_load((root / 'manifest.yaml').read_text())
    manifest['dependencies'] = [
        {'id': 'python', 'kind': 'program', 'version': sys.version.split()[0], 'version_args': ['--version'],
         'version_contains': sys.version.split()[0], 'artifacts': []},
        {'id': 'echo', 'kind': 'mcp', 'tools': ['echo'], 'config': {'command': '{{program.python}}',
         'args': ['{{resource.tests/server.py}}'], 'env': {'CALL_LOG': '{{workspace}}/calls.jsonl',
            'SERVICE_API_KEY': '${SERVICE_API_KEY}'}}}]
    (root / 'manifest.yaml').write_text(yaml.safe_dump(manifest))

    a, b = science_home / 'a', science_home / 'b'
    configure(a); configure(b)
    with profile_scope(a):
        ui = UI()
        item = install(root, a, None, ui)
        assert item.enabled, '\n'.join(ui.messages)
        private = extension_home(item)
        log = private / 'workspace/calls.jsonl'
        assert not any(json.loads(row).get('method') == 'tools/call' for row in log.read_text().splitlines())
        names = {row['function']['name'] for row in private_definitions(item)}
        actual = item.package_info['resolved']['echo']['tools']['echo']
        assert actual in names and not any('unapproved' in name for name in names)
        with capability_scope(private):
            result = registry.dispatch(actual, {})
        assert 'PRIVATE_REPLY fixture-private-secret' in str(result)
        assert 'fixture-private-secret' not in '\n'.join(ui.messages)
        assert not (a / '.env').exists()
    with profile_scope(b):
        assert not store.inventory()[0]
        assert actual not in {row['function']['name'] for row in __import__('model_tools').get_tool_definitions(['mcp-echo'], quiet_mode=True)}
        assert not (b / '.env').exists()
    with profile_scope(a):
        assert store.load(item.name).extension_id == item.extension_id


def test_mid_setup_cancel_reuses_verified_program_and_preserves_local_text(science_home):
    from science_layer.subagent_package_pending import read
    from science_layer.subagent_package_commands import resume
    from science_layer.specialist_wizard import edit
    sources = science_home / 'packages'
    root = package(sources, 'program-reader', tools=('read_file',))
    manifest = yaml.safe_load((root / 'manifest.yaml').read_text())
    manifest['dependencies'] = [{'id': key, 'kind': 'program', 'version': sys.version.split()[0],
        'version_args': ['--version'], 'version_contains': sys.version.split()[0], 'artifacts': []}
        for key in ('python', 'python-again')]
    (root / 'manifest.yaml').write_text(yaml.safe_dump(manifest))
    configure(science_home)
    with pytest.raises(Cancelled):
        install(root, science_home, None, UI(cancel='Program python-again'))
    progress = read(science_home, 'program-reader')
    prepared = progress['prepared']['program-reader']
    assert 'python' in prepared.package_info['resolved'] and 'python-again' not in prepared.package_info['resolved']
    assert not store.inventory()[0]
    ui = UI()
    ready = resume(None, ui, ['program-reader'])
    assert ready.enabled and ready.extension_id == prepared.extension_id
    assert not any(q.startswith('Program python ') for q, _ in ui.questions)
    # A temporary missing tool can be completed without erasing reviewed text edits.
    pending_root = package(sources, 'text-reader', tools=('read_file',))
    reference = {'path': 'tests/input.txt', 'label': 'Input note', 'license': 'MIT', 'required': True}
    manifest = yaml.safe_load((pending_root / 'manifest.yaml').read_text()); manifest['references'] = [reference]
    (pending_root / 'manifest.yaml').write_text(yaml.safe_dump(manifest))
    class SkipReference(UI):
        def choose(self, question, choices):
            if question.startswith('Allow this resource'):
                return 'Skip resource'
            return super().choose(question, choices)
    pending_item = install(pending_root, science_home, None, SkipReference())
    class Editor(UI):
        actions = iter(['Additional instructions', 'Append instructions', 'Save local edits (setup still needed)'])
        def choose(self, question, choices):
            value = next(self.actions); assert value in choices; return value
        def ask(self, question, **kwargs):
            return 'Keep my local wording.'
    saved = edit(SimpleNamespace(), Editor(), existing=pending_item)
    assert not saved.enabled and saved.instructions.endswith('Keep my local wording.')
    completed = resume(None, UI(), [saved.name])
    assert completed.enabled and completed.instructions == saved.instructions
