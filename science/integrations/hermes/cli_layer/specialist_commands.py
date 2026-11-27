"""Saved specialist management; actual work stays on the native delegation rail."""
from dataclasses import asdict,replace
from pathlib import Path
import json,os,shlex
from plugins.boltzmann.specialists import store,runs,extensions
from plugins.boltzmann import profiles
from .skill_add import Cancelled
from .specialist_editor_state import SpecialistUI
from .specialist_browser import browse
from .specialist_wizard import edit, review_text

USAGE=('/Create_subagent [name]\n/Update_subagent [name]\n/subagents [search text]\n/subagent run <name> <task>\n/subagent show|edit|enable|disable|delete <name>\n'
 '/subagent status [run-id] | history\n/subagent stop <run-id> | steer <run-id> <message>\n'
 '/subagent copy <name> <profile> [new-name]\n/subagent duplicate <name> <new-name>\n'
 '/subagent export <name> <file.json> | import <file.json> [name]')


def _export(ui,args):
    if len(args)!=2:raise ValueError('Usage: /subagent export <name> <file.json>')
    item=extensions.without_private(store.load(args[0]))
    item=replace(item,sources=(),source_documents=(),source_manifest='',instruction_source='',children=(),enabled=False,automatic=True,needs_review=True)
    ui.choose('Export instructions and capability names, excluding credentials, references, history and private grants?', ['Export','Cancel'])
    path=Path(args[1]).expanduser().absolute()
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w') as output:json.dump(asdict(item),output,indent=2)
    ui.show('Exported '+str(path))


def _import(ui,args):
    if len(args) not in {1,2}:raise ValueError('Usage: /subagent import <file.json> [name]')
    path=Path(args[0]).expanduser()
    if path.is_symlink():raise ValueError('Import a regular definition file.')
    with path.open('rb') as source:raw=source.read(store._MAX_BYTES+1)
    if len(raw)>store._MAX_BYTES:raise ValueError('Specialist definition exceeds its size limit.')
    item=extensions.without_private(store.Specialist.parse(json.loads(raw)))
    item=replace(item,name=args[1] if len(args)>1 else item.name,sources=(),source_documents=(),source_manifest='',instruction_source='',children=(),enabled=False,automatic=True,needs_review=True)
    ui.choose('Import disabled definition for review? No credentials, files or runs will be imported.', ['Import','Cancel'])
    saved=store.save(item);ui.show('Imported '+saved.name+'. Review with /Update_subagent before use.')


def _history(ui,args,*,running_only=False):
    rows=runs.history()
    if running_only:rows=[row for row in rows if row['status']=='running']
    if args:rows=[row for row in rows if row['run_id']==args[0]]
    if not rows:ui.show('No matching specialist runs in this profile.');return
    for row in rows[:30]:ui.show(json.dumps(row,indent=2))


def dispatch(cli,command,ui=None):
    ui=ui or SpecialistUI(cli)
    try:
        parts=shlex.split(command);args=parts[1:]
        verb=parts[0].lstrip('/').lower()
        allowed_while_busy=verb=='subagent' and args and args[0].lower() in {'status','history','stop','steer','show'}
        if getattr(cli,'_agent_running',False) and not allowed_while_busy:
            raise ValueError('Finish or stop the current turn before managing or assigning specialists.')
        if verb in {'create_subagent','update_subagent'}:
            if len(args)>1:raise ValueError('Usage: /'+parts[0].lstrip('/')+' [name]')
            if verb=='update_subagent' and not args:
                saved=browse(cli,ui,edit_only=True)
            else:
                saved=edit(cli,ui,name=args[0] if args else None,
                           existing=store.load(args[0]) if verb=='update_subagent' else None)
            if saved:
                from .specialist_capabilities import enable_dispatch
                enable_dispatch()
            return True
        if verb=='subagents' or not args:
            browse(cli,ui,' '.join(args) if verb=='subagents' else '')
            return True
        action,args=args[0].lower(),args[1:]
        if action in {'package','catalog'}:
            from . import subagent_package_commands
            if action=='catalog':subagent_package_commands.browse(cli,ui,args)
            else:subagent_package_commands.dispatch(cli,ui,args)
            return True
        if action in {'history','status'}:_history(ui,args);return True
        if action in {'stop','steer'}:
            if not args or action=='steer' and len(args)<2:raise ValueError(USAGE)
            if not getattr(cli,'_session_db',None):raise ValueError('No live conversation owns that run.')
            name='subagent.interrupt' if action=='stop' else 'subagent.steer'
            params={'session_id':cli.session_id,'subagent_id':args[0]}
            if action=='steer':params['text']=' '.join(args[1:])
            ui.show(json.dumps(cli._session_db.call(name,**params)));return True
        if action=='run':
            if len(args)<2:raise ValueError('Usage: /subagent run <name> <assignment>')
            item=store.load(args[0])
            if not item.enabled or item.needs_review:raise ValueError('Review and enable this specialist first.')
            cli._pending_input.put('Use my saved specialist '+item.name+' for this assignment through sci_specialist_run. Assignment: '+
                ' '.join(args[1:])+'\nDeliver the original specialist report. If unavailable, explain the blocker and do not run the assignment yourself.')
            ui.show('Assignment queued for '+item.name+'. No scientific job has been submitted by this command.')
        elif action in {'edit','enable'}:
            if action=='edit' and not args:saved=browse(cli,ui,edit_only=True)
            else:
                if len(args)!=1:raise ValueError(USAGE)
                saved=edit(cli,ui,existing=store.load(args[0]))
            if saved:
                from .specialist_capabilities import enable_dispatch
                enable_dispatch()
        elif action in {'show','disable','delete'}:
            if len(args)!=1:raise ValueError(USAGE)
            item=store.load(args[0])
            if action=='show':ui.show(review_text(item)+f'\nEnabled: {item.enabled}; needs review: {item.needs_review}')
            else:
                ui.choose(action.title()+' '+item.name+'?', [action.title(),'Cancel'])
                if action=='delete':store.delete(item.name,expected_revision=item.revision)
                else:store.save(replace(item,enabled=False),expected_revision=item.revision)
                ui.show(action.title()+' completed. Retained runs are unchanged.')
        elif action=='duplicate':
            if len(args)!=2:raise ValueError(USAGE)
            saved=store.copy_to(store.load(args[0]),store.definition_dir().parent,args[1]);ui.show('Copied '+saved.name+'; review required.')
        elif action=='copy':
            if not args:raise ValueError(USAGE)
            rows=profiles.list_profiles();target=args[1] if len(args)>1 else ui.choose('Destination profile',[r['name'] for r in rows]+['Cancel'])
            home=next((Path(r['path']) for r in rows if r['name']==target),None)
            if home is None:raise ValueError('Unknown destination profile.')
            saved=store.copy_to(store.load(args[0]),home,args[2] if len(args)>2 else None);ui.show('Copied '+saved.name+'; destination review required.')
        elif action=='export':_export(ui,args)
        elif action=='import':_import(ui,args)
        else:ui.show(USAGE)
        return True
    except (Cancelled,KeyboardInterrupt,EOFError):
        ui.show('Subagent action cancelled. Saved definitions are unchanged. Specialist edit drafts remain in this CLI/profile; '
                'package setup may retain files or credentials at the reported private location. No pending assignment started.');return True
    except (ValueError,OSError) as error:ui.show('Specialist action stopped: '+str(error));return True
