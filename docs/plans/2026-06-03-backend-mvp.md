# Helm Backend MVP Plan

> **For Hermes:** Implement this plan task-by-task with strict TDD.

**Goal:** Build the first local FastAPI/SQLite backend for Helm.

**Architecture:** FastAPI serves a small JSON API. SQLite stores projects, chats, messages, runs, and run events. Hermes integration is a placeholder adapter for now; no external actions or real Hermes tool execution yet.

**Tech Stack:** Python, FastAPI, SQLite stdlib, pytest, TestClient.

---

## Task 1: Project skeleton and health API

- Create `app/main.py`, `app/db.py`, `app/schemas.py`.
- Test `GET /health` returns `{"status":"ok"}`.

## Task 2: SQLite schema and seed state

- Create tables: `projects`, `chats`, `messages`, `runs`, `run_events`.
- Seed default projects: ESP32 Pentest, Škola / Tutor AI, Helm, OSINT Lab.
- Test `/api/state` returns projects and modes.

## Task 3: Chat message API

- `GET /api/chats/{chat_id}/messages`
- `POST /api/chats/{chat_id}/messages`
- Test creating a user message persists it.

## Task 4: Run/event API

- `POST /api/chats/{chat_id}/runs`
- `GET /api/runs/{run_id}/events`
- Test initial run creates safe placeholder events.

## Task 5: Tutor boundary classifier

- Add `app/tutor_policy.py`.
- Classify school requests: safe / ask_first / explicit_done_by_bob_required.
- Test finished-schoolwork requests are not auto-done.
