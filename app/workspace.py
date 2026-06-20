from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import re
from typing import Iterable

READABLE_ARTIFACTS = {"input.md", "run-contract.md", "plan.md", "output.md", "review.md", "events.jsonl"}
WRITABLE_ARTIFACTS = {"input.md", "run-contract.md", "plan.md", "output.md", "review.md"}
SAFE_ARTIFACTS = READABLE_ARTIFACTS
DEFAULT_RUNTIME_CONTRACT_PATHS = [
    Path("/home/filip/ObsidianVault/Agents/Bob/SOUL.md"),
    Path("/home/filip/ObsidianVault/Agent-Shared/session-health-and-handoff.md"),
    Path("/home/filip/ObsidianVault/Agent-Shared/AGENTS.md"),
]

POLICY_FILES = {
    "system/identity.md": "# Helm Identity\n\nHelm je osobné riadiace centrum. Bob je agent, ktorý v ňom pracuje.\n",
    "system/policies/external-actions.md": "# External Actions Policy\n\n- Pred externou akciou sa vždy opýtaj.\n- Lokálne čítanie, testy a bezpečné úpravy v schválenom scope sú povolené.\n",
    "system/policies/communication.md": "# Communication Policy\n\n- Komunikuj stručne po slovensky.\n- Buď priamy, vecný a ne-pleasing.\n",
    "system/policies/adaptive-router.md": "# Adaptive Router\n\n- 0–4: SOLO.\n- 5–7: SOLO+CRITIC.\n- 8–10: TEAM.\n- MODE používaj len pri technických alebo väčších úlohách.\n",
    "system/policies/dox-lite.md": "# DOX-lite for Helm Changes\n\n- Pred Helm zmenou nájdi najbližší owning contract alebo index (`AGENTS.md`, policy, stage contract).\n- Edituj najmenší owning dokument; neduplikuj globálne pravidlá.\n- Runtime/UX zmeny musia mať test alebo smoke verifikáciu a krátky audit event.\n- Po väčšom milestone aktualizuj kompaktný context/handoff namiesto ukladania chat histórie.\n",
    "system/policies/ui-architecture.md": "# Helm UI Architecture Policy\n\n- Center workspace panel contains the user-facing text chat plus Quest/Map/Chat workspace views. Do not duplicate the text chat inside Agent Console.\n- Right Agent Console is for agent observability: current run state, runtime/tool activity, context packet, thinking/events, artifacts, verification and debugging details.\n- Basic Agent Console should be minimal but still about tools/context/run status. Minimal does not mean blank, and it does not mean adding a second chat input/output area.\n- Expert Agent Console may expose deeper event feeds, artifacts, context packet details and diagnostics.\n- When Filip asks to simplify Agent Console, preserve this separation unless he explicitly asks to redesign the whole Helm layout.\n",
    "system/policies/environment-routing.md": "# Environment Routing Policy\n\n- Helm Live is the stable user-facing environment; keep it usable for Filip while development continues.\n- Any task that modifies Helm/Bob code, runtime behavior, policies, or UI source belongs in the local git workspace first: `/home/filip/bob-workspace`.\n- Do not edit live Obsidian shared UI files directly unless explicitly doing a live emergency patch; sync tracked sources back afterward.\n- Runtime dispatch must send the rendered `input.md` bundle to the agent process, not only the raw user prompt.\n- Default Helm runtime should use the isolated Hermes profile/alias that is proven for Helm work (`helmdev -z`) unless `HELM_RUNTIME_COMMAND` overrides it.\n- External sends, publishing, real accounts, or user-data deletion still require Filip approval even when the runtime runs through Helm Live.\n",
    "system/policies/run-contract.md": "# Run Contract Policy\n\nPred väčším Helm taskom vytvor a používaj `run-contract.md` ako pracovnú zmluvu runu. Musí obsahovať Goal, Non-goals, Scope, Verification, Stop Conditions a Next Milestone Link. Runtime sa neriadi iba chatom; run-contract je editovateľný artifact a zdroj pravdy pre plánovanie.\n",
    "system/policies/milestone-context-reset.md": "# Milestone Context Reset Policy\n\nPo každom väčšom Helm milestone obnov kompaktný kontext pred ďalším milestone: `docs/HELM_CONTEXT.md`, `docs/FILE_INDEX.md`, `docs/API_INDEX.md`, roadmap/brief, verification status a after-snapshot. Nevstupuj do ďalšieho milestone so zastaranými indexmi.\n",
    "system/policies/autonomy-lanes.md": "# Autonomy Lanes Policy\n\nGreen lane: lokálne čítanie, testy, snapshoty, localhost smoke a bezpečné úpravy v schválenom scope bez otázky. Yellow lane: väčšie lokálne zmeny, dev DB migrácie, runtime pravidlá a mazanie mock/test dát konať s jasným audit/reportom. Red lane: externé odoslanie, publikovanie, reálne účty/služby, finančné/školské/oficiálne výstupy, mazanie user dát a zmeny identity/user-profile vždy vyžadujú Filipov approval.\n",
    "system/policies/knowledge-routing.md": "# Knowledge Routing Policy\n\nMemory ukladaj iba pre stabilné fakty o Filipovi/prostredí. Skills ukladajú opakovateľné workflowy. Policy docs ukladajú pravidlá správania systému. Handoff ukladá aktuálny stav práce. Project docs ukladajú projektový kontext. Nepchaj do memory dočasný stav, PR/issue/commit čísla ani dokončené task logy.\n",
    "system/failure-patterns.md": "# Failure Patterns Log\n\nTrvalý log opakovaných alebo vážnych zlyhaní Boba/Helmu. Nepoužívaj na bežné task logy.\n\n## Template\n\n### Pattern\n- Čo zlyhalo:\n- Trigger:\n- Dopad:\n- Fix:\n- Enforced in: skill / policy / test / UI gate\n\n## Active Patterns\n\n- Canary miss: ak odpoveď nezačne `Filip,`, refreshni handoff a zváž novú session. Enforced in `session-health-and-handoff.md`.\n- Unsupported state claim: netvrď stav súborov/testov bez tool evidence. Enforced by tool-use rules and Helm verification policy.\n",
    "system/stages/daily-plan.md": "# Stage Contract: Daily Plan\n\n## Rules\n- Nepýtaj sa na stav tela ani energiu pri denných check-inoch.\n- Prepoj deň s týždennými a výsledkovými cieľmi.\n\n## Outputs\n- plan.md\n- next-actions.md\n",
    "system/stages/project-build.md": "# Stage Contract: Project Build\n\n## Rules\n- Najprv zisti stav projektu.\n- Pri kóde dodrž TDD, ak nejde o throwaway mockup.\n- Externé akcie vyžadujú potvrdenie.\n\n## Outputs\n- plan.md\n- output.md\n- review.md\n",
    "system/stages/code-review.md": "# Stage Contract: Code Review\n\n## Rules\n- Skontroluj bezpečnosť, regresie, testy a jednoduchosť.\n- Píš konkrétne findings s cestami k súborom.\n\n## Outputs\n- review.md\n",
    "system/stages/weekly-review.md": "# Stage Contract: Weekly Review\n\n## Rules\n- Porovnaj týždeň s výsledkovými cieľmi.\n- Navrhni len pár ostrých priorít.\n\n## Outputs\n- weekly-review.md\n- next-week-plan.md\n",
}

