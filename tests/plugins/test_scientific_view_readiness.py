"""Profile activation waits for the native owner to finish read-only history setup."""
import sqlite3
import threading
from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope
from science_layer import views


def history_without_index(home):
    from hermes_state import SessionDB
    db=SessionDB(db_path=home/'state.db');db.create_session('retained-target','cli')
    db.append_message('retained-target','user','Retain this existing conversation')
    db.close()
    with sqlite3.connect(home/'state.db') as owner:owner.execute('DROP INDEX idx_messages_session')


def test_readiness_retry_uses_a_reader_and_preserves_the_target_history(science_home,monkeypatch):
    from hermes_state import SessionDB
    target=profiles.create('target');history_without_index(target)
    missing=threading.Event();result={};readers=[]
    original_init=SessionDB.__init__;original_list=SessionDB.list_sessions_rich
    def read_init(self,*args,**kwargs):
        readers.append(kwargs.get('read_only'));return original_init(self,*args,**kwargs)
    def read_list(self,*args,**kwargs):
        try:return original_list(self,*args,**kwargs)
        except sqlite3.OperationalError:
            missing.set();raise
    monkeypatch.setattr(SessionDB,'__init__',read_init)
    monkeypatch.setattr(SessionDB,'list_sessions_rich',read_list)
    def lookup():
        try:result['session']=views.latest(target)
        except Exception as error:result['error']=error
    worker=threading.Thread(target=lookup);worker.start()
    try:
        assert missing.wait(5),'The real native query must observe the incomplete index.'
        with sqlite3.connect(target/'state.db') as owner:
            owner.execute('CREATE INDEX idx_messages_session ON messages(session_id,timestamp)')
        worker.join(timeout=5);assert not worker.is_alive()
        assert result=={'session':'retained-target'}
        assert readers==[True],'Activation must not initialize a writable database or repeatedly reopen it.'
        with profile_scope(target):
            db=SessionDB(db_path=target/'state.db',read_only=True)
            try:assert db.get_messages('retained-target')[0]['content']=='Retain this existing conversation'
            finally:db.close()
    finally:worker.join(timeout=5)


def test_unready_history_keeps_the_current_profile_and_never_repairs_or_discards_data(science_home):
    from science_layer.cli import ScientistCLI
    target=profiles.create('unready');history_without_index(target)
    original=(science_home/'config.yaml').read_bytes();messages=[]
    cli=ScientistCLI.__new__(ScientistCLI);cli._console_print=messages.append
    assert cli._sci_activate('unready') is True
    assert messages and 'history' in messages[-1].lower() and '/activate' in messages[-1]
    assert not (science_home/'sci-next-view.json').exists()
    assert (science_home/'config.yaml').read_bytes()==original
    with sqlite3.connect('file:'+str(target/'state.db')+'?mode=ro',uri=True) as reader:
        assert reader.execute("SELECT 1 FROM sqlite_master WHERE name='idx_messages_session'").fetchone() is None
        assert reader.execute("SELECT content FROM messages WHERE session_id='retained-target'").fetchone()[0]=='Retain this existing conversation'
