"""Interactive side discussions are native gateway sessions inside one CLI application."""
from copy import deepcopy
import json
import threading
import time
import uuid
import logging
from . import views
from hermes_cli.cli_transcript_routing import output_scope

BOUNDARY=('This is an independent side discussion. Earlier messages are reference context only. '
          'Do not continue the parent task or inherit its action approvals. The parent may still be running. '
          'Use only this discussion’s requests and the owning profile’s normal permissions.')
logger=logging.getLogger(__name__)


def label(cli):
    controller=getattr(cli,'_side_controller',None)
    if not controller:return 'Side discussion · Ctrl+/ or F6: return to main'
    return f'Side · {controller.outcome} · Ctrl+/ or F6: switch · Ctrl+Q: close view'


def snapshot_payload(db,parent_id,child_id):
    """Copy only a completed model prefix; never import an unfinished tool exchange."""
    row=db.export_session(parent_id)
    if not row:raise ValueError('The parent conversation is not saved yet.')
    messages=deepcopy(row.get('messages') or [])
    while messages and (messages[-1].get('role')!='assistant' or messages[-1].get('tool_calls')):
        messages.pop()
    for message in messages:
        message.pop('id',None);message.pop('session_id',None)
    model_config=row.get('model_config') or {}
    if isinstance(model_config,str):model_config=json.loads(model_config)
    model_config={**model_config,'_side_from':parent_id,'_branched_from':parent_id}
    # An import must never revive the parent's execution/admission identity.
    for key in list(model_config):
        if key.startswith('_local_') or key in {'_usage_anchor','api_key','credential_pool','refresh_token','access_token'}:model_config.pop(key)
    return {**{key:row.get(key) for key in ('model','system_prompt','cwd','profile_name')},'source':'cli',
            'id':child_id,'title':'Side discussion','parent_session_id':parent_id,
            'model_config':model_config,'messages':messages,'started_at':time.time()}


def snapshot_rpc(params,*,session_id,**kwargs):
    from gateway.run_api import _ACTIVE_RUNNER
    from gateway.session_authorities import active_authority
    authority=active_authority(_ACTIVE_RUNNER)
    child=params.get('child_id','')
    if not isinstance(child,str) or not child.startswith('side-') or len(child)!=37:
        raise ValueError('Invalid side conversation identity.')
    if authority is None:raise ValueError('Gateway session owner unavailable.')
    return snapshot_payload(authority.db,session_id,child)


class SideController:
    def __init__(self,cli):
        self.cli=cli;self.active=True;self.running=False;self.outcome='ready';self.worker=None
        self.ui=cli._side_view.surface
        self.ui._app=cli._app
        self.owner=cli.session_id;self.sid=None;self.first=True;self._opened=False

    def emit(self,text):
        view=self.cli._side_view
        if view: view.append(str(text))

    def _open(self):
        from hermes_cli.gateway_session_store import GatewaySessionStore
        parent=self.cli._session_db
        old=getattr(self,'connection',None)
        if old is not None:old.close()
        self.connection=parent.connection.fork_viewer()
        store=GatewaySessionStore(connection=self.connection)
        saved=views.read()
        candidates=[sid for sid in reversed(saved.get('side_sessions',[])) if saved.get('side_owners',{}).get(sid)==self.owner]
        self.sid=next((sid for sid in candidates if store.get_session(sid)),None)
        resumed=self.sid is not None
        if not resumed:
            self.sid='side-'+uuid.uuid4().hex
            payload=parent.call('plugin.boltzmann.side.snapshot',session_id=self.owner,child_id=self.sid)
            receipt=parent.call('session.mutate',session_id=self.sid,request_id=uuid.uuid4().hex,
                expected_revision=0,operation='import',payload={'sessions':[payload]})
            if receipt.get('errors') or receipt.get('result',{}).get('errors'):
                raise ValueError('Side snapshot could not be saved; no model request was sent.')
            views.save_view('side',self.sid,owner=self.owner)
        store._adopt(store.attach(self.sid))
        self.ui._session_db=store;self.ui.session_id=self.sid
        self.ui._resumed=True;self.ui.agent=None;self.ui.conversation_history=[]
        views.save_view('side',self.sid,owner=self.owner)
        if resumed:
            self.first=False
            messages,_=store.get_resume_conversations(self.sid)
            self.ui.conversation_history=[message for message in messages if message.get('role')!='session_meta']
            # Repaint retained human messages without executing any stored activity.
            for message in self.ui.conversation_history:
                if message.get('role') in {'user','assistant'} and isinstance(message.get('content'),str):
                    self.emit(('You: ' if message['role']=='user' else 'Sci: ')+message['content'])
        # Rebuild only this new conversation, never the live parent.
        if not self.ui._init_agent():raise ValueError('Side model setup failed. Main is unchanged.')
        self._opened=True

    def submit(self,text,images=()):
        if self.running:self.emit('The side turn is still running. This message was not sent.');return False
        attached=[*self.ui._attached_images,*images]
        self.ui._attached_images.clear()
        self.running=True;self.outcome='working'
        def run():
            try:
                with output_scope(self.emit):
                    if not self._opened:self._open()
                    if not self._opened:raise ValueError('Side setup is incomplete. Review the saved side branch before retrying; no main request was sent.')
                    message=BOUNDARY+'\n\n'+text if self.first else text
                    self.first=False
                    response=self.ui.chat(message,images=attached)
                    logger.info('Side turn rendered: session=%s response_chars=%s',self.sid,len(response or ''))
                self.outcome='ready'
            except Exception as exc:
                if not self._opened:
                    connection=getattr(self,'connection',None)
                    if connection is not None:connection.close()
                self.outcome='failed';self.emit(f'Side request stopped: {exc}. No automatic retry. Main is unchanged.')
            finally:
                self.running=False
                if self.cli._app:self.cli._app.invalidate()
        from agent.memory_provider import spawn_context_thread
        self.worker=spawn_context_thread(target=run,name='sci-side-view',daemon=True);self.worker.start()
        return True

    def select(self,visible):
        self.active=visible;self.cli._side_view.select(visible)

    def close(self):
        if self.running and self.ui.agent:self.ui.agent.interrupt()
        self.select(False)

    def shutdown(self):
        self.close()
        dock=getattr(getattr(self,'ui',None),'_poll_dock',None)
        if dock is not None:dock.close()
        connection=getattr(self,'connection',None)
        if connection is not None:connection.close()


def toggle(cli,question='',images=()):
    if not getattr(cli,'_side_view',None):
        cli._console_print('Side view is available in the interactive CLI.');return True
    if not getattr(cli,'_session_db',None):
        cli._ensure_gateway_session()
    controller=getattr(cli,'_side_controller',None)
    if controller is None or controller.owner!=cli.session_id:
        if controller is not None:controller.shutdown()
        controller=cli._side_controller=SideController(cli)
    controller.select(True if question or images else not cli._side_view.visible)
    if question:
        if controller.submit(question,images=images) and images:cli._attached_images.clear()
    elif images:
        controller.ui._attached_images.extend(images)
        cli._attached_images.clear()
    return True
