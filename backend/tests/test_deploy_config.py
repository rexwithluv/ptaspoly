"""What kustomization.yaml and the manifests deploy (config, pinned images, instance settings)."""

import re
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
    http://rexwithluv.dev:8080/... (e.g. a directory without its trailing slash), so redirects must be relative."""
    assert "absolute_redirect off;" in (ROOT / conf).read_text()


def test_the_app_lives_on_its_subdomain_and_the_old_address_redirects():
    """v2.0: ptaspoly.rexwithluv.dev at the root (API under /api), and rexwithluv.dev/casina sends
    people there for good, keeping the rest of the path."""
    docs = _docs(ROOT / "deploy" / "k8s" / "ingress.yaml")
    main = next(d for d in docs if d["kind"] == "Ingress" and d["metadata"]["name"] == "ptaspoly")
    [rule] = main["spec"]["rules"]
    assert rule["host"] == "ptaspoly.rexwithluv.dev"
    assert {p["path"] for p in rule["http"]["paths"]} == {"/api", "/"}
    middleware = next(d for d in docs if d["kind"] == "Middleware" and d["metadata"]["name"] == "old-address")
    old = next(d for d in docs if d["kind"] == "Ingress" and d["metadata"]["name"] == "ptaspoly-old-address")
    assert old["metadata"]["annotations"]["traefik.ingress.kubernetes.io/router.middlewares"] == f"ptaspoly-{middleware['metadata']['name']}@kubernetescrd"
    import re
    regex = middleware["spec"]["redirectRegex"]
    for url, new in [("https://rexwithluv.dev/casina/games/abc", "https://ptaspoly.rexwithluv.dev/games/abc"),
                     ("https://www.rexwithluv.dev/casina", "https://ptaspoly.rexwithluv.dev/"),
                     ("https://rexwithluv.dev/casina/", "https://ptaspoly.rexwithluv.dev/")]:
        assert re.sub(regex["regex"], regex["replacement"].replace("${1}", r"\1"), url) == new
    assert regex["permanent"] is True
    kustomization = yaml.safe_load((ROOT / "kustomization.yaml").read_text())
    assert kustomization["namespace"] == "ptaspoly"


def test_http_goes_to_https_for_our_host_only():
    """Port 80 answered «404 page not found». The redirect is on that entrypoint alone (on websecure it would
    never end), and claims no other host of the domain."""
    docs = {(d["kind"], d["metadata"]["name"]): d for d in _docs(ROOT / "deploy" / "k8s" / "ingress.yaml")}
    assert docs["Middleware", "to-https"]["spec"] == {"redirectScheme": {"scheme": "https", "permanent": True}}
    ingress = docs["Ingress", "ptaspoly-http"]
    notes = ingress["metadata"]["annotations"]
    assert notes["traefik.ingress.kubernetes.io/router.entrypoints"] == "web"
    assert notes["traefik.ingress.kubernetes.io/router.middlewares"] == "ptaspoly-to-https@kubernetescrd"
    assert [r["host"] for r in ingress["spec"]["rules"]] == ["ptaspoly.rexwithluv.dev"]


def test_the_copy_outside_the_server_is_off_until_it_is_set_up(tmp_path):
    import os
    import subprocess

    script = str(ROOT / "deploy/scripts/offsite.sh")
    env = {"PATH": os.environ["PATH"], "BACKUP_DIR": str(tmp_path)}
    off = subprocess.run(["/bin/sh", script], env=env, capture_output=True, text=True)  # noqa: S603
    assert off.returncode == 0 and "no storage" in off.stdout
    # and never without encryption
    env["RESTIC_REPOSITORY"] = "/x"
    bare = subprocess.run(["/bin/sh", script], env=env, capture_output=True, text=True)  # noqa: S603
    assert bare.returncode != 0 and "PTASPOLY_OFFSITE_PASSWORD" in bare.stdout


def test_the_web_server_log_keeps_no_addresses_nor_keys():
    """The privacy policy says so; and «?token=» in the links sent by e-mail opens the account."""
    conf = (ROOT / "frontend" / "nginx.conf").read_text()
    assert "access_log /var/log/nginx/access.log anonymous;" in conf
    line = re.search(r"log_format anonymous '([^']*)'", conf).group(1)
    assert not re.search(r"remote_addr|forwarded|user_agent|referer|args|\$request\b|request_uri", line)
