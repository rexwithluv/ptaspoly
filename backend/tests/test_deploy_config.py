"""Every game config file must reach the pods: listed in kustomization.yaml and mounted."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def _docs(path: Path):
    return [d for d in yaml.safe_load_all(path.read_text()) if d]


def _mounted(deployment: Path, configmap: str) -> set[str]:
    for doc in _docs(deployment):
        if doc.get("kind") != "Deployment":
            continue
        for volume in doc["spec"]["template"]["spec"]["volumes"]:
            for source in volume.get("projected", {}).get("sources", []):
                cm = source.get("configMap", {})
                if cm.get("name") == configmap:
                    return {item["path"] for item in cm["items"]}
    return set()


@pytest.mark.parametrize("folder", ["boards", "cards"])
def test_config_files_are_deployed(folder):
    files = {p.name for p in (ROOT / "config" / folder).glob("*.yaml")}
    kustomization = yaml.safe_load((ROOT / "kustomization.yaml").read_text())
    generator = next(g for g in kustomization["configMapGenerator"] if g["name"] == f"casina-{folder}")
    listed = {Path(f).name for f in generator["files"]}
    assert listed == files, f"kustomization.yaml casina-{folder}: missing {files - listed}, extra {listed - files}"
    for deployment in ("backend.yaml", "worker.yaml"):
        mounted = _mounted(ROOT / "deploy" / "k8s" / deployment, f"casina-{folder}")
        assert mounted == {f"{folder}/{name}" for name in files}, f"{deployment}: {folder} not mounted as in config/"
