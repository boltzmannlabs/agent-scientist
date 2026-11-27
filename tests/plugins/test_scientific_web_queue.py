"""Queue edits/deletions stay durable and cannot touch claimed turns or other profiles."""

from pathlib import Path
import threading

import pytest

from hermes_state import SessionDB
from tui_gateway import server
from tui_gateway.transport import bind_transport, _current_transport


class Peer:
    def __init__(self):
        self.frames = []

    def write(self, frame):
        self.frames.append(frame)
        return True


@pytest.fixture
def queues(tmp_path, monkeypatch):
    root = tmp_path / '.sci'
    root.mkdir()
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setenv('HERMES_HOME', str(root))
    monkeypatch.setattr(server, '_hermes_home', root)
    monkeypatch.setattr(server, '_sessions', {})
    peer = Peer()
    token = bind_transport(peer)
    databases = {}
    for name in ('a', 'b'):
        home = root / 'profiles' / name
        home.mkdir(parents=True)
        (home / 'config.yaml').write_text('{}')
        db = databases[name] = SessionDB(home / 'state.db')
        key = 'chat-' + name
        db.create_session(key, 'web')
        db.append_message(key, 'user', content='Running request')
        session = server._sessions[key] = {
            'session_key': key, 'profile_home': str(home), 'source': 'web',
            'transport': peer, 'history_lock': threading.RLock(), 'running': True,
            'history': [{'role': 'user', 'content': 'Running request'}],
            'inflight_turn': {'user': 'Running request'},
        }
        for text in ('first-' + name, 'second-' + name):
            envelope = server._enqueue_prompt(session, text, peer)
            row_id = db.append_message(key, 'user', content=text)
            envelope['_submit_user_row'] = {'_row_id': row_id, 'content': text}

    def rpc(profile, **params):
        return server.handle_request({'id': 'queue', 'method': 'prompt.queue',
            'params': {'session_id': 'chat-' + profile, 'profile': profile, **params}})

    yield rpc, databases
    _current_transport.reset(token)
    for db in databases.values():
        db.close()


def test_edit_delete_are_durable_and_profile_scoped(queues):
    rpc, databases = queues
    first = rpc('a')['result']['items'][0]
    other = rpc('b')['result']['items']
    before_history = list(server._sessions['chat-a']['history'])
    edited = rpc('a', action='edit', item_id=first['id'], expected_text=first['text'], text='Updated follow-up')
    assert edited['result']['items'][0]['text'] == 'Updated follow-up'
    assert rpc('b')['result']['items'] == other
    assert rpc('a')['result']['items'][0]['id'] == first['id']
    assert 'Updated follow-up' in [m['content'] for m in databases['a'].get_messages('chat-a')]
    stale = rpc('a', action='delete', item_id=first['id'], expected_text=first['text'])
    assert stale['error']['code'] == 4090
    deleted = rpc('a', action='delete', item_id=first['id'], expected_text='Updated follow-up')
    assert [item['text'] for item in deleted['result']['items']] == ['second-a']
    assert 'Updated follow-up' not in [m['content'] for m in databases['a'].get_messages('chat-a')]
    assert any(m['content'] == 'Updated follow-up' and not m['active']
               for m in databases['a'].get_messages('chat-a', include_inactive=True))
    assert server._sessions['chat-a']['running']
    assert server._sessions['chat-a']['history'] == before_history
    assert rpc('b')['result']['items'] == other


def test_claimed_turn_foreign_profile_and_failed_storage_cannot_be_changed(queues, monkeypatch):
    rpc, databases = queues
    first = rpc('a')['result']['items'][0]
    foreign = server.handle_request({'id': 'foreign', 'method': 'prompt.queue',
        'params': {'session_id': 'chat-a', 'profile': 'b'}})
    assert foreign['error']['code'] == 4001
    monkeypatch.setattr(SessionDB, 'set_user_message_content', lambda *args: (_ for _ in ()).throw(OSError('disk full')))
    failed = rpc('a', action='edit', item_id=first['id'], expected_text=first['text'], text='Not saved')
    assert failed['error']['code'] == 5000
    assert rpc('a')['result']['items'][0] == first
    assert first['text'] in [m['content'] for m in databases['a'].get_messages('chat-a')]
    # Claim via the actual drain. Its execution body is controlled: no model or jobs run.
    seen = []
    monkeypatch.setattr(server, '_run_prompt_submit', lambda rid, sid, session, text, **kwargs: seen.append(text))
    session = server._sessions['chat-a']
    session['running'] = False
    assert server._drain_queued_prompt('drain', 'chat-a', session)
    refused = rpc('a', action='delete', item_id=first['id'], expected_text=first['text'])
    assert refused['error']['code'] == 4090
    assert seen == [first['text']]
    assert rpc('a')['result']['items'][0]['text'] == 'second-a'


@pytest.fixture(autouse=True)
def science_home():
    yield
