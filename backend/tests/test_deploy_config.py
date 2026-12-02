"""What kustomization.yaml and the manifests deploy (config, pinned images, instance settings)."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def _docs(path: Path):
    return [d for d in yaml.safe_load_all(path.read_text()) if d]


def _deployments():
    for name in ("backend.yaml", "worker.yaml"):
        for doc in _docs(ROOT / "deploy" / "k8s" / name):
            if doc.get("kind") == "Deployment":
                yield name, doc["spec"]["template"]["spec"]


def test_game_content_ships_inside_the_image():
    """config/ (boards, cards, help, legal texts) is baked into the backend image, so it always
    matches the pinned release. A ConfigMap mounted over it would serve whatever `git pull`
    brought, e.g. a privacy policy describing features the running version does not have."""
    dockerfile = (ROOT / "backend" / "Dockerfile").read_text()
    assert "COPY config ./config" in dockerfile
    assert "COPY CHANGELOG.md ./" in dockerfile  # the "what's new" page (issue #62)
    kustomization = yaml.safe_load((ROOT / "kustomization.yaml").read_text())
    names = {g["name"] for g in kustomization["configMapGenerator"]}
    assert not names & {"ptaspoly-boards", "ptaspoly-cards", "ptaspoly-help", "ptaspoly-legal"}, names
    for name, spec in _deployments():
        for container in [*spec.get("initContainers", []), *spec["containers"]]:
            paths = {m["mountPath"] for m in container.get("volumeMounts", [])}
            assert not any(p.startswith("/app/config") for p in paths), f"{name}: {container['name']} {paths}"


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
    env = next(g for g in kustomization["configMapGenerator"] if g["name"] == "ptaspoly-env")
    assert env["envs"] == ["deploy/instance.env"]
    literals = {item.split("=", 1)[0] for item in env.get("literals", [])}
    assert literals <= {"PTASPOLY_COOKIE_SECURE", "PTASPOLY_LOG_FORMAT"}, literals
    assert "deploy/instance.env" in (ROOT / ".gitignore").read_text().splitlines()
    example = (ROOT / "deploy" / "instance.env.example").read_text()
    for key in ("PTASPOLY_PUBLIC_URL", "PTASPOLY_SMTP_HOST", "PTASPOLY_DB_HOST", "PTASPOLY_PRIVACY_CONTACT"):
        assert f"\n{key}=" in example, key


def test_production_never_enables_test_mode():
    """Scripted dice must never reach the cluster (they are for the local e2e stack only)."""
    for path in [ROOT / "kustomization.yaml", ROOT / "deploy" / "instance.env.example", *(ROOT / "deploy" / "k8s").glob("*.yaml")]:
        assert "PTASPOLY_TEST_MODE" not in path.read_text(), path


@pytest.mark.parametrize("conf", ["frontend/nginx.conf", "deploy/dev/proxy.conf"])
def test_redirects_keep_the_public_address(conf):
    """nginx sits behind Traefik on port 8080: an absolute redirect would send visitors to
    http://rexwithluv.dev:8080/... (e.g. /ptaspoly -> /ptaspoly/), so redirects must be relative."""
    assert "absolute_redirect off;" in (ROOT / conf).read_text()
