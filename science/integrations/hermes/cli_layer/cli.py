"""SCI view controls; Hermes continues to own its REPL, sessions and agent execution."""
import shlex
from pathlib import Path
from cli import HermesCLI
from prompt_toolkit.layout import Window,FormattedTextControl,DynamicContainer,HSplit
from plugins.boltzmann.host import get_home,profile_name_for_home
from plugins.boltzmann import profiles
from . import views


class ScientistCLI(HermesCLI):
    def __init__(self,*,view='main',seed='',**kwargs):
        self._sci_view=view;self._sci_input=None;self._sci_seed=seed
        self._side_view=None;self._side_controller=None;self._side_surface=False;self._poll_dock=None
        super().__init__(**kwargs)

    def run(self):
        try:return super().run()
        finally:
            self._sci_save_view()
            if self._poll_dock is not None:self._poll_dock.close()
            controller=getattr(self,'_side_controller',None)
            if controller is not None:controller.shutdown()

    def _maybe_offer_first_run_setup(self):
        from plugins.boltzmann.auth import available
        if not available():self._console_print('Connect Boltzmann with /boltzmann_login, or use /model to configure a provider.')

    def _command_available(self,slash_command):
        if slash_command.lstrip('/').partition(' ')[0].casefold()=='history':return False
        return super()._command_available(slash_command)

    def _print_account_limits(self):
        if self._agent_or_self('provider')=='boltzmann_models':
            from .usage_view import print_account
            return print_account(self)
        return super()._print_account_limits()

    def _get_extra_tui_widgets(self):
        name=profile_name_for_home(get_home())
        label='main' if name in {None,'default'} else name
        from .poll_dock import PollDock
        if self._poll_dock is None:self._poll_dock=PollDock(self)
        self._poll_dock.start()
        return [*super()._get_extra_tui_widgets(),self._poll_dock.widget,Window(FormattedTextControl(
            lambda:f'[{label}]  '+('side' if getattr(self,'_side_surface',False) else self._sci_view)+' conversation  ·  Ctrl+/ or F6: switch side view'),height=1)]

    def _register_extra_tui_keybindings(self,kb,*,input_area):
        super()._register_extra_tui_keybindings(kb,input_area=input_area)
        self._sci_input=input_area
        from .environment_wizard import bind_cancellation
        bind_cancellation(self,kb)
        if not getattr(self,"_sci_seed","") and not input_area.text:
            input_area.text=views.read().get("draft_"+self._sci_view,"")
        if getattr(self,'_side_surface',False):
            from .side_view import bind_keys
            bind_keys(self,kb)
            return
        from prompt_toolkit.filters import Condition
        @kb.add('c-q',filter=Condition(lambda:bool(self._side_view and self._side_view.visible)),eager=True)
        def close_side(event):
            if self._side_controller:self._side_controller.close()
        @kb.add('c-_',eager=True)
        @kb.add('f6',eager=True)
        def toggle(event):
            if getattr(self,'_clarify_state',None) or getattr(self,'_sci_wizard_open',False):return
            if self._sci_toggle_side('') is False and not event.app.is_done:event.app.exit()

    def _sci_save_view(self):
        sid=getattr(self,'session_id',None)
        if sid:views.save_view(self._sci_view,sid,self._sci_input.text if self._sci_input else '')

    def _sci_leave_view(self,home,kind,session=None,seed=''):
        self._sci_save_view();views.request(home,kind,session,seed)
        # Supported gateway detach mode leaves a running turn with its gateway owner.
        self._detach_on_exit=True
        return False

    def _sci_activate(self,args):
        if getattr(self,'_agent_running',False) or getattr(getattr(self,'_side_controller',None),'running',False):
            self._console_print('Finish or cancel this turn before switching profiles.')
            return True
        rows=profiles.list_profiles()
        name=args.strip(' "')
        if not name:
            name=self._modal_choice('Activate profile','Select a native SCI prototype profile.',
                [(r['name'],r['name']+(' (active)' if r['active'] else ''),r['path']) for r in rows]+[('cancel','Cancel','Keep current profile')])
        if not name or name=='cancel':return True
        if name=='default':name='main'
        selected=next((r for r in rows if r['name']==name),None)
        if selected is None:self._console_print('Unknown profile. Use /profiles_list.');return True
        home=Path(selected['path'])
        if home==get_home():return True
        import sqlite3
        try:session=views.latest(home)
        except (views.HistoryNotReady,sqlite3.DatabaseError,OSError,ValueError) as error:
            self._console_print(f'Could not restore {name} history: {error}. Current profile unchanged. Retry /activate "{name}" after initialization; persistent schema problems need native session repair in that profile.')
            return True
        return self._sci_leave_view(home,'main',session)

    def _sci_toggle_side(self,args,*,images=()):
        from .side_session import toggle
        if self._app and self._side_view:
            self._app.transcript_interceptor=self._side_view.capture_parent
        return toggle(self,args,images=images)

    def _chat_run_agent(self,*args,**kwargs):
        if not self._side_surface:return super()._chat_run_agent(*args,**kwargs)
        from hermes_cli.cli_transcript_routing import output_scope
        sink=self._side_owner._side_controller.emit
        # Native chat starts a plain thread. Bind its renderer to this conversation;
        # otherwise streamed side text is mistaken for a pending parent paint.
        with output_scope(sink):
            result=super()._chat_run_agent(*args,**kwargs)
            import logging
            logging.getLogger(__name__).info('Side agent thread settled: session=%s streamed_chars=%s',self.session_id,len(self._streamed_text_this_turn))
            return result

    def _emit_stream_line(self,line):
        if self._side_surface:
            self._side_owner._side_controller.emit(line)
            return
        return super()._emit_stream_line(line)

    def _chat_print_response_panel(self,turn,response):
        if not self._side_surface:return super()._chat_print_response_panel(turn,response)
        from hermes_cli.cli_transcript_routing import output_scope
        with output_scope(self._side_owner._side_controller.emit):
            return super()._chat_print_response_panel(turn,response)

    def _build_tui_layout_children(self,**widgets):
        children=super()._build_tui_layout_children(**widgets)
        if self._side_surface:return children
        from .side_view import SideView
        self._side_view=SideView(self,HSplit(children),widgets['input_area'])
        return [DynamicContainer(lambda:self._side_view.container if self._side_view.visible else self._side_view.footer)]

    def _tui_build_application(self,layout,kb,style):
        from prompt_toolkit.filters import Condition
        app=super()._tui_build_application(layout,kb,style)
        side_mouse=Condition(lambda:bool(self._side_view and self._side_view.visible))
        app.mouse_support=app.mouse_support | side_mouse
        # Renderer captures the filter during Application construction.
        app.renderer.mouse_support=app.renderer.mouse_support | side_mouse
        return app

    def _tui_handle_enter(self,event):
        if not self._side_surface and self._side_view and self._side_view.visible:
            return self._side_view.surface._tui_handle_enter(event)
        return super()._tui_handle_enter(event)

    def _tui_enter_inline_command(self,event,text,has_images):
        if self._sci_specialist_control(event,text,has_images):return True
        return super()._tui_enter_inline_command(event,text,has_images)

    def _sci_specialist_control(self,event,text,has_images):
        parts=text.strip().split(maxsplit=2)
        if not has_images and len(parts)>=2 and parts[0].lower()=='/subagent' and parts[1].lower() in {'status','history','stop','steer'}:
            if getattr(self,'_side_surface',False):
                from hermes_cli.cli_transcript_routing import output_scope
                with output_scope(self._side_owner._side_controller.emit):self.process_command(text)
            else:self.process_command(text)
            event.app.current_buffer.reset(append_to_history=True);event.app.invalidate()
            return True
        return False

    def _tui_submit_buffer(self,event,buf):
        if self._side_surface:
            owner=self._side_owner;controller=owner._side_controller
            text=buf.text.strip()
            # The side has its own native session/child ownership. Sending its
            # controls to main cannot authorize that session's live children.
            if self._sci_specialist_control(event,text,bool(self._attached_images)):return
            if text or self._attached_images:
                if text.lower() in {'/btw','/side'}:controller.select(False)
                elif text and text.split(maxsplit=1)[0].lower()=='/export-chat':
                    from .chat_export import export_chat
                    export_chat(self,text);buf.reset(append_to_history=True)
                elif text.startswith(('/', '!')):controller.emit('Switch to main with Ctrl+/ for management commands.')
                elif controller.submit(text):buf.reset(append_to_history=True)
            return
        parts=buf.text.strip().split(maxsplit=1)
        if parts and parts[0].lower() in {'/btw','/side'}:
            text=buf.text.strip();buf.reset(append_to_history=True)
            self._sci_toggle_side(parts[1] if len(parts)>1 else '',images=list(self._attached_images))
            return
        return super()._tui_submit_buffer(event,buf)

    def _sci_login(self,args):
        if args.strip():self._console_print('Usage: /boltzmann_login. Enter the key in the masked field.');return True
        from .wizards import Wizard,Cancelled
        from plugins.boltzmann.onboarding import verify_and_save,login_message
        try:
            key=Wizard(self).secret('BOLTZMANN_API_KEY','Boltzmann API key · https://app.boltzmann.co/home')
            result=verify_and_save(token=key)
            from rich.panel import Panel
            self._console_print(Panel(login_message(result),title='Boltzmann account' if result.authenticated else 'Boltzmann login failed',border_style='green' if result.authenticated else 'red'))
        except Cancelled:self._console_print('Boltzmann login cancelled. Saved credentials unchanged.')
        return True

    def _list_recent_sessions(self,limit=10):
        return views.human_sessions(super()._list_recent_sessions(limit=max(limit*3,30)))[:limit]

    def process_command(self,command,*,redispatch=False):
        parts=command.strip().split(maxsplit=1);name=parts[0].lower();args=parts[1] if len(parts)>1 else ''
        if name=='/model':
            from .provider_removal import dispatch
            if dispatch(self,args):return True
        handlers={'/activate':self._sci_activate,'/btw':self._sci_toggle_side,'/side':self._sci_toggle_side,
            **{name:self._sci_login for name in ('/boltzmann_login','/add_boltz','/add_boltzmann')}}
        if name in {'/add_tool','/add_mcp'}:
            from .service_add import queue_request
            queue_request(self,args,'tool' if name=='/add_tool' else 'MCP server')
            return True
        if name=='/export-chat':
            from .chat_export import export_chat
            export_chat(self,command)
            return True
        if name=='/add_skill':
            from .skill_add import run_add_skill
            run_add_skill(self,command)
            return True
        if name=='/login':return super().process_command('/model',redispatch=redispatch)
        if name=='/capabilities':
            from plugins.boltzmann.services import capability_overview
            agent=getattr(self,'agent',None)
            self._console_print(capability_overview(args,conversation_tools=getattr(agent,'valid_tool_names',None)))
            return True
        if name in {'/subagents','/subagent'}:
            from .specialist_commands import dispatch
            return dispatch(self,command)
        from .wizards import profile_wizard,specialist_wizard
        wizards={'/create_profile':lambda:profile_wizard(self,args),'/update_profile':lambda:profile_wizard(self,args,True),
            '/create_subagent':lambda:specialist_wizard(self,args),'/update_subagent':lambda:specialist_wizard(self,args,True)}
        if name in wizards:
            self._sci_wizard_open=True
            try:return wizards[name]()
            finally:self._sci_wizard_open=False
        if name=='/history':
            self._console_print('Use /resume to open the complete saved conversation.');return True
        if name in handlers:return handlers[name](args)
        return super().process_command(command,redispatch=redispatch)
