"""Foreground progress stays with its profile/session without re-executing work."""
import threading
from types import SimpleNamespace
from plugins.boltzmann import polling_display
from plugins.boltzmann.host import profile_scope


def test_native_rpc_observes_bounded_polls_only_in_owning_profile_and_session(science_home):
    from science_layer.rpc import register
    from gateway.session_context import scoped_current_session_id
    hooks={}
    register(SimpleNamespace(register_rpc=lambda name,fn:hooks.setdefault(name,fn)))
    entered=threading.Event();release=threading.Event();calls=[]
    @polling_display.rolling_polls
    def fetch(collection,doc):
        calls.append((collection,doc))
        for number in range(9):polling_display.report_progress('Update '+str(number))
        entered.set();assert release.wait(10)
        return {'status':'completed'}
    def work():
        with profile_scope(science_home),scoped_current_session_id('owner'):
            fetch('fixture','job-1')
    worker=threading.Thread(target=work);worker.start()
    try:
        assert entered.wait(5)
        rpc=hooks['polls.get']
        rows=rpc({},session_id='owner')['rows']
        assert rows[0]['recent_updates']==['Update '+str(n) for n in range(4,9)]
        assert rpc({},session_id='other')['rows']==[]
        other=science_home/'profiles/b';other.mkdir(parents=True)
        with profile_scope(other):assert rpc({},session_id='owner')['rows']==[]
        assert rpc({},session_id='owner')['rows'][0]['job_id']=='job-1'
        assert calls==[('fixture','job-1')]
    finally:release.set();worker.join(5)
    assert not worker.is_alive() and rpc({},session_id='owner')['rows']==[]


def test_dock_reads_native_store_without_printing_or_retrying_tool(science_home):
    from science_layer.poll_dock import PollDock
    calls=[]
    def call(method,**kwargs):
        calls.append((method,kwargs));return {'rows':[{'title':'fixture','recent_updates':['Waiting','Complete']}]}
    cli=SimpleNamespace(session_id='owner',_session_db=SimpleNamespace(call=call),_app=None)
    dock=PollDock(cli)
    try:
        dock.refresh()
        assert dock.rows[0]['title']=='fixture'
        text=''.join(text for _,text in dock.fragments())
        assert 'Waiting' in text and 'Complete' in text
        assert calls==[('plugin.boltzmann.polls.get',{'session_id':'owner'})]
        def failed(*args,**kwargs):raise RuntimeError('connection closed')
        cli._session_db.call=failed;dock.refresh()
        assert dock.error and not dock.rows
    finally:dock.close()
