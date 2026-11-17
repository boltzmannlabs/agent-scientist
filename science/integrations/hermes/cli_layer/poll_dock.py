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
        self.widget=ConditionalContainer(Window(FormattedTextControl(self.fragments),wrap_lines=False),
                                         filter=Condition(lambda:bool(self.rows or self.error)))

    def refresh(self):
        store=getattr(self.cli,'_session_db',None)
        session=getattr(self.cli,'session_id',None)
        if store is None or not session:return
        try:
            result=store.call('plugin.boltzmann.polls.get',session_id=session)
            self.rows=result['rows']
            self.error=''
        except (OSError,RuntimeError,ValueError) as error:
            # Status display failure must never interrupt, retry or resubmit a job.
            self.error='Boltzmann progress unavailable; the running operation is unchanged.'
            self.rows=[]

    def fragments(self):
        if self._thread is None:self.start()
        def clean(value):return ''.join(c for c in str(value) if c.isprintable())[:180]
        result=[('class:status',self.error)] if self.error else []
        for row in self.rows[:2]:
            result.append(('class:status','Boltzmann · '+clean(row['title'])+'\n'))
            for update in row.get('recent_updates',[])[-5:]:result.append(('',clean(update)+'\n'))
        return result

    def start(self):
        if self._thread is not None:return
        def run():
            while not self._stop.wait(1):
                self.refresh()
                app=getattr(self.cli,'_app',None)
                if app is not None:app.invalidate()
        from agent.memory_provider import spawn_context_thread
        self._thread=spawn_context_thread(run,name='science-poll-view',daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()
        # Closing the viewer leaves the gateway-owned foreground operation alone.
