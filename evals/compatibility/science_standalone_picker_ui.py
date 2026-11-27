"""Exercise shared standalone menus through real terminal keys, with both backends."""
from pathlib import Path
import argparse,ast,json,sys,uuid,textwrap
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
from conversation_endurance import Terminal, terminal_python
import launch


def through_entry(code):
    # Replace only the native command workload; the SCI entry point still
    # resolves the owning profile skin and installs its normal CLI factory.
    return ('def fixture_main():\n'+textwrap.indent(code,'    ')+
        '\nimport importlib\nnative=importlib.import_module("hermes_cli.main")\n'
        'native.main=fixture_main\nfrom science_layer.entry import main\nmain()\n')


def run(pin,pyte):
    home,env=launch.environment(pin,state_set='standalone-pickers-'+uuid.uuid4().hex[:8])
    launch.initialize(home)
    env['TERM']='xterm-256color';env['COLORTERM']='truecolor';env.pop('NO_COLOR',None)
    palette=next(ast.literal_eval(n.value) for n in ast.parse((ROOT/'science/integrations/hermes/cli_layer/skin_defaults.py').read_text()).body
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DEFAULT_COLORS' for t in n.targets))
    frames=[];reports=[]
    for backend in ('advertised','truecolor','curses','keyboard-fallback'):
        menu_env=dict(env)
        if backend=='advertised':menu_env.pop('PROMPT_TOOLKIT_COLOR_DEPTH',None)
        else:menu_env['PROMPT_TOOLKIT_COLOR_DEPTH']='DEPTH_24_BIT' if backend=='truecolor' else 'DEPTH_8_BIT'
        report=ROOT.parent/'evidence'/f'{pin}-standalone-picker-{backend}'
        code=('import sys,json\n'+('sys.modules["curses"]=None\n' if backend=='keyboard-fallback' else '')+
            'from hermes_cli.curses_ui import curses_radiolist,curses_checklist,curses_single_select\n'
            'rows=["Entry "+str(i) for i in range(30)]\n'
            'value=curses_radiolist("Standalone radio",rows,headings={0:"Section one",1:"Section two"},cancel_returns=-1,searchable=True)\n'
            'assert value==1,value\nprint("RADIO_OK",flush=True)\n'
            'value=curses_checklist("Standalone checklist",["One","Two"],set())\n'
            'assert value=={0,1},value\nprint("CHECKLIST_OK",flush=True)\n'
            'value=curses_single_select("Standalone searchable list",rows,searchable=True)\n'
            'assert value==29,value\nprint("SEARCH_OK",flush=True)\n'
            'value=curses_radiolist("Standalone cancel",["Keep"],cancel_returns=-1)\n'
            'assert value==-1,value\nprint("CANCEL_OK",flush=True)\n')
        viewer=None
        try:
            viewer=Terminal([str(launch.interpreter(pin)),'-c',through_entry(code)],menu_env,home,report,pyte)
            viewer.wait('Standalone radio')
            viewer.send('\x1b[B');viewer.settle()
            frames.append({'backend':backend,'screen':viewer.screen.display[:]})
            assert '→ (○) Entry 1' in '\n'.join(viewer.screen.display),'Heading was selected instead of a choice'
            if backend in {'advertised','truecolor'}:
                y=next(i for i,line in enumerate(viewer.screen.display) if '→ (○) Entry 1' in line)
                x=viewer.screen.display[y].index('Entry 1');cell=viewer.screen.buffer[y][x]
                assert cell.fg==palette['banner_text'][1:].lower(),cell
                assert cell.bg==palette['completion_menu_current_bg'][1:].lower(),cell
                assert cell.bold
            viewer.send('\r');viewer.wait('Standalone checklist')
            viewer.send(' \x1b[B \r');viewer.wait('Standalone searchable list')
            viewer.send('/Entry 29');viewer.settle()
            frames.append({'backend':backend,'screen':viewer.screen.display[:]})
            assert 'Entry 29' in '\n'.join(viewer.screen.display)
            viewer.send('\r');viewer.wait('Standalone cancel')
            viewer.send('\x1b');viewer.wait('CANCEL_OK')
            viewer.child.wait(timeout=10)
            assert viewer.child.returncode==0
            reports.append({'backend':backend,'passed':True,'exact_rgb_checked':backend in {'advertised','truecolor'}})
        except Exception as error:
            reports.append({'backend':backend,'passed':False,'error':repr(error),
                'screen':viewer.screen.display if viewer else []})
        finally:
            if viewer:viewer.close()
    report=ROOT.parent/'evidence'/f'{pin}-custom-shared-pickers'
    code=('import curses,time\n'
        'from rich.console import Console\n'
        'from hermes_cli.plugins_cmd_toggle import _run_composite_ui\n'
        '_run_composite_ui(curses,["fixture"],["Fixture extension"],{0},set(),[],Console())\n'
        'print("PLUGIN_BROWSER_OK",flush=True)\n'
        'from hermes_cli.sessions_cmd_browse import _CursesBrowser\n'
        'rows=[{"id":"fixture-"+str(i),"title":"Fixture chat "+str(i),"source":"cli",'
        '"message_count":i+1,"last_active":time.time(),"_status":"complete"} for i in range(2)]\n'
        'browser=_CursesBrowser(curses,rows,None)\ncurses.wrapper(browser.run)\n'
        'assert browser.result=="fixture-1",browser.result\nprint("SESSION_BROWSER_OK",flush=True)\n')
    viewer=None
    try:
        viewer=Terminal([str(launch.interpreter(pin)),'-c',through_entry(code)],env,home,report,pyte)
        viewer.wait('General Plugins')
        viewer.send('\x1b[32u');viewer.settle()
        assert '→ [ ] Fixture extension' in '\n'.join(viewer.screen.display)
        viewer.send('\x1b[32u');viewer.settle()
        assert '→ [✓] Fixture extension' in '\n'.join(viewer.screen.display)
        frames.append({'backend':'native plugin browser','screen':viewer.screen.display[:]})
        viewer.send('\x1b');viewer.wait('Browse sessions')
        viewer.send('\x1b[B');viewer.settle()
        frames.append({'backend':'native session browser','screen':viewer.screen.display[:]})
        assert '→ Fixture chat 1' in '\n'.join(viewer.screen.display)
        viewer.send('\r');viewer.wait('SESSION_BROWSER_OK')
        viewer.child.wait(timeout=10)
        assert viewer.child.returncode==0
        reports.append({'backend':'custom plugin/session browsers','passed':True})
    except Exception as error:
        reports.append({'backend':'custom plugin/session browsers','passed':False,'error':repr(error),
            'screen':viewer.screen.display if viewer else []})
    finally:
        if viewer:viewer.close()
    result={'runtime':pin,'passed':all(row['passed'] for row in reports),'backends':reports,
        'production_requests':0,'scientific_jobs':0}
    (ROOT.parent/'evidence'/f'{pin}-standalone-pickers.json').write_text(json.dumps(result,indent=2)+'\n')
    (ROOT.parent/'evidence'/f'{pin}-standalone-picker-screens.json').write_text(json.dumps(frames,indent=2)+'\n')
    print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',choices=['candidate','baseline'],default='candidate')
    args=parser.parse_args()
    raise SystemExit(run(args.runtime,terminal_python(__file__)))