DOMAIN_CONTEXTS = {
    "school": "# School Context\n\nŠkolské a learning projekty bez samostatného Tutor policy gate.\n",
    "ai-it": "# AI/IT Context\n\nTechnické učenie, projekty, experimenty a build workflowy.\n",
    "sport": "# Sport Context\n\nVodný slalom, tréning, regenerácia a strečing.\n",
    "life": "# Life Context\n\nDenný systém, ciele, plánovanie a osobná administratíva.\n",
}


def bootstrap_workspace(root: str | Path) -> Path:
    root = Path(root).expanduser()
    for rel, content in POLICY_FILES.items():
        ensure_file(root / rel, content)
    for domain, content in DOMAIN_CONTEXTS.items():
        base = root / "domains" / domain
        ensure_file(base / "CONTEXT.md", content)
        (base / "active").mkdir(parents=True, exist_ok=True)
        (base / "outputs").mkdir(parents=True, exist_ok=True)
    (root / "runs").mkdir(parents=True, exist_ok=True)
    return root


def ensure_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(content, encoding="utf-8")


def workspace_tree(root: str | Path) -> list[dict[str, str]]:
    root = bootstrap_workspace(root)
    items: list[dict[str, str]] = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        items.append({"path": rel, "type": "dir" if path.is_dir() else "file"})
    return items


