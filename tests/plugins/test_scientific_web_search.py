import asyncio
from pathlib import Path

import pytest

from hermes_cli import web_server
import hermes_cli.web_routers.sessions as _rt_sessions


@pytest.mark.parametrize("query", ["ENZYME", "100%"])
def test_chat_name_search_finds_older_titles_with_profile_isolation(tmp_path, monkeypatch, query):
    from hermes_state import SessionDB

    root = tmp_path / ".sci"
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(root))
    for name in ("a", "b"):
        home = root / "profiles" / name
        home.mkdir(parents=True)
        (home / "config.yaml").write_text("{}\n")
        with SessionDB(home / "state.db") as db:
            db.create_session(f"old-{name}", "web")
            db.set_session_title(f"old-{name}", query.title())
            db.end_session(f"old-{name}", "compression")
            db.create_session(f"tip-{name}", "web", parent_session_id=f"old-{name}")
            db.create_session(f"prefix-{name}", "web")
            db.set_session_title(f"prefix-{name}", f"{query.title()} review")
            for index in range(35):
                sid = f"recent-{name}-{index}"
                db.create_session(sid, "web")
                db.set_session_title(sid, f"Other {query} report ({index})")
            db.create_session(f"{query}-id-{name}", "web")
            db.set_session_title(f"{query}-id-{name}", "Unrelated title")
            db.create_session(f"content-only-{name}", "web")
            db.append_messages_batch(f"content-only-{name}", [{"role": "user", "content": query}])
    for name in ("a", "b", "a"):
        top = asyncio.run(_rt_sessions.search_sessions(q=query.lower(), profile=name, scope="titles", limit=2))
        assert top["scope"] == "titles"
        assert [row["id"] for row in top["results"]] == [f"tip-{name}", f"prefix-{name}"]
        result = asyncio.run(_rt_sessions.search_sessions(q=query, profile=name, scope="titles", limit=30))
        assert [row["id"] for row in result["results"][:2]] == [f"tip-{name}", f"prefix-{name}"]
        assert all(row["profile"] == name for row in result["results"])
        assert all(row["id"].startswith(f"recent-{name}-") for row in result["results"][2:])
        assert result["results"][0]["title"] == query.title()
        assert all(type(row[flag]) is bool for row in result["results"] for flag in ("pinned", "archived"))


@pytest.fixture(autouse=True)
def science_home():
    yield
