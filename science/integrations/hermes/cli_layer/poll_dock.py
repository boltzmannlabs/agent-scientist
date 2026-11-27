"""Read-only foreground polling view; gateway retains tool/session ownership."""
import threading
from prompt_toolkit.layout import Window, FormattedTextControl, ConditionalContainer
from prompt_toolkit.filters import Condition


class PollDock:
    def __init__(self, cli):
        self.cli=cli
        self.rows=[]
        self.error=''
        self._stop=threading.Event()
        self._thread=None
        self.widget=ConditionalContainer(Window(FormattedTextControl(self.fragments),wrap_lines=False,style='class:subagent-dock'),
                                         filter=Condition(lambda:bool(self.rows or self.error)))

    def refresh(self):
        store=getattr(self.cli,'_session_db',None)
        session=getattr(self.cli,'session_id',None)
        previous=(self.rows,self.error)
        if store is None or not session:
            self.rows=[];self.error=''
            return previous!=(self.rows,self.error)
        try:
            result=store.call('plugin.boltzmann.polls.get',session_id=session)
            self.rows=result['rows']
            self.error=''
        except (OSError,RuntimeError,ValueError):
            # Status display failure must never interrupt, retry or resubmit a job.
            self.error=('Boltzmann progress unavailable; the running operation is unchanged.'
                        if self.rows or self.error else '')
            self.rows=[]
        return previous!=(self.rows,self.error)

    def fragments(self):
        if self._thread is None:self.start()
        from hermes_cli.cli_subagent_monitor import _clip
        from .job_dock import dock_lines
        app=getattr(self.cli,'_app',None)
        if app is not None:
            size=app.output.get_size()
        else:
            import shutil
            size=shutil.get_terminal_size((80,24))
        columns=getattr(size,'columns',80)
        rows=getattr(size,'rows',getattr(size,'lines',24))
        lines=[self.error] if self.error else dock_lines(self.rows,rows=rows)
        # Preserve SCI's dock clipping, then its outer leading cell.
        return [('class:subagent-dock.heading' if index==0 else '',
                 ' '+_clip(' '+''.join(c for c in line if c.isprintable()),max(0,columns-2))+'\n')
                for index,line in enumerate(lines)]

    def start(self):
        if self._thread is not None:return
        def run():
            while not self._stop.wait(1):
                changed=self.refresh()
                app=getattr(self.cli,'_app',None)
                if changed and app is not None:app.invalidate()
        from agent.memory_provider import spawn_context_thread
        self._thread=spawn_context_thread(run,name='science-poll-view',daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()
        # Closing the viewer leaves the gateway-owned foreground operation alone.