def create_project_workspace(root: str | Path, slug: str, name: str, mode: str) -> Path:
    root = bootstrap_workspace(root)
    domain = {
        "learning": "school",
        "work": "ai-it",
        "sideproject": "ai-it",
    }.get(mode, "ai-it")
    project_dir = root / "domains" / domain / "active" / slug
    project_dir.mkdir(parents=True, exist_ok=True)
    ensure_file(
        project_dir / "CONTEXT.md",
        f"# {name}\n\nMode: {mode}\n\nTento workspace bol vytvorený z Helmu.\n",
    )
    ensure_file(project_dir / "README.md", f"# {name}\n\nAktívny pracovný priečinok pre Helm.\n")
    return project_dir


def create_run_artifacts(
    root: str | Path,
    run_id: int,
    prompt: str,
    mode: str,
    project_context: str = "",
    project_map_docs: list[dict[str, object]] | None = None,
    retrieved_context_chunks: list[dict[str, object]] | None = None,
    workflow_policies: list[dict[str, str]] | None = None,
    runtime_contracts: list[dict[str, str]] | None = None,
) -> Path:
    root = bootstrap_workspace(root)
    slug = slugify(prompt) or "run"
    date = datetime.now().strftime("%Y-%m-%d")
    run_dir = root / "runs" / f"{date}-{run_id:04d}-{slug}"
    run_dir.mkdir(parents=True, exist_ok=True)
    context_section = f"\n## Project context\n\n{project_context}\n" if project_context else ""
    navigation_section = render_context_navigation(project_map_docs if project_map_docs is not None else load_project_map_docs(root))
    retrieved_section = render_retrieved_context(retrieved_context_chunks if retrieved_context_chunks is not None else load_retrieved_context_chunks(root, prompt))
    workflow_section = render_workflow_policies(workflow_policies if workflow_policies is not None else load_workflow_policies(root))
    contracts_section = render_runtime_contracts(runtime_contracts if runtime_contracts is not None else load_runtime_contracts())
    (run_dir / "events.jsonl").write_text("", encoding="utf-8")
    (run_dir / "input.md").write_text(f"# Input\n\nMode: {mode}\n{context_section}{navigation_section}{retrieved_section}{workflow_section}{contracts_section}\nPrompt:\n\n{prompt}\n", encoding="utf-8")
    (run_dir / "run-contract.md").write_text(render_run_contract(prompt, mode, project_context), encoding="utf-8")
    (run_dir / "plan.md").write_text("# Plan\n\n_TODO: Bob navrhne ďalší krok._\n", encoding="utf-8")
    (run_dir / "output.md").write_text("# Output\n\n_TODO: výstup stage._\n", encoding="utf-8")
    (run_dir / "review.md").write_text("# Review\n\n_TODO: review gate._\n", encoding="utf-8")
    append_event(run_dir, "artifacts_initialized", {"mode": mode})
    return run_dir


WORKFLOW_POLICY_PATHS = [
    "system/policies/run-contract.md",
    "system/policies/milestone-context-reset.md",
    "system/policies/autonomy-lanes.md",
    "system/policies/knowledge-routing.md",
    "system/policies/dox-lite.md",
    "system/policies/ui-architecture.md",
    "system/policies/environment-routing.md",
    "system/failure-patterns.md",
]

PROJECT_MAP_DOC_PATHS = [
    "docs/HELM_SYSTEM_MAP.md",
    "docs/HELM_CONTEXT.md",
    "docs/FILE_INDEX.md",
    "docs/API_INDEX.md",
    "docs/UI_INDEX.md",
    "docs/TOKEN_USAGE_OPTIMIZATION.md",
]

