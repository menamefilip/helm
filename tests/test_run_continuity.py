"""Run continuity (roadmap P2.2): the runtime input carries the prior chat,
bounded, so a follow-up run does not re-explain earlier decisions."""
from tests.conftest import make_client


def test_followup_run_input_includes_bounded_chat_transcript(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project = state["projects"][0]
    chat = client.post(
        f"/api/projects/{project['id']}/chats",
        json={"title": "continuity", "mode": "sideproject"},
    ).json()

    client.post(
        f"/api/chats/{chat['id']}/messages",
        json={"content": "Skontroluj modul app/workspace.py", "role": "user"},
    )
    client.post(
        f"/api/chats/{chat['id']}/messages",
        json={"content": "Pridaj tam helper render_chat_history", "role": "assistant"},
    )
    run = client.post(
        f"/api/chats/{chat['id']}/runs",
        json={"prompt": "a teraz to otestuj a spusti suite"},
    ).json()

    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "## Recent chat transcript" in input_md
    assert "render_chat_history" in input_md  # prior user turn carried over
    assert "Skontroluj modul app/workspace.py" in input_md
    # the current prompt must appear only under Prompt:, not duplicated in transcript
    transcript = input_md.split("## Recent chat transcript")[1].split("Prompt:")[0]
    assert "a teraz to otestuj" not in transcript
    assert "a teraz to otestuj" in input_md


def test_transcript_is_dropped_from_xs_tier(tmp_path):
    """XS (300 tok) is too small to spend on transcript; tier stays free of it."""
    from tests.conftest import make_client

    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project = state["projects"][0]
    chat = client.post(
        f"/api/projects/{project['id']}/chats",
        json={"title": "xs", "mode": "sideproject"},
    ).json()
    client.post(f"/api/chats/{chat['id']}/messages", json={"content": "some earlier turn"})
    run = client.post(
        f"/api/chats/{chat['id']}/runs",
        json={"prompt": "hi", "context_tier": "XS"},
    ).json()
    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "Context tier: XS" in input_md
    assert "## Recent chat transcript" not in input_md


def test_first_turn_has_no_transcript_section(tmp_path):
    from tests.conftest import make_client

    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat = client.get("/api/state").json()["projects"][0]["chats"][0]
    run = client.post(
        f"/api/chats/{chat['id']}/runs", json={"prompt": "prvy turn"}
    ).json()
    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "prvy turn" in input_md
    assert "## Recent chat transcript" not in input_md
