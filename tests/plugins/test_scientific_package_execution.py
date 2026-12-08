"""Installed teams execute real native children with verified result handoffs."""
import json
from pathlib import Path

import httpx
import hermes_yaml as yaml

from plugins.boltzmann import auth, onboarding, model_client, model_context
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope, update_config
from plugins.boltzmann.specialists import runtime, store
from science_layer.subagent_package_install import install


def test_installed_team_delivers_reader_and_auditor_results_a_b_a(science_home, monkeypatch):
    from run_agent import AIAgent
    from hermes_cli.plugins import discover_plugins
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'fixture'))
    monkeypatch.setattr(auth, 'validate_api_key', lambda key: True)
    monkeypatch.setattr(model_context, 'model_limits', lambda model: model_context.ModelLimits(131072, 4096, 'fixture'))
    sources = science_home / 'packages'
    for name in ('reader', 'auditor', 'lead'):
        root = sources / name; (root / 'tests').mkdir(parents=True)
        manifest = dict(schema_version=2, id=name, name=name, version='1.0.0', authors=['Fixture'], license='MIT',
            description='Read an approved file' if name != 'lead' else 'Coordinate reader and auditor', sci_requires='>=0',
            instructions='instructions.md', output='Exact fixture report', tools=['sci_specialist_run'] if name == 'lead' else ['read_file'],
            skills=[], dependencies=[], references=[], limits={'max_iterations': 8, 'timeout_seconds': 0}, platforms=['any'],
            fixtures=[{'input':'tests/input.txt','expected':'tests/expected.json'}])
        if name == 'lead':
            manifest['children'] = [{'role': child, 'package': child, 'version': '>=1,<2'} for child in ('reader', 'auditor')]
        (root / 'manifest.yaml').write_text(yaml.safe_dump(manifest))
        (root / 'instructions.md').write_text('Use the exact supplied inputs and return the exact report.')
        (root / 'tests/input.txt').write_text('SYNTHETIC')
        (root / 'tests/expected.json').write_text('{}')
    class UI:
        def show(self, text): pass
        def choose(self, text, choices): return choices[0]
    expected, calls = {}, []
    def artifacts(value):
        if isinstance(value, str):
            try: return artifacts(json.loads(value))
            except (ValueError, TypeError): return []
        if isinstance(value, list):
            return [path for child in value for path in artifacts(child)]
        if isinstance(value, dict):
            return list(value.get('report_artifacts', [])) + [path for child in value.values() for path in artifacts(child)]
        return []
    def respond(request):
        body = json.loads(request.content); calls.append(body)
        assert request.headers['Authorization'] == 'Bearer fixture-' + expected['label']
        names = {row['function']['name'] for row in body.get('tools', [])}
        user = next(row['content'] for row in reversed(body['messages']) if row['role'] == 'user')
        prior = [row for row in body['messages'] if row['role'] == 'tool']
        worker = 'READER_TASK_ID' in user
        auditor = 'AUDITOR_TASK_ID' in user
        name, arguments = None, None
        if worker or auditor:
            assert 'terminal' not in names and 'execute_code' not in names
            if prior:
                assert expected['marker'] in json.dumps(prior)
                message = {'role':'assistant','content': ('AUDITED ' if auditor else 'READER_REPORT ') + expected['marker']}
            else:
                name, arguments = 'read_file', {'path': str(expected['report'] if auditor else expected['path'])}
        elif not prior:
            name, arguments = 'sci_specialist_run', {'specialist':expected['reader'],
                'task':'READER_TASK_ID Read exactly ' + str(expected['path']), 'artifacts':[str(expected['path'])], 'delivery':'intermediate'}
        elif len(prior) == 1:
            received = list(dict.fromkeys(artifacts(prior[0]['content'])))
            expected['report'] = next(Path(path) for path in received if path.endswith('.md'))
            assert expected['report'].read_text() == 'READER_REPORT ' + expected['marker']
            name, arguments = 'sci_specialist_run', {'specialist':expected['auditor'],
                'task':'AUDITOR_TASK_ID Read the exact reader report', 'artifacts':received, 'delivery':'intermediate'}
        else:
            assert 'AUDITED ' + expected['marker'] in json.dumps(prior)
            message = {'role':'assistant','content':'LEAD_FINAL ' + expected['marker']}
        if name:
            if name not in names:
                arguments, name = {'name':name, 'arguments':arguments}, 'tool_call'
            message = {'role':'assistant','tool_calls':[{'id':'fixture-' + str(len(calls)), 'type':'function',
                'function':{'name':name,'arguments':json.dumps(arguments)}}]}
        return httpx.Response(200, json={'id':'fixture-' + str(len(calls)), 'object':'chat.completion', 'created':1,
            'model':'qwen', 'choices':[{'index':0,'message':message,'finish_reason':'tool_calls' if name else 'stop'}],
            'usage':{'prompt_tokens':200,'completion_tokens':20,'total_tokens':220}})
    original = model_client.BoltzmannClient.__init__
    def initialize(self, **kwargs):
        kwargs['http_client'] = httpx.Client(transport=httpx.MockTransport(respond))
        original(self, **kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient, '__init__', initialize)
    for label in ('a','b','a'):
        home = science_home / label; home.mkdir(exist_ok=True)
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(model={'provider':'boltzmann_models','default':'qwen'},
                plugins={'enabled':['boltzmann']}, compression={'enabled':False},
                auxiliary={'title_generation':{'model_upgrade_enabled':False}},
                delegation={'max_spawn_depth':4,'orchestrator_enabled':True,'prefix_stagger_seconds':0},
                platform_toolsets={'cli':['file','skills','science_specialists']}))
            onboarding.login(token='fixture-' + label)
            if not store.inventory()[0]:
                install(sources / 'lead', home, None, UI())
            nodes = store.inventory()[0]
            expected.update(label=label, path=home/'input.txt', marker='PROFILE_' + label.upper(),
                reader=next(item.name for item in nodes.values() if item.package_info['id']=='reader'),
                auditor=next(item.name for item in nodes.values() if item.package_info['id']=='auditor'))
            expected['path'].write_text(expected['marker'])
            discover_plugins(force=True)
            parent = AIAgent(provider='boltzmann_models', model='qwen', api_key='fixture-' + label,
                enabled_toolsets=['file','science_specialists'], skip_memory=True, skip_context_files=True,
                skip_background_review=True, quiet_mode=True, max_iterations=8, platform='cli', max_tokens=512)
            try:
                parent._current_turn_id = 'fixture-package-turn'
                value = json.loads(runtime.run('lead','LEAD_TASK_ID Review ' + str(expected['path']),
                    assignment={'inputs':[str(expected['path'])]},parent_agent=parent))
                assert 'LEAD_FINAL ' + expected['marker'] in json.dumps(value), value
                assert runtime.exact_report('rewrite',session_id=parent.session_id,turn_id='fixture-package-turn') == 'LEAD_FINAL ' + expected['marker']
                from plugins.boltzmann.specialists.runs import history
                recent = history()
                assert {row['specialist'] for row in recent} >= {'lead',expected['reader'],expected['auditor']}
                assert all(row['status']=='completed' for row in recent), recent
            finally:
                parent.close()