HYBRID_RETRIEVAL_PATHS = [
    "app/main.py",
    "app/workspace.py",
    "app/db.py",
    "app/schemas.py",
    "shared-ui/app.js",
    "shared-ui/index.html",
    "shared-ui/styles.css",
    "tests/test_api.py",
    "docs/HELM_SYSTEM_MAP.md",
    "docs/HELM_CONTEXT.md",
    "docs/FILE_INDEX.md",
    "docs/API_INDEX.md",
    "docs/UI_INDEX.md",
    "docs/TOKEN_USAGE_OPTIMIZATION.md",
]


def project_docs_fallback_root() -> Path:
    return Path(os.getenv("HELM_PROJECT_DOCS_ROOT", Path(__file__).resolve().parents[1])).expanduser()


def load_workflow_policies(root: str | Path, max_chars_per_file: int = 4000) -> list[dict[str, str]]:
    root = Path(root).expanduser()
    policies: list[dict[str, str]] = []
    for rel in WORKFLOW_POLICY_PATHS:
        path = root / rel
        try:
            if not path.exists() or not path.is_file():
                continue
            content = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if len(content) > max_chars_per_file:
            content = content[:max_chars_per_file].rstrip() + "\n\n[truncated]"
        policies.append({"path": rel, "name": Path(rel).name, "content": content})
    return policies


def load_project_map_docs(root: str | Path, max_chars_per_file: int = 2500) -> list[dict[str, object]]:
    primary_root = Path(root).expanduser()
    fallback_root = project_docs_fallback_root()
    maps: list[dict[str, object]] = []
    for rel in PROJECT_MAP_DOC_PATHS:
        source = "workspace"
        for base in (primary_root, fallback_root):
            path = base / rel
            if path.exists() and path.is_file():
                source = "fallback" if base == fallback_root and base != primary_root else "workspace"
                break
        else:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            continue
        original_size = len(content)
        truncated = False
        if len(content) > max_chars_per_file:
            content = content[:max_chars_per_file].rstrip() + "\n\n[truncated — read targeted chunks from this file when needed]"
            truncated = True
        maps.append({
            "path": rel,
            "name": Path(rel).name,
            "content": content,
            "source_path": str(path),
            "source": source,
            "original_size": original_size,
            "truncated": truncated,
        })
    return maps


def render_context_navigation(map_docs: list[dict[str, object]]) -> str:
    if not map_docs:
        return ""
    sections = [
        "\n## Context navigation maps",
        "",
        "Use these project maps before broad source inspection. They are the token-saving navigation layer for Helm: identify the owning file/API/UI area first, then read only targeted chunks instead of full large files.",
        "",
        "Required navigation order:",
        "1. Start with `docs/HELM_SYSTEM_MAP.md` for source-of-truth routing and safe-read rules.",
        "2. Read `docs/HELM_CONTEXT.md` for current architecture/status.",
        "3. Use `docs/FILE_INDEX.md` to choose exact files and bounded line ranges.",
        "4. Use `docs/API_INDEX.md` for backend endpoints/contracts.",
        "5. Use `docs/UI_INDEX.md` for shared-ui symbols, DOM contracts, and browser-smoke targets.",
        "6. Use `docs/TOKEN_USAGE_OPTIMIZATION.md` to keep reads/searches chunked and evidence-based.",
    ]
    for doc in map_docs:
        sections.extend(["", f"### {doc['path']}", "", str(doc["content"]).strip()])
    sections.append("")
    return "\n".join(sections)


def _retrieval_roots(root: str | Path) -> list[Path]:
    primary = Path(root).expanduser()
    fallback = project_docs_fallback_root()
    live_roots = {Path("/home/filip/helm").expanduser(), Path("/home/filip/helm-live").expanduser()}
    if configured_root := os.getenv("HELM_WORKSPACE_ROOT"):
        live_roots.add(Path(configured_root).expanduser())
    if primary != fallback and primary not in live_roots:
        return [primary]
    roots: list[Path] = []
    for candidate in (primary, fallback):
        if candidate not in roots:
            roots.append(candidate)
    return roots


