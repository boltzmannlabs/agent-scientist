"""The native read-only CLI facade observes explicit refresh epochs in its own profile."""
from types import SimpleNamespace
from hermes_state import SessionDB
from hermes_cli.gateway_session_store import GatewaySessionStore
from plugins.boltzmann.host import profile_scope
from agent.prompt_refresh import requested_epoch


def test_native_refresh_reader_follows_explicit_requests_and_profile_boundaries(science_home):
    homes=[science_home,science_home/'profiles/b']
    stores=[];writers=[]
    try:
        for home in homes:
            home.mkdir(parents=True,exist_ok=True)
            with profile_scope(home):
                db=SessionDB(db_path=home/'state.db');writers.append(db)
                db.create_session('fixture','cli')
                stores.append(GatewaySessionStore(connection=SimpleNamespace(final=False)))
                assert requested_epoch(SimpleNamespace(_session_db=stores[-1],session_id='fixture'))==0
        epoch=writers[0].request_prompt_refresh('fixture')
        for index in (0,1,0):
            with profile_scope(homes[index]):
                agent=SimpleNamespace(_session_db=stores[index],session_id='fixture')
                assert requested_epoch(agent)==(epoch if index==0 else 0)
                assert stores[index]._db().read_only
        # Reading does not acknowledge or modify the operator's request.
        assert writers[0].prompt_refresh_epoch('fixture')==epoch
    finally:
        for store in stores:store.close_reader()
        for db in writers:db.close()
