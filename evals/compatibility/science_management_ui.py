"""Drive real SCI management dialogs in a fresh profile with no model submissions."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import ast
import json
import os
import sys
import subprocess
import threading
import time
import uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
import launch
from conversation_endurance import Terminal, terminal_python
from qualification_transport import write


def run(pin,pyte):
    home,env=launch.environment(pin,state_set='management-ui-'+uuid.uuid4().hex[:8])
    launch.initialize(home)
    posts=[]
    class Stub(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            raw=json.dumps({'data':[{'id':'management-fixture','context_length':131072}]}).encode()
            self.send_response(200);self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_POST(self):
            posts.append(self.path)
            self.send_response(503);self.end_headers()
    server=ThreadingHTTPServer(('127.0.0.1',0),Stub)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    config=json.loads((home/'config.yaml').read_text())
    config.update(model={'provider':'custom:management-fixture','default':'management-fixture','api_mode':'chat_completions'},
        providers={'management-fixture':{'base_url':f'http://127.0.0.1:{server.server_port}/v1',
            'api_mode':'chat_completions','key_env':'SCI_MANAGEMENT_LLM_KEY'}},
        auxiliary={'title_generation':{'model_upgrade_enabled':False}},platform_toolsets={'cli':['file']})
    (home/'config.yaml').write_text(json.dumps(config))
    (home/'.env').write_text('SCI_MANAGEMENT_LLM_KEY=fake-management-only\n')
    for index in range(11):
        folder=home/'skills'/f'management-fixture-{index:02}';folder.mkdir(parents=True)
        (folder/'SKILL.md').write_text(f'---\nname: management-fixture-{index}\ndescription: Qualification metadata\n---\nFixture instructions')
    reference=home/'workspace/reference.txt';reference.write_text('Controlled fixture reference; no private material.')
    instructions=home/'workspace/purpose.md';instructions.write_text('# Review evidence\nPreserve row identifiers and cite references.')
    extra_instructions=home/'workspace/extra-instructions.md';extra_instructions.write_text('# Additional review\nExplain limitations.')
    fixture=home/'qualification-transports';fixture.mkdir();write(fixture,{})
    questions=home/'management-question.json';finished=home/'management-command.json'
    # Observe the actual modal requests; every answer still travels through the
    # real terminal, native key bindings and native clarification callback.
    observer=('from science_layer.cli import ScientistCLI\n'
        'import json,os\nfrom pathlib import Path\n'
        'original=ScientistCLI._clarify_callback\nsequence=[0]\n'
        'def observe(self,rows,*a,**kw):\n'
        ' sequence[0]+=1\n path=Path('+repr(str(questions))+')\n'
        ' temporary=path.with_suffix(".tmp")\n'
        ' temporary.write_text(json.dumps({"sequence":sequence[0],"questions":rows}))\n'
        ' os.replace(temporary,path)\n return original(self,rows,*a,**kw)\n'
        'ScientistCLI._clarify_callback=observe\n'
        'process=ScientistCLI.process_command\n'
        'def command(self,text,*a,**kw):\n'
        ' result=process(self,text,*a,**kw)\n'
        ' path=Path('+repr(str(finished))+');temporary=path.with_suffix(".tmp")\n'
        ' temporary.write_text(json.dumps({"command":text}));os.replace(temporary,path)\n'
        ' return result\n'
        'ScientistCLI.process_command=command\n')
    code=observer+'from science_layer.entry import main\nraise SystemExit(main())'
    env['PYTHONPATH']=str(fixture)+os.pathsep+env['PYTHONPATH']
    env['TERM']='xterm-256color';env['COLORTERM']='truecolor';env.pop('NO_COLOR',None)
    report=ROOT.parent/'evidence'/(pin+'-management-ui')
    result={'passed':False,'runtime':pin,'scientific_jobs':0,'model_requests':0}
    palette=next(ast.literal_eval(n.value) for n in ast.parse((ROOT/'science/integrations/hermes/cli_layer/skin_defaults.py').read_text()).body
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DEFAULT_COLORS' for t in n.targets))
    viewer=None;sequence=0;seen=[];active_command="";catalog_frames=[];capability_frames=[];shared_frames=[];rgb_checks=[]
    def check_selected_rgb():
        candidates=[(y,line) for y,line in enumerate(viewer.screen.display)
            if line.lstrip().startswith('│') and ('◉ ' in line or '❯ [' in line)]
        assert candidates,'No selected SCI row visible'
        y,line=candidates[0];x=line.index('◉ ') if '◉ ' in line else line.index('❯ [')
        cell=viewer.screen.buffer[y][x]
        assert cell.fg==palette['banner_title'][1:].lower(),cell
        assert cell.bg==palette['completion_menu_current_bg'][1:].lower(),cell
        assert cell.bold
        rgb_checks.append({'command':active_command,'foreground':cell.fg,'background':cell.bg,'bold':cell.bold})
    def answer(row,choice):
        options=row.get('choices') or []
        viewer.settle()
        if choice=='@escape':
            viewer.send('\x1b');return
        if options:
            if choice not in options:raise AssertionError((row['question'],choice,options))
            if active_command.startswith('/capabilities') and row.get('numbered_choices') is False:
                viewer.send('1');viewer.settle()
                assert json.loads(questions.read_text())['sequence']==sequence,'Unnumbered capability card accepted a numeric shortcut'
            viewer.send('\x1b[B'*options.index(choice))
            viewer.until(lambda:'↑/↓ choose · Enter confirm · Esc cancel' in '\n'.join(viewer.screen.display),
                'shared SCI picker for '+row['question'])
            check_selected_rgb()
            shared_frames.append({'command':active_command,'question':row['question'],
                'screen':viewer.screen.display[:]})
            if active_command.startswith(('/boltzmann_tools','/capabilities')):
                marker='◉ '+choice[:20]
                viewer.until(lambda:marker in '\n'.join(viewer.screen.display),'SCI radio choice '+choice)
                visible='\n'.join(viewer.screen.display)
                assert '↑/↓ choose · Enter confirm · Esc cancel' in visible
                frames=capability_frames if active_command.startswith('/capabilities') else catalog_frames
                frames.append({'question':row['question'],'selected':choice,'screen':viewer.screen.display[:]})
            viewer.send('\r')
        else:viewer.send(choice+'\r')
    def drive(command,decide,completed):
        nonlocal sequence,active_command
        active_command=command
        start=len(viewer.output)
        finished.unlink(missing_ok=True)
        viewer.send(command);viewer.settle();viewer.send('\r')
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            viewer.pump()
            if questions.exists():
                current=json.loads(questions.read_text())
                if current['sequence']>sequence:
                    sequence=current['sequence'];row=current['questions'][0];seen.append(row['question'])
                    answer(row,decide(row))
                    continue
            if finished.exists() and json.loads(finished.read_text()).get('command')==command:
                if completed and completed not in viewer.output[start:]:
                    viewer.wait(completed,start)
                viewer.ready('main');return
            if viewer.child.poll() is not None:raise AssertionError('CLI exited during '+command)
        raise AssertionError('Did not finish '+command+'; last question: '+str(seen[-1:]))
    def choose_first(row):return row['choices'][0]
    def profile(row):
        title=row['question'];options=row.get('choices') or []
        if title.startswith('Scientific skills') or title.startswith('MCP connections') or title.startswith('Plugins ('):
            return 'Done'
        if title.startswith('Optional sources'):return 'Done'
        if title.startswith('Save these profile settings'):return 'Save'
        if title.startswith('Create profile “'):return 'Create profile'
        if title.startswith('Activate the new profile'):return 'Stay in current profile'
        if title.startswith('Activate this profile'):return 'Stay here'
        raise AssertionError(('Unexpected profile dialog',title,options))
    try:
        viewer=Terminal([str(launch.interpreter(pin)),'-c',code,'--cli'],env,home,report,pyte)
        viewer.wait('Welcome to Agent Scientist');viewer.ready('main')
        viewer.send('\x10')  # Native command palette (Ctrl+P).
        viewer.until(lambda:'◉ /' in '\n'.join(viewer.screen.display),'SCI command palette')
        viewer.send('usage')
        viewer.until(lambda:'◉ /usage' in '\n'.join(viewer.screen.display),'filtered SCI command palette')
        active_command='Ctrl+P';check_selected_rgb()
        shared_frames.append({'command':'Ctrl+P','screen':viewer.screen.display[:]})
        viewer.send('\x1b');viewer.ready('main')
        viewer.send('/model');viewer.settle();viewer.send('\r')
        viewer.until(lambda:'◉ ' in '\n'.join(viewer.screen.display) and 'Cancel' in '\n'.join(viewer.screen.display),
            'SCI model provider picker')
        active_command='/model';check_selected_rgb()
        shared_frames.append({'command':'/model','screen':viewer.screen.display[:]})
        viewer.send('\x1b');viewer.ready('main')
        for command in ('/profiles_list','/profile_list'):
            drive(command,lambda row:'Done','main [active]')
        stage=[0]
        def capabilities(row):
            options=row['choices']
            if row['question'].startswith('Capabilities [') and 'Choose a category' in row['question']:
                return 'Search'
            if not options:return 'read_file'
            if options==['Back','Done']:return 'Back'
            if stage[0]==0:
                stage[0]=1;return next(c for c in options if c.startswith('read_file ['))
            return 'Done'
        drive('/capabilities',capabilities,'Capabilities closed. Nothing changed.')
        capabilities_before=(home/'config.yaml').read_bytes()
        capability_route=iter(['Tools|','Next page','Previous page','@first-entry','Back','Back',
            'Skills|','Next page','Previous page','@first-entry','Back','Back',
            'MCP connections|','@first-entry','Back','Back','Plugins|','@first-entry','Back','Back',
            'Service providers|','@first-entry','Back','Back','Done'])
        def capability_navigation(row):
            answer=next(capability_route)
            if answer.endswith('|'):return next(c for c in row['choices'] if c.startswith(answer[:-1]+' ('))
            if answer=='@first-entry':return next(c for c in row['choices'] if ' [' in c)
            return answer
        drive('/capabilities',capability_navigation,'Capabilities closed. Nothing changed.')
        empty_route=iter(['Back','Done'])
        drive('/capabilities search no-capability-fixture',lambda row:next(empty_route),'Capabilities closed. Nothing changed.')
        drive('/capabilities',lambda row:'@escape','Capabilities closed. Nothing changed.')
        drive('/capabilities setup',lambda row:'Cancel','Setup cancelled.')
        assert (home/'config.yaml').read_bytes()==capabilities_before,'Read-only/cancelled capability views changed saved configuration'

        stage[0]=0
        def catalog(row):
            options=row['choices']
            if options==['Back','Done']:return 'Back'
            if stage[0]==0:
                stage[0]=1
                return next(c for c in options if c not in {'Search','Back','Done','Clear search','Next page','Previous page'})
            return 'Done'
        drive('/boltzmann_tools search Agriculture',catalog,'Catalog closed. Nothing changed.')
        route=iter(['Protein Engineering','Next page','Previous page','@first-tool','Back','Search','antibody','Clear search',
            'Back','Simulation tools','Back','Small Molecule Design','@first-tool','Back','Back','Search','no-tool-with-this-name','Clear search','Back','Done'])
        def catalog_navigation(row):
            answer=next(route)
            return next(c for c in row['choices'] if '→' in c) if answer=='@first-tool' else answer
        drive('/boltzmann_tools',catalog_navigation,'Catalog closed. Nothing changed.')
        drive('/boltzmann_tools',lambda row:'@escape','Catalog closed. Nothing changed.')
        drive('/Create_profile dialog-lab',profile,'Created dialog-lab:')
        edits=[False]
        def update(row):
            if row['question'].startswith('Save these profile settings') and not edits[0]:
                edits[0]=True;return 'Edit skills'
            return profile(row)
        drive('/Update_profile dialog-lab',update,'Saved native profile dialog-lab')
        def specialist(row):
            title=row['question'];options=row.get('choices') or []
            if title.startswith('What should this specialist do'):return str(instructions)
            if title.startswith('Skills /') or title.startswith('Tools /'):return 'Done'
            if title.startswith('What should the specialist return'):return 'Cited summary'
            if title=='Review specialist':
                assert 'Add capabilities' not in options and 'Use standard tools' not in options
                assert 'Edit skills/tools' in options and 'Add for this subagent only' in options
                return 'Save and enable for the next conversation'
            raise AssertionError(('Unexpected specialist dialog',title,options))
        drive('/Create_subagent reviewer',specialist,'Saved reviewer. Explicit and automatic use enabled')
        def edit_specialist(row):
            if row['question'].startswith('Choose a specialist to edit'):
                return next(c for c in row['choices'] if c.startswith('reviewer ['))
            return specialist(row)
        drive('/Update_subagent',edit_specialist,'Saved reviewer. Explicit and automatic use enabled')
        definition=home/'subagents/reviewer.json'
        original=json.loads(definition.read_text())
        route=iter(['Edit purpose/output','','','Additional instructions','Keep current instructions',
                    'Additional instructions','Back','Additional instructions','Done',
                    'Additional instructions','Replace instructions','','Additional instructions','Append instructions','',
                    'Save and enable for the next conversation'])
        drive('/Update_subagent reviewer',lambda row:next(route),'Saved reviewer. Explicit and automatic use enabled')
        saved=json.loads(definition.read_text())
        assert all(saved[key]==original[key] for key in ('purpose','output','instructions','instruction_source','tools','skills'))
        before=definition.read_bytes()
        route=iter(['Additional instructions','Append instructions',str(extra_instructions),'Additional instructions','Cancel'])
        drive('/Update_subagent reviewer',lambda row:next(route),'Subagent action cancelled.')
        assert definition.read_bytes()==before,'Cancelling instruction editing persisted an unsaved draft'
        route=iter(['Resume draft','Additional instructions','Done','Save and enable for the next conversation'])
        drive('/Update_subagent reviewer',lambda row:next(route),'Saved reviewer. Explicit and automatic use enabled')
        assert json.loads(definition.read_text())['instructions']==original['instructions'].rstrip()+'\n\n'+extra_instructions.read_text()
        route=iter(['Additional instructions','Clear instructions','Save and enable for the next conversation'])
        drive('/Update_subagent reviewer',lambda row:next(route),'Saved reviewer. Explicit and automatic use enabled')
        assert json.loads(definition.read_text())['instructions']==''
        route=iter(['Additional instructions',str(instructions),'Save and enable for the next conversation'])
        drive('/Update_subagent reviewer',lambda row:next(route),'Saved reviewer. Explicit and automatic use enabled')
        result.update(optional_blank_edits_keep_values=True,instruction_navigation=True,
            markdown_append=True,cancel_keeps_saved_definition=True,draft_resume=True,explicit_clear=True)
        drive('/subagents',lambda row:'Done',None)
        assert not posts,'Management unexpectedly called an inference endpoint'
        model_code="import json;from pathlib import Path;from hermes_cli.config import read_user_config_raw;print('SCI_MANAGEMENT_MODEL='+json.dumps(read_user_config_raw(Path("+repr(str(home/'config.yaml'))+"))['model']))"
        model_result=subprocess.check_output([str(launch.interpreter(pin)),'-c',model_code],env=env,text=True)
        current_model=json.loads(model_result.split('SCI_MANAGEMENT_MODEL=')[-1].strip())
        assert current_model==config['model']
        assert (home/'profiles/dialog-lab/config.yaml').is_file()
        item=json.loads((home/'subagents/reviewer.json').read_text())
        assert 'Preserve row identifiers' in item['instructions'] and item['output']=='Cited summary'
        assert item['automatic'] is True and item['enabled'] is True and item['needs_review'] is False
        result.update(passed=True,dialogs=len(seen),shared_picker_frames=len(shared_frames),exact_rgb_checks=len(rgb_checks),catalog_radio_frames=len(catalog_frames),capability_radio_frames=len(capability_frames),checks=['shared SCI question cards','exact selected foreground/background/bold','native model picker','native command palette','profile list alias','capability search/details',
            'scientific catalog details','native profile create/update review','Markdown specialist instructions',
            'searchable unnamed specialist update','specialist browser'],questions=seen)
    except Exception as error:
        result.update(error=repr(error),questions=seen)
        if viewer:result['last_screen']=viewer.screen.display
    finally:
        if viewer:viewer.close()
        server.shutdown();server.server_close()
        result['model_requests']=len(posts)
        report.with_suffix('.capability-screens.json').write_text(json.dumps(capability_frames,indent=2)+'\n')
        report.with_suffix('.catalog-screens.json').write_text(json.dumps(catalog_frames,indent=2)+'\n')
        report.with_suffix('.shared-picker-screens.json').write_text(json.dumps(shared_frames,indent=2)+'\n')
        report.with_suffix('.shared-picker-rgb.json').write_text(json.dumps(rgb_checks,indent=2)+'\n')
        report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',choices=['candidate','baseline'],default='candidate')
    args=parser.parse_args()
    raise SystemExit(run(args.runtime,terminal_python(__file__)))