def _query_terms(text: str) -> set[str]:
    stop_words = {
        "the", "and", "for", "with", "from", "that", "this", "into", "runtime", "helm", "bob",
        "sprav", "urob", "oprav", "prosím", "prosim", "agent", "system", "systém", "toto", "ten", "pre",
    }
    terms = {term.lower() for term in re.findall(r"[A-Za-z0-9_{}./-]{3,}", text[:4000])}
    expanded = set(terms)
    for term in terms:
        expanded.update(part for part in re.split(r"[_./{}-]+", term) if len(part) >= 3)
    filtered = {term for term in expanded if term not in stop_words}
    return set(sorted(filtered, key=lambda item: (-len(item), item))[:32])


def _chunk_anchor(line: str) -> bool:
    stripped = line.strip()
    return bool(
        re.match(r"^(def|class)\s+", stripped)
        or re.match(r"^(async\s+)?function\s+", stripped)
        or re.match(r"^(const|let|var)\s+[A-Za-z0-9_]+\s*=", stripped)
        or stripped.startswith("@app.")
        or stripped.startswith("#")
        or stripped.startswith("##")
    )


def _file_chunks(path: Path, rel: str, max_lines: int = 80) -> list[dict[str, object]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        return []
    if not lines:
        return []
    anchors = [idx for idx, line in enumerate(lines) if _chunk_anchor(line)] or [0]
    chunks: list[dict[str, object]] = []
    seen: set[tuple[int, int]] = set()
    for anchor_idx, start_idx in enumerate(anchors):
        end_idx = anchors[anchor_idx + 1] if anchor_idx + 1 < len(anchors) else min(len(lines), start_idx + max_lines)
        if end_idx - start_idx > max_lines:
            end_idx = start_idx + max_lines
        key = (start_idx, end_idx)
        if key in seen or start_idx >= end_idx:
            continue
        seen.add(key)
        title = lines[start_idx].strip()[:120] or Path(rel).name
        content = "\n".join(lines[start_idx:end_idx]).strip()
        chunks.append({
            "path": rel,
            "source_path": str(path),
            "start_line": start_idx + 1,
            "end_line": end_idx,
            "title": title,
            "content": content,
        })
    return chunks


def _score_chunk(chunk: dict[str, object], terms: set[str]) -> int:
    haystack = " ".join([
        str(chunk.get("path", "")),
        str(chunk.get("title", "")),
        str(chunk.get("content", "")),
    ]).lower()
    score = 0
    for term in terms:
        count = haystack.count(term)
        if count:
            score += min(count, 5)
            if term in str(chunk.get("path", "")).lower():
                score += 3
            if term in str(chunk.get("title", "")).lower():
                score += 4
    return score


def load_retrieved_context_chunks(
    root: str | Path,
    prompt: str,
    max_chunks: int = 8,
    max_chars_per_chunk: int = 900,
) -> list[dict[str, object]]:
    terms = _query_terms(prompt)
    if not terms:
        return []
    candidates: list[dict[str, object]] = []
    resolved_paths: set[str] = set()
    for rel in HYBRID_RETRIEVAL_PATHS:
        for base in _retrieval_roots(root):
            path = base / rel
            if not path.exists() or not path.is_file():
                continue
            path_key = str(path.resolve())
            if path_key in resolved_paths:
                break
            resolved_paths.add(path_key)
            for chunk in _file_chunks(path, rel):
                score = _score_chunk(chunk, terms)
                if score <= 0:
                    continue
                content = str(chunk["content"])
                truncated = False
                if len(content) > max_chars_per_chunk:
                    content = content[:max_chars_per_chunk].rstrip() + "\n[chunk truncated — read bounded source lines if needed]"
                    truncated = True
                chunk = {**chunk, "content": content, "score": score, "truncated": truncated}
                candidates.append(chunk)
            break
    candidates.sort(key=lambda item: (-int(str(item["score"])), str(item["path"]), int(str(item["start_line"]))))
    return candidates[:max_chunks]


def _markdown_fence(content: str) -> str:
    longest = max((len(match.group(0)) for match in re.finditer(r"`{3,}", content)), default=0)
    return "`" * max(3, longest + 1)


def render_retrieved_context(chunks: list[dict[str, object]]) -> str:
    if not chunks:
        return ""
    sections = [
        "\n## Retrieved relevant chunks",
        "",
        "Hybrid local retriever output: keyword/symbol/heading chunks selected from Helm source/docs. Treat these as starting evidence, then read bounded source chunks if a change depends on exact surrounding context.",
    ]
    for chunk in chunks:
        content = str(chunk["content"]).strip()
        fence = _markdown_fence(content)
        sections.extend([
            "",
            f"### {chunk['path']}:{chunk['start_line']}-{chunk['end_line']} — score {chunk['score']}",
            "",
            f"Source: `{chunk['source_path']}`",
            "",
            fence,
            content,
            fence,
        ])
    sections.append("")
    return "\n".join(sections)


def render_workflow_policies(policies: list[dict[str, str]]) -> str:
    if not policies:
        return ""
    sections = ["\n## Workflow governance", "", "These Helm workflow policies guide this run. Update the nearest owning policy/skill/doc instead of relying on chat history."]
    for policy in policies:
        sections.extend(["", f"### {policy['path']}", "", policy["content"].strip()])
    sections.append("")
    return "\n".join(sections)


def render_run_contract(prompt: str, mode: str, project_context: str = "") -> str:
    context_hint = project_context.strip()[:1200] if project_context else "None loaded."
    return (
        "# Run Contract\n\n"
        "This artifact is the working contract for a non-trivial Helm/Bob run. Edit it before execution if the scope is wrong.\n\n"
        f"## Goal\n{prompt.strip() or '_TODO: define exact user-facing outcome._'}\n\n"
        "## Non-goals\n- Do not perform external actions without Filip's explicit approval.\n- Do not store temporary task state in memory; use artifacts/handoff/project docs.\n- Do not proceed to the next milestone before context/index reset is current.\n\n"
        f"## Scope\n- Mode: {mode}\n- Local workspace/docs/policies may be changed if they support the goal.\n- Project context summary: {context_hint}\n\n"
        "## Autonomy Lane\n- Green: local reads, tests, snapshots, localhost smoke.\n- Yellow: larger local edits, dev DB/test-data changes, runtime/policy changes; report with evidence.\n- Red: external sends/publishing/real accounts/user-data deletion/identity changes; stop for approval.\n\n"
        "## Verification\n- Focused tests for changed behavior.\n- Full `pytest -q` for Helm backend changes.\n- Browser smoke when UI/runtime event visibility changes.\n- Reviewer/critic pass for multi-file runtime/workflow changes.\n\n"
        "## Stop Conditions\n- Requirement ambiguity changes which subsystem should be edited.\n- A Red-lane action is needed.\n- Tests fail and root cause is not understood.\n- The run detects a session-health warning that requires handoff/new session.\n\n"
        "## Persistence Routing\n- Memory: stable facts only.\n- Skill: reusable workflow.\n- Policy doc: durable behavior rule.\n- Handoff: current work state.\n- Project docs: project-specific context.\n\n"
        "## Next Milestone Link\n_TODO: after completion, update HELM_CONTEXT/FILE_INDEX/API_INDEX/roadmap and snapshot before starting the next milestone._\n"
    )


def runtime_contract_paths() -> list[Path]:
    configured = os.getenv("HELM_RUNTIME_CONTRACT_PATHS")
    if configured is not None:
        return [Path(item).expanduser() for item in configured.split(os.pathsep) if item.strip()]
    return DEFAULT_RUNTIME_CONTRACT_PATHS


def load_runtime_contracts(max_chars_per_file: int = 6000) -> list[dict[str, str]]:
    contracts: list[dict[str, str]] = []
    for path in runtime_contract_paths():
        try:
            resolved = path.expanduser().resolve()
            if not resolved.exists() or not resolved.is_file():
                continue
            content = resolved.read_text(encoding="utf-8")
        except OSError:
            continue
        if len(content) > max_chars_per_file:
            content = content[:max_chars_per_file].rstrip() + "\n\n[truncated]"
        contracts.append({"path": str(resolved), "name": resolved.name, "content": content})
    return contracts


def render_runtime_contracts(contracts: list[dict[str, str]]) -> str:
    if not contracts:
        return ""
    sections = ["\n## Runtime contracts", "", "These contracts are loaded into the Helm runtime prompt for this run."]
    for contract in contracts:
        sections.extend(["", f"### {contract['name']}", "", f"Path: `{contract['path']}`", "", contract["content"].strip()])
    sections.append("")
    return "\n".join(sections)


def list_artifacts(run_dir: str | Path) -> list[dict[str, object]]:
    run_dir = Path(run_dir)
    artifacts = []
    for path in sorted(run_dir.iterdir() if run_dir.exists() else []):
        if path.is_file():
            artifacts.append({"name": path.name, "size": path.stat().st_size})
    return artifacts


def save_artifact_version(run_dir: str | Path, name: str) -> dict[str, object]:
    artifact_path = resolve_artifact(run_dir, name)
    if not artifact_path.exists() or not artifact_path.is_file():
        raise ValueError("Artifact not found")

    versions_dir = _artifact_versions_dir(run_dir, name)
    versions_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    version_name = f"{timestamp}{artifact_path.suffix or '.md'}"
    version_path = (versions_dir / version_name).resolve()
    _ensure_under_versions_root(run_dir, version_path)
    version_path.write_text(artifact_path.read_text(encoding="utf-8"), encoding="utf-8")
    return _version_metadata(run_dir, name, version_path)


def list_artifact_versions(run_dir: str | Path, name: str) -> list[dict[str, object]]:
    versions_dir = _artifact_versions_dir(run_dir, name)
    if not versions_dir.exists():
        return []
    return [_version_metadata(run_dir, name, path) for path in sorted(versions_dir.iterdir()) if path.is_file()]


def resolve_artifact_version(run_dir: str | Path, name: str, version_name: str) -> Path:
    if not version_name or "/" in version_name or "\\" in version_name or version_name in {".", ".."}:
        raise ValueError("Invalid version name")
    if not re.fullmatch(r"[0-9T]+\.(?:md|jsonl|txt)", version_name):
        raise ValueError("Invalid version name")
    path = (_artifact_versions_dir(run_dir, name) / version_name).resolve()
    _ensure_under_versions_root(run_dir, path)
    return path


def resolve_artifact(run_dir: str | Path, name: str) -> Path:
    if name not in SAFE_ARTIFACTS:
        raise ValueError("Unsupported artifact")
    run_dir = Path(run_dir).resolve()
    path = (run_dir / name).resolve()
    if run_dir not in path.parents and path != run_dir:
        raise ValueError("Invalid artifact path")
    return path


def _artifact_versions_dir(run_dir: str | Path, name: str) -> Path:
    # Reuse artifact allow-list and traversal checks, then derive a directory
    # from the canonical artifact filename. Current artifacts are flat, but this
    # keeps version storage safe if the allow-list grows later.
    artifact_path = resolve_artifact(run_dir, name)
    run_dir = Path(run_dir).resolve()
    versions_root = (run_dir / ".versions").resolve()
    version_dir = (versions_root / artifact_path.relative_to(run_dir)).resolve()
    _ensure_under_versions_root(run_dir, version_dir)
    return version_dir


def _ensure_under_versions_root(run_dir: str | Path, path: Path) -> None:
    versions_root = (Path(run_dir).resolve() / ".versions").resolve()
    if path != versions_root and versions_root not in path.parents:
        raise ValueError("Invalid version path")


def _version_metadata(run_dir: str | Path, name: str, path: Path) -> dict[str, object]:
    path = path.resolve()
    _ensure_under_versions_root(run_dir, path)
    versions_root = (Path(run_dir).resolve() / ".versions").resolve()
    version_id = path.name
    timestamp = path.stem
    return {
        "artifact": name,
        "id": version_id,
        "name": version_id,
        "timestamp": timestamp,
        "size": path.stat().st_size,
        "path": f".versions/{path.relative_to(versions_root).as_posix()}",
    }


def append_event(run_dir: str | Path, event_type: str, payload: dict[str, object]) -> None:
    import json

    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    event = {"type": event_type, "payload": payload, "created_at": datetime.now().isoformat(timespec="seconds")}
    with (run_dir / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9áäčďéíĺľňóôŕšťúýž]+", "-", text)
    text = text.strip("-")
    return text[:48]
