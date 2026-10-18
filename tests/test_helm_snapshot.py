from pathlib import Path

from scripts import helm_snapshot


def test_snapshot_includes_roadmap_scripts_and_tracked_ui_source():
    expected = {
        helm_snapshot.BOB_WORKSPACE / "HELM_ROADMAP.md",
        helm_snapshot.BOB_WORKSPACE / "scripts",
        helm_snapshot.BOB_WORKSPACE / "shared-ui",
    }
    assert expected.issubset(set(helm_snapshot.INCLUDE_PATHS))


def test_snapshot_manifest_labels_use_current_helm_roots():
    assert helm_snapshot.source_relative(
        helm_snapshot.BOB_WORKSPACE / "scripts" / "deploy_live.sh"
    ) == Path("helm-dev/scripts/deploy_live.sh")
    assert helm_snapshot.source_relative(
        helm_snapshot.BOB_SHARE / "helm-roadmap.md"
    ) == Path("helm-ui/helm-roadmap.md")
