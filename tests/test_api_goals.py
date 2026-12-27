"""DOMAIN tests (split from tests/test_api.py 2026-12-27, behaviour-preserving)."""
import json
import os
from pathlib import Path
import sys
import time

from fastapi.testclient import TestClient

from app.db import connect, init_db
from app.main import create_app, _source_root_sandbox_environment, _runtime_command
from app.workspace import PROJECT_MAP_DOC_PATHS, load_retrieved_context_chunks, render_retrieved_context

from tests.conftest import make_client, wait_for_run_status, _any_project, _make_runtime_state_db

def test_m10_can_create_goal_vision_and_hierarchical_project_goals(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.get("/api/state", params={"mode": "sideproject"}).json()["projects"][0]

    vision_response = client.post(
        "/api/goals/visions",
        json={"title": "AI/IT smer", "body": "Vybudovať vlastný AI operačný systém."},
    )
    assert vision_response.status_code == 201
    vision = vision_response.json()
    assert vision["title"] == "AI/IT smer"
    assert vision["status"] == "active"

    outcome = client.post(
        f"/api/projects/{project['id']}/goals",
        json={
            "title": "Helm použiteľný každý deň",
            "description": "Osobný AI OS pre build aj plánovanie.",
            "horizon": "outcome",
            "vision_id": vision["id"],
            "target_date": "2026-07-01",
        },
    )
    assert outcome.status_code == 201
    outcome_goal = outcome.json()
    assert outcome_goal["horizon"] == "outcome"
    assert outcome_goal["vision_id"] == vision["id"]
    assert outcome_goal["parent_goal_id"] is None

    weekly = client.post(
        f"/api/projects/{project['id']}/goals",
        json={
            "title": "M10 Goal System MVP",
            "horizon": "week",
            "parent_goal_id": outcome_goal["id"],
            "vision_id": vision["id"],
        },
    )
    assert weekly.status_code == 201
    weekly_goal = weekly.json()
    assert weekly_goal["parent_goal_id"] == outcome_goal["id"]
    assert weekly_goal["horizon"] == "week"

    workspace = client.get(f"/api/projects/{project['id']}/workspace").json()
    goal_titles = [goal["title"] for goal in workspace["goals"]]
    assert goal_titles == ["Helm použiteľný každý deň", "M10 Goal System MVP"]
    assert workspace["goals"][0]["vision_title"] == "AI/IT smer"
    assert workspace["goals"][1]["parent_goal_title"] == "Helm použiteľný každý deň"


def test_m10_daily_plan_can_link_everyday_item_to_goal(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.get("/api/state", params={"mode": "sideproject"}).json()["projects"][0]
    goal = client.post(
        f"/api/projects/{project['id']}/goals",
        json={"title": "Dokončiť M10a", "horizon": "week"},
    ).json()
    item = client.post(
        "/api/everyday/items",
        json={"title": "Spraviť Daily Focus UI", "bucket": "today", "kind": "task", "project_id": project["id"]},
    ).json()

    plan_response = client.put(
        "/api/daily-plan/2026-06-06",
        json={"focus": "M10 Goal System", "notes": "Najprv goal hierarchy, potom UI."},
    )
    assert plan_response.status_code == 200
    plan = plan_response.json()
    assert plan["date"] == "2026-06-06"
    assert plan["focus"] == "M10 Goal System"

    linked = client.post(
        f"/api/daily-plan/2026-06-06/items",
        json={
            "title": "Daily Focus UI",
            "goal_id": goal["id"],
            "everyday_item_id": item["id"],
            "status": "open",
            "sort_order": 1,
        },
    )
    assert linked.status_code == 201
    row = linked.json()
    assert row["goal_title"] == "Dokončiť M10a"
    assert row["everyday_title"] == "Spraviť Daily Focus UI"

    everyday_update = client.patch(f"/api/everyday/items/{item['id']}", json={"goal_id": goal["id"]})
    assert everyday_update.status_code == 200
    assert everyday_update.json()["goal_id"] == goal["id"]
    assert everyday_update.json()["goal_title"] == "Dokončiť M10a"

    loaded = client.get("/api/daily-plan/2026-06-06")
    assert loaded.status_code == 200
    data = loaded.json()
    assert data["plan"]["focus"] == "M10 Goal System"
    assert data["items"][0]["goal_title"] == "Dokončiť M10a"
    assert data["items"][0]["everyday_title"] == "Spraviť Daily Focus UI"


def test_m10_rejects_goal_parent_from_other_project(tmp_path):
    client, _ = make_client(tmp_path)
    helm = client.get("/api/state", params={"mode": "sideproject"}).json()["projects"][0]
    other = client.post("/api/projects", json={"name": "Škola", "mode_default": "learning"}).json()
    other_goal = client.post(f"/api/projects/{other['id']}/goals", json={"title": "Maturita", "horizon": "outcome"}).json()

    response = client.post(
        f"/api/projects/{helm['id']}/goals",
        json={"title": "Nesprávny child", "horizon": "week", "parent_goal_id": other_goal["id"]},
    )

    assert response.status_code == 400
    assert "parent" in response.json()["detail"].lower()


def test_m10_rejects_blank_titles_and_invalid_daily_plan_date(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.post("/api/projects", json={"name": "M10 regression", "mode_default": "sideproject"}).json()

    assert client.post("/api/goals/visions", json={"title": "   "}).status_code == 422
    assert client.post(f"/api/projects/{project['id']}/goals", json={"title": "   "}).status_code == 422
    assert client.put("/api/daily-plan/2026-99-99", json={"focus": "x", "notes": ""}).status_code == 400


def test_m10_patch_nulls_do_not_return_500(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.post("/api/projects", json={"name": "M10 regression", "mode_default": "sideproject"}).json()
    goal = client.post(f"/api/projects/{project['id']}/goals", json={"title": "Null guard"}).json()
    plan_item = client.post("/api/daily-plan/2026-06-06/items", json={"title": "Plan item", "goal_id": goal["id"]}).json()

    assert client.patch(f"/api/projects/{project['id']}/goals/{goal['id']}", json={"description": None}).status_code in (400, 422)
    assert client.patch(f"/api/daily-plan/items/{plan_item['id']}", json={"title": None}).status_code in (400, 422)


def test_m10_rejects_indirect_goal_parent_cycle(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.post("/api/projects", json={"name": "M10 regression", "mode_default": "sideproject"}).json()
    goal_a = client.post(f"/api/projects/{project['id']}/goals", json={"title": "A"}).json()
    goal_b = client.post(f"/api/projects/{project['id']}/goals", json={"title": "B", "parent_goal_id": goal_a["id"]}).json()

    response = client.patch(f"/api/projects/{project['id']}/goals/{goal_a['id']}", json={"parent_goal_id": goal_b["id"]})
    assert response.status_code == 400


