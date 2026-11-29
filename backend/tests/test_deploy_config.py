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


def test_both_images_are_pinned_to_the_same_release():
    """kustomization.yaml deploys one commit's images (scripts/release.sh keeps them together)."""
    import re

    kustomization = yaml.safe_load((ROOT / "kustomization.yaml").read_text())
    tags = {image["newTag"] for image in kustomization["images"]}
    assert len(tags) == 1, f"backend and frontend must deploy the same release: {tags}"
    assert re.fullmatch(r"sha-[0-9a-f]{7}|[0-9]+\.[0-9]+\.[0-9]+", tags.pop()), "pin sha-xxxxxxx or X.Y.Z, not latest"


def test_instance_settings_are_not_in_git():
    """Your SMTP, contacts and URL live in deploy/instance.env (ignored), never in kustomization.yaml."""
    kustomization = yaml.safe_load((ROOT / "kustomization.yaml").read_text())
    env = next(g for g in kustomization["configMapGenerator"] if g["name"] == "casina-env")
    assert env["envs"] == ["deploy/instance.env"]
    literals = {item.split("=", 1)[0] for item in env.get("literals", [])}
    assert literals <= {"CASINA_COOKIE_SECURE", "CASINA_LOG_FORMAT"}, literals
    assert "deploy/instance.env" in (ROOT / ".gitignore").read_text().splitlines()
    example = (ROOT / "deploy" / "instance.env.example").read_text()
    for key in ("CASINA_PUBLIC_URL", "CASINA_SMTP_HOST", "CASINA_DB_HOST", "CASINA_PRIVACY_CONTACT"):
        assert f"\n{key}=" in example, key


def test_production_never_enables_test_mode():
    """Scripted dice must never reach the cluster (they are for the local e2e stack only)."""
    for path in [ROOT / "kustomization.yaml", ROOT / "deploy" / "instance.env.example", *(ROOT / "deploy" / "k8s").glob("*.yaml")]:
        assert "CASINA_TEST_MODE" not in path.read_text(), path


@pytest.mark.parametrize("conf", ["frontend/nginx.conf", "deploy/dev/proxy.conf"])
def test_redirects_keep_the_public_address(conf):
    """nginx sits behind Traefik on port 8080: an absolute redirect would send visitors to
    http://rexwithluv.dev:8080/... (e.g. /casina -> /casina/), so redirects must be relative."""
    assert "absolute_redirect off;" in (ROOT / conf).read_text()
