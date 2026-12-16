"""SCI view controls; Hermes continues to own its REPL, sessions and agent execution."""
import os
import shlex
from pathlib import Path
from threading import RLock
from cli import HermesCLI
from prompt_toolkit.layout import Window,FormattedTextControl,DynamicContainer
from hermes_cli.cli_footer_split import FooterSplit
from plugins.boltzmann.host import get_home,profile_name_for_home
from plugins.boltzmann import profiles
from . import views
from .presentation import PresentationMixin
from .pickers import PickerMixin


class ScientistCLI(PickerMixin, PresentationMixin, HermesCLI):
    _show_empty_resume_notice = False
    _sci_boltzmann_ready = None

    def _sci_model_setup(self, *, refresh=False):
        """Describe setup for the current route. Redraws never reread credentials."""
        from plugins.boltzmann.model_endpoints import PROVIDER_NAMES
        provider = getattr(self, 'requested_provider', None) or getattr(self, 'provider', None)
        if provider == 'unconfigured':
            return ('No model selected', 'Choose a connected model with /model, or sign in with /login or /boltzmann_login.')
        if provider in PROVIDER_NAMES:
            if refresh or self._sci_boltzmann_ready is None:
                from plugins.boltzmann.auth import available
                self._sci_boltzmann_ready = available()
            if not self._sci_boltzmann_ready:
                return ('Boltzmann sign-in required',
                        'Run /boltzmann_login in this profile, or use /model to select a connected provider such as OpenAI Codex.')
        return None

    def _ensure_runtime_credentials(self):
        if setup := self._sci_model_setup(refresh=True):
            self._console_print(f'{setup[0]}. {setup[1]}')
            return False
        return super()._ensure_runtime_credentials()

    def _stage_and_swap_model(self, result, old_model):
        with self._sci_model_switch_lock:
            self._sci_model_switch_from = old_model
            try:
                switched = super()._stage_and_swap_model(result, old_model)
            finally:
                self._sci_model_switch_from = None
            if switched:
                self._sci_boltzmann_ready = None
                self._invalidate(min_interval=0.0)
            return switched

    def _defer_model_switch(self, model, commit):
        if getattr(self, '_side_surface', False):
            return False
        with self._sci_model_switch_lock:
            if not getattr(self, '_agent_running', False):
                self._sci_pending_model_switch = None
                return False
            self._sci_pending_model_switch = commit
            self._console_print(
                f'Model queued: {model}. It applies after the current turn ends. '
                'Press Ctrl+C and choose Cancel task to stop waiting.'
            )
            return True

    def _tui_after_turn(self):
        super()._tui_after_turn()
        with self._sci_model_switch_lock:
            commit, self._sci_pending_model_switch = self._sci_pending_model_switch, None
            if commit is not None and not self._should_exit:
                try:
                    commit()
                except Exception as error:
                    self._console_print(f'Could not finish the queued model switch. {error}')
        self._app.invalidate()

    def _reset_stream_state(self) -> None:
        super()._reset_stream_state()
        self._sci_in_fence = False

    def _emit_stream_line(self, printed_line: str) -> None:
        from .chafa_images import extract_response_image_paths, is_standalone_media_line, strip_ansi

        plain = strip_ansi(printed_line)
        if plain.lstrip().startswith("```"):
            self._sci_in_fence = not getattr(self, "_sci_in_fence", False)
            super()._emit_stream_line(printed_line)
            return
        if getattr(self, "_sci_in_fence", False):
            super()._emit_stream_line(printed_line)
            return
        printed_set = getattr(self, "_sci_inline_images_printed", None)
        if printed_set is None:
            printed_set = set()
            self._sci_inline_images_printed = printed_set
        paths = [p for p in extract_response_image_paths(plain) if p not in printed_set]
        if not paths:
            super()._emit_stream_line(printed_line)
            return
        if not is_standalone_media_line(plain):
            super()._emit_stream_line(printed_line)
        from hermes_cli.cli_inline_images import print_inline_images
        for path in paths:
            printed_set.add(path)
            print_inline_images(self, [path])

    def _chat_print_response_panel(self, turn, response):
        already_streamed = bool(getattr(self, "_stream_box_opened", False))
        if response and not already_streamed and not (turn.result and turn.result.get("response_previewed", False)):
            from .chafa_images import split_response_image_segments

            segments = split_response_image_segments(response)
            if any(kind == "image" for kind, _ in segments):
                from cli import ChatConsole, _cprint, _maybe_remap_for_light_mode, _render_final_assistant_content
                from hermes_cli.cli_inline_images import print_inline_images
                from hermes_cli.cli_modern_layout import answer_label, closing_separator
                try:
                    from hermes_cli.skin_engine import get_active_skin
                    _resp_text = _maybe_remap_for_light_mode(get_active_skin().get_color("banner_text", "#FFF8DC"))
                except Exception:
                    _resp_text = _maybe_remap_for_light_mode("#FFF8DC")
                mode = ("raw" if turn.result and turn.result.get("failure_reason") == "gateway_connection"
                        else self.final_response_markdown)
                printed_set = getattr(self, "_sci_inline_images_printed", None)
                if printed_set is None:
                    printed_set = set()
                    self._sci_inline_images_printed = printed_set
                _cprint(answer_label())
                console = ChatConsole()
                for kind, payload in segments:
                    if kind == "text":
                        console.print(_render_final_assistant_content(payload, mode=mode),
                                      style=_resp_text, soft_wrap=True)
                    else:
                        if payload not in printed_set:
                            printed_set.add(payload)
                            print_inline_images(self, [payload])
                _cprint(closing_separator(True))
                return
        return super()._chat_print_response_panel(turn, response)

    def chat(self, *args, **kwargs):
        self._sci_inline_images_printed = set()
        self._sci_in_fence = False
        response = super().chat(*args, **kwargs)
        if response:
            from .chafa_images import extract_response_image_paths
            already = getattr(self, "_sci_inline_images_printed", set())
            remaining = [p for p in extract_response_image_paths(response) if p not in already]
            if remaining:
                from hermes_cli.cli_inline_images import print_inline_images
                print_inline_images(self, remaining)
        return response

    def __init__(self,*,view='main',seed='',transition_id=None,managed=False,**kwargs):
        self._sci_view=view;self._sci_input=None;self._sci_seed=seed
        self._sci_transition_id=transition_id
        self._sci_managed=managed
        self._sci_model_switch_lock = RLock()
        self._sci_pending_model_switch = None
        self._side_view=None;self._side_controller=None;self._side_deck=None;self._side_surface=False;self._poll_dock=None
        super().__init__(**kwargs)

    def run(self):
        if self._is_session_yolo_active():self._sci_yolo_notice()
        from .omics_starter import startup_notice
        if notice:=startup_notice(get_home()):self._console_print(notice)
        try:return super().run()
        finally:
            if getattr(self, '_gateway_session_open', False):
                self._sci_save_view()
            if self._poll_dock is not None:self._poll_dock.close()
            if self._side_deck is not None:
                self._side_deck.close_all()

    def _recover_active_session_refusal(self, message):
        from hermes_cli.active_sessions import SESSION_NOT_OWNED
        from .session_handoff import offer_startup_resume

        return (self._resumed and getattr(message, 'reason', None) == SESSION_NOT_OWNED
                and offer_startup_resume(self.session_id, home=get_home()))

    def _ensure_gateway_session(self):
        from hermes_cli.gateway_session_store import GatewaySessionStore

        store = getattr(self, '_session_db', None)
        if isinstance(store, GatewaySessionStore):
            store.startup_create_timeout = 120  # Startup can contend with profile initialization.
        super()._ensure_gateway_session()
        lease = getattr(self, '_active_session_lease', None)
        if lease is not None and not lease.released and lease.session_id != self.session_id:
            from hermes_cli.active_sessions import transfer_active_session
            from hermes_cli.gateway_client import GatewayClientError

            if not transfer_active_session(lease, session_id=self.session_id,
                                           metadata={'live_session_id': str(self.session_id)}):
                raise GatewayClientError('Could not claim the opened conversation. Retry /resume.')

    def _tui_handle_ctrl_c(self,event):
        from .task_controls import show
        if show(self,event):return
        return super()._tui_handle_ctrl_c(event)

    def _tui_handle_ctrl_z(self, event):
        if not getattr(self, '_sci_managed', False):
            return super()._tui_handle_ctrl_z(event)

        from .background_chats import request

        # The native key parser already recognizes enhanced terminal encodings.
        # Only the viewer may suspend itself. This worker keeps its live chat.
        try:
            request('detach', pid=os.getpid(), viewer_id=getattr(self, '_background_viewer', None),
                    suspend=True)
        except (OSError, RuntimeError, ValueError) as error:
            self._console_print(f'Could not detach the terminal. {error}')

    def _submit_slash_confirm_response(self,value):
        if (getattr(self,'_slash_confirm_state',None) or {}).get('_sci_task_exit'):
            from .task_controls import finish
            return finish(self,value)
        return super()._submit_slash_confirm_response(value)

    def _sci_yolo_notice(self):
        self._console_print('YOLO experiment policy: supported input/data defaults wait 120 seconds; partial checks retain warnings. Provider changes and user-required approvals need an explicit answer without a timeout. Cancelled, skipped and undelivered questions never authorize defaults.')

    def _toggle_yolo(self):
        result=super()._toggle_yolo()
        if self._is_session_yolo_active():self._sci_yolo_notice()
        return result

    def _maybe_offer_first_run_setup(self):
        if setup := self._sci_model_setup():
            self._console_print(f'{setup[0]}. {setup[1]}')
        elif self.requested_provider in (None, '', 'auto') and not self.model:
            self._console_print('Use /login to sign in, or /model to choose a connected provider.')

    def _tui_init_run_state(self):
        super()._tui_init_run_state()
        from .cli_input_queue import PendingInputQueue
        queued=self._pending_input
        self._pending_input=PendingInputQueue()
        with queued.mutex:
            for item in queued.queue:self._pending_input.put(item)

    def _mutate_pending_input(self,mutate):
        from .cli_input_queue import PendingInputQueue
        if isinstance(self._pending_input,PendingInputQueue):return self._pending_input.mutate(mutate)
        return super()._mutate_pending_input(mutate)

    def _cmd_queue(self,command):
        from .cli_queue_picker import open_queue
        if len(command.split(maxsplit=1))==1 and open_queue(self):return
        return super()._cmd_queue(command)

    def _queue_gateway_call(self, verb, index, *args):
        return super()._queue_gateway_call('remove_queued' if verb == 'cancel' else verb, index, *args)

    def _refresh_queue_dock(self):
        monitor = getattr(self, '_subagent_monitor', None)
        if monitor is not None:
            from hermes_cli.cli_session_dock import queued_prompts

            monitor.queued = queued_prompts(self)
            monitor.poll_soon()
        self._invalidate(min_interval=0)

    def _queue_confirmation(self, message):
        self._refresh_queue_dock()

    def _command_available(self,slash_command):
        if slash_command.lstrip('/').partition(' ')[0].casefold() in {'history','btw'}:return False
        if slash_command.lstrip('/').partition(' ')[0].casefold()=='boltzmann_logout':
            from .boltzmann_logout import has_local_login_state
            return has_local_login_state()
        return super()._command_available(slash_command)

    def _print_account_limits(self):
        if self._agent_or_self('provider')=='boltzmann_models':
            from .usage_view import print_account
            return print_account(self)
        return super()._print_account_limits()

    def _get_extra_tui_widgets(self):
        native_widgets=super()._get_extra_tui_widgets()
        monitor=getattr(self,'_subagent_monitor',None)
        if monitor is not None:monitor.queue_expanded=False
        if self._side_surface:return native_widgets
        from .poll_dock import PollDock
        if self._poll_dock is None:self._poll_dock=PollDock(self)
        self._poll_dock.start()
        return [*native_widgets,self._poll_dock.widget]

    def _register_extra_tui_keybindings(self,kb,*,input_area):
        super()._register_extra_tui_keybindings(kb,input_area=input_area)
        self._sci_input=input_area
        from .environment_wizard import bind_cancellation
        bind_cancellation(self,kb)
        from .pickers import bind_keys as bind_picker_keys
        bind_picker_keys(self,kb)
        from .transcript_viewer import bind_transcript_keys
        bind_transcript_keys(self,kb)
        from prompt_toolkit.filters import Condition
        from hermes_cli.cli_subagent_monitor import modal_prompt_active
        from .cli_queue_picker import open_queue
        for keys in (('f9',),('escape','q')):
            kb.add(*keys,filter=Condition(lambda:not modal_prompt_active(self) and not getattr(self,'_sci_wizard_open',False)))(
                lambda event:open_queue(self._side_view.surface if self._side_view and self._side_view.visible else self))
        if getattr(self,'_side_surface',False):
            from .side_view import bind_keys
            bind_keys(self,kb)
            return
        if not getattr(self,"_sci_seed","") and not input_area.text:
            state = views.read()
            input_area.text = (state.get('drafts', {}).get(self.session_id, '') if self._resumed
                               else state.get('draft_' + self._sci_view, ''))
        from prompt_toolkit.filters import Condition
        @kb.add('c-c',filter=Condition(lambda:bool(self._side_view and self._side_view.visible)),eager=True)
        def copy_or_close_side(event):
            from .side_view import copy_or_close
            copy_or_close(self)

        @kb.add('c-_',eager=True)
        @kb.add('f6',eager=True)
        def toggle_side(event):
            if getattr(self,'_clarify_state',None) or getattr(self,'_sci_wizard_open',False):
                return
            from .side_session import toggle
            toggle(self)

    def _sci_save_view(self):
        sid=getattr(self,'session_id',None)
        if sid:views.save_view(self._sci_view,sid,self._sci_input.text if self._sci_input else '')

    def _sci_leave_view(self,home,kind,session=None,seed='',*,move=None):
        try:
            self._sci_save_view()
        except (OSError, ValueError) as error:
            self._console_print(f'Could not save the current conversation view. {error}')
            return True
        if not getattr(self,'_sci_managed',False) and getattr(self,'_sci_transition_id',None):
            env_home=os.environ.get('HERMES_HOME')
            if env_home and Path(env_home).resolve()!=Path(get_home()).resolve():
                # This session inherited another profile's context (an older gateway still
                # serving a previous generation): its switch file would land where no
                # launcher waits, and the terminal would close without anything reopening.
                self._console_print('This session runs under a different profile than the one that opened '
                                    'it, so switching here would close the terminal without reopening. '
                                    'Exit sci and reopen it, then run /activate again.')
                return True
        if getattr(self,'_sci_managed',False):
            from .background_chats import request
            try:
                request('navigate', pid=os.getpid(), viewer_id=getattr(self,'_background_viewer',None),
                        transition=views.transition(home,kind,session,seed,move=move))
            except (OSError,RuntimeError,ValueError) as error:
                self._console_print(f'Could not switch conversations. {error}')
            return True
        views.request(home,kind,session,seed,transition_id=getattr(self,'_sci_transition_id',None))
        # Supported gateway detach mode leaves a running turn with its gateway owner.
        self._detach_on_exit=True
        return False

    def _sci_activate(self,args):
        from .resume_picker import require_ready
        from .skill_add import Cancelled, WizardUI
        from .skill_add_status import WizardInputTimeout

        try:
            require_ready(self)
        except ValueError as error:
            self._console_print(str(error))
            return True
        ui = WizardUI(self, numbered_choices=False, panel_agent_name='Sci Agent')
        rows=profiles.list_profiles()
        name=args.strip(' "')
        if not name:
            choices={}
            for row in rows:
                label='main' if row['name'] in {'main','default'} else row['name']
                choices[label+(' — currently active' if row['active'] else '')]=row['name']
            if not any(row['name']=='omics' for row in rows):choices['omics — set up coordinator']='omics'
            try:
                name=choices[ui.choose('Choose a profile',[*choices,'Cancel'])]
                require_ready(self)
            except (Cancelled,KeyboardInterrupt,EOFError):
                self._console_print('Activation cancelled. Current profile unchanged.')
                return True
            except (ValueError, WizardInputTimeout) as error:
                self._console_print(str(error))
                return True
        if not name or name=='cancel':return True
        if name=='default':name='main'
        if name=='omics':
            from .omics_starter import ensure_omics
            try:
                ensure_omics(ui)
                require_ready(self)
            except Cancelled:
                return True
            except (ValueError, WizardInputTimeout) as error:
                self._console_print(str(error))
                return True
            rows=profiles.list_profiles()
        selected=next((r for r in rows if r['name']==name),None)
        if selected is None:self._console_print('Unknown profile. Use /profile_list.');return True
        home=Path(selected['path'])
        if name=='main':
            self._console_print('Returning to main in a fresh conversation. Saved chats remain available through /resume.')
            return self._sci_leave_view(home,'main')
        if home==get_home():
            self._console_print(f'Already in {name}.')
            return True
        import sqlite3
        try:session=views.latest(home)
        except (views.HistoryNotReady,sqlite3.DatabaseError,OSError,ValueError) as error:
            self._console_print(f'Could not restore {name} history: {error}. Current profile unchanged. Retry /activate "{name}" after initialization; persistent schema problems need native session repair in that profile.')
            return True
        if session:
            return self._sci_switch_chat(home,session)
        try:
            require_ready(self)
        except ValueError as error:
            self._console_print(str(error))
            return True
        return self._sci_leave_view(home,'main')

    def new_session(self, *args, **kwargs):
        previous = self.session_id
        result = super().new_session(*args, **kwargs)
        if self.session_id != previous and self._side_deck is not None:
            app = self._app
            if app is not None and app.is_running:
                app.loop.call_soon_threadsafe(self._side_deck.close_all)
        return result

    def _build_tui_layout_children(self,**widgets):
        children=super()._build_tui_layout_children(**widgets)
        if self._side_surface:return children
        from .side_session import TerminalSides
        footer = FooterSplit(children)
        self._side_deck = TerminalSides(self, footer, widgets['input_area'])
        return [DynamicContainer(lambda: self._side_view.container
                                 if self._side_view and self._side_view.visible else footer)]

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
        if text and text.split(None, 1)[0].lower() == '/queue' and not has_images:
            self._cmd_queue(text)
            event.app.current_buffer.reset(append_to_history=True)
            event.app.invalidate()
            return True
        if self._sci_specialist_control(event,text,has_images):return True
        return super()._tui_enter_inline_command(event,text,has_images)

    def _sci_specialist_control(self,event,text,has_images):
        parts=text.strip().split(maxsplit=2)
        if not has_images and len(parts)>=2 and parts[0].lower()=='/subagent' and parts[1].lower() in {'status','history','stop','steer'}:
            if self._side_surface or not getattr(self, '_agent_running', False):
                # Idle browsing can wait for a modal: use the native command
                # worker, leaving this UI loop free to receive its answer.
                return False
            from .specialist_controls import dispatch_busy
            dispatch_busy(self, text)
            event.app.current_buffer.reset(append_to_history=True);event.app.invalidate()
            return True
        return False

    def _tui_submit_buffer(self,event,buf):
        from .side_session import command
        text = buf.text.strip()
        parts = text.split(maxsplit=1)
        name = parts[0].lower() if parts else ''
        if name == '/update':
            import json as _json
            from pathlib import Path as _Path
            from hermes_constants import get_hermes_home
            if not (_Path.home()/'.sci'/'.sci-install').is_file():
                self._console_print('`sci update` updates a managed ~/.sci installation; this session is not one.')
                buf.reset(append_to_history=True)
                return True
            from pathlib import Path as _Path2
            if (_Path2.home()/'.sci'/'runtime'/'checkout.json').exists():
                self._console_print('This installation runs a development checkout: update it with git pull in the checkout; sci update does not apply.')
                buf.reset(append_to_history=True);return True
            home=str(get_hermes_home())
            (_Path(home)/'sci-update-request.json').write_text(_json.dumps(
                {'home':home,'view':'main','update':True}),encoding='utf-8')
            self._console_print('Updating from source. Agent Scientist will close now and relaunch when the update finishes.')
            try:self._app.exit()
            except Exception:pass
            buf.reset(append_to_history=True)
            return True
        if name in {'/side', '/sides', '/btw'}:
            owner = self._side_owner if self._side_surface else self
            args = parts[1] if len(parts) > 1 else ''
            if name == '/btw':
                show = self._parent_side_controller.emit if self._side_surface else self._console_print
                show('Use /side to open a temporary side conversation.')
            elif name == '/side':
                command(owner, name, args, images=tuple(self._attached_images))
                self._attached_images.clear()
            else:
                command(owner, name)
            buf.reset(append_to_history=True)
            return
        if self._side_surface:
            controller = self._parent_side_controller
            if name == '/queue' and len(parts) == 1:
                self._cmd_queue(text)
                buf.reset(append_to_history=True)
            elif name == '/steer':
                controller.steer(parts[1] if len(parts) == 2 else '')
                buf.reset(append_to_history=True)
            elif name == '/rename':
                buf.reset(append_to_history=True)
                if len(parts) == 2:
                    self._handle_rename_command(text)
                else:
                    from agent.memory_provider import spawn_context_thread
                    from hermes_cli.cli_transcript_routing import output_scope

                    def rename():
                        with output_scope(controller.emit):
                            self._handle_rename_command(text)
                    spawn_context_thread(rename, name='sci-side-rename').start()
            elif text.startswith(('/', '!')):
                controller.emit('Switch to main with Ctrl+/ for management commands.')
            elif (text or self._attached_images) and controller.submit(text):
                buf.reset(append_to_history=True)
            return
        return super()._tui_submit_buffer(event,buf)

    def _sci_boltzmann_status(self,args):
        from .boltzmann_status import run
        run(self,'/boltzmann_status'+(' '+args if args else ''))
        return True

    def _sci_login(self,args):
        from .boltzmann_login import run
        return run(self,args)

    def _handle_rename_command(self, command):
        side = getattr(self, '_parent_side_controller', None)
        show = side.emit if side is not None else self._console_print
        parts = command.split(maxsplit=1)
        title = parts[1].strip() if len(parts) == 2 else ''
        if not title:
            app = getattr(self, '_app', None)
            if getattr(self, '_agent_running', False) or not getattr(app, 'is_running', False):
                show('Usage: /rename <name>')
                return

            from .skill_add import Cancelled, WizardUI
            from .skill_add_status import WizardInputTimeout

            try:
                title = WizardUI(self, panel_agent_name='Sci Agent').ask(
                    'New conversation name (Cancel to keep the current name):',
                )
            except (Cancelled, KeyboardInterrupt, EOFError, WizardInputTimeout):
                title = 'Cancel'
            if title.casefold() == 'cancel':
                show('Rename cancelled. Conversation unchanged.')
                return

        if len(title) >= 2 and title[0] == title[-1] and title[0] in ('"', "'"):
            title = title[1:-1].strip()
        if not title:
            show('Enter a non-empty conversation name.')
            return
        if side is not None:
            side.rename(title)
        else:
            self._cmd_title('/title ' + title)

    def _handle_resume_command(self,command):
        from .resume_picker import choose,require_ready
        try:
            require_ready(self)
            if len(command.split(maxsplit=1))==1:
                target=choose(self)
                if target is None:return
                command='/resume '+target
            require_ready(self)
        except ValueError as error:
            self._console_print(str(error));return
        return super()._handle_resume_command(command)

    def _sci_prepare_resume(self, session, home):
        from .session_handoff import prepare_resume
        from .resume_picker import require_ready
        from .skill_add import WizardUI

        try:
            require_ready(self)
            # The classic SCI handoff uses the inline question card.
            if not prepare_resume(session, WizardUI(self, panel_agent_name='Sci Agent'), home=home):
                return False
            require_ready(self)
        except ValueError as error:
            self._console_print(str(error))
            return False
        return True

    def _resume_target_override(self, target_id):
        if (target_id == self.session_id or not getattr(self, '_sci_transition_id', None)
                or not getattr(getattr(self, '_app', None), 'is_running', False)):
            return None
        return self._sci_switch_chat(get_home(),target_id)

    def _sci_switch_chat(self, home, target_id):
        if getattr(self,'_sci_managed',False):
            from .background_chat_launch import review_target
            from .resume_picker import require_ready
            from .skill_add import Cancelled, WizardUI
            try:
                require_ready(self)
                move=review_target(target_id,home,WizardUI(self,panel_agent_name='Sci Agent'))
                require_ready(self)
            except Cancelled:
                self._console_print('Move cancelled. The current conversation is still open.')
                return True
            except (OSError,RuntimeError,ValueError) as error:
                self._console_print(f'Could not switch conversations. {error}')
                return True
            return self._sci_leave_view(home,'main',target_id,move=move)
        if not self._sci_prepare_resume(target_id,home):
            return True
        return self._sci_leave_view(home,'main',target_id)

    def _handle_sessions_command(self,command):
        parts=command.split(maxsplit=1)
        if len(parts)==1 or parts[1].casefold() in {'list','ls','browse'}:
            return self._handle_resume_command('/resume')
        return super()._handle_sessions_command(command)

    def _list_recent_sessions(self,limit=10):
        if not self._session_db:
            return []
        try:
            return views.conversation_rows(
                self._session_db, '', limit, sources=('cli',), exclude_session_id=self.session_id,
            )
        except Exception:
            return []

    def process_command(self,command,*,redispatch=False):
        parts=command.strip().split(maxsplit=1);name=parts[0].lower();args=parts[1] if len(parts)>1 else ''
        if name=='/new':return self._cmd_new(command)
        if name=='/clear':return self._cmd_clear(command)
        if name=='/model':
            from .provider_removal import dispatch
            if dispatch(self,args):return True
        if name=='/deactivate':
            if args.strip():self._console_print('Usage: /deactivate');return True
            return self._sci_activate('main')
        if name == '/update':
            import json as _json
            from pathlib import Path as _Path
            from hermes_constants import get_hermes_home
            if not (_Path.home()/'.sci'/'.sci-install').is_file():
                self._console_print('`sci update` updates a managed ~/.sci installation; this session is not one.')
                return True
            from pathlib import Path as _Path2
            if (_Path2.home()/'.sci'/'runtime'/'checkout.json').exists():
                self._console_print('This installation runs a development checkout: update it with git pull in the checkout; sci update does not apply.')
                return True
            home=str(get_hermes_home())
            (_Path(home)/'sci-update-request.json').write_text(_json.dumps(
                {'home':home,'view':'main','update':True}),encoding='utf-8')
            print('Updating from source. Agent Scientist will close now and relaunch when the update finishes.')
            self._detach_on_exit=True
            return False
        if name in {'/side', '/sides'}:
            from .side_session import command as side_command
            return side_command(self, name, args)
        if name == '/btw':
            self._console_print('Use /side to open a temporary side conversation.')
            return True
        handlers={'/activate':self._sci_activate,
            '/boltzmann_status':self._sci_boltzmann_status,
            '/boltzmann_login':self._sci_login}
        if name in {'/add_tool','/add_mcp'}:
            from .service_add import queue_request
            queue_request(self,args,'tool' if name=='/add_tool' else 'MCP server')
            return True
        if name=='/explain_video':
            from .explain_video import run
            run(self, command)
            return True
        if name=='/research_depth':
            from .research_depth import run
            run(self, command)
            return True
        if name=='/curriculum':
            from .curriculum import run
            run(self, command)
            return True
        if name=='/export-chat':
            from .chat_export import export_chat
            export_chat(self,command)
            return True
        if name=='/add_skill':
            from .skill_add import run_add_skill
            run_add_skill(self,command)
            return True
        if name=='/login':
            from .model_login import open_model_setup
            open_model_setup(self)
            return True
        if name in {'/profile_list','/boltzmann_tools','/capabilities'}:
            from .inventory_commands import dispatch
            previous=getattr(self,'_sci_wizard_open',False);self._sci_wizard_open=True
            try:
                result=dispatch(self,command)
                return False if getattr(self,'_detach_on_exit',False) else result
            finally:self._sci_wizard_open=previous
        if name in {'/subagents','/subagent','/create_subagent','/update_subagent'}:
            from .specialist_commands import dispatch
            previous=getattr(self,'_sci_wizard_open',False);self._sci_wizard_open=True
            try:
                result=dispatch(self,command)
                return False if getattr(self,'_detach_on_exit',False) else result
            finally:self._sci_wizard_open=previous
        if name in {'/create_profile','/update_profile'}:
            from .profile_wizard import profile_wizard
            previous=getattr(self,'_sci_wizard_open',False);self._sci_wizard_open=True
            try:return profile_wizard(self,args,update=name=='/update_profile')
            finally:self._sci_wizard_open=previous
        if name=='/history':
            self._console_print('Use /resume to open the complete saved conversation.');return True
        if name in handlers:return handlers[name](args)
        return super().process_command(command,redispatch=redispatch)
