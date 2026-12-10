#!/usr/bin/env python3
"""Rehearse a Web-only cutover with local PALS images and a real Caddy proxy.

Use existing immutable image IDs. This local exercise does not run a release
controller, use production credentials, or require an API service.
"""

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
from uuid import uuid4

IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")
STATIC_PREFIX = "/_next/static/"
BODY_LIMIT = 16 * 1024 * 1024
READY_SECONDS = 15
SAMPLE_INTERVAL = 0.1
OLDER = "previous"
NEWER = "candidate"


class Refusal(Exception):
    """A fixed, secret-free refusal code."""


def require(condition, code):
    if not condition:
        raise Refusal(code)


class Docker:
    def __init__(self, context, project):
        self.context = context
        self.project = project
        self.label = f"com.pals.application-web-rehearsal={project}"
        excluded = {"DOCKER_CONFIG", "DOCKER_CONTEXT", "DOCKER_HOST", "DOCKER_TLS",
                    "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH"}
        self.env = {name: value for name, value in os.environ.items() if name not in excluded}
        self.network = f"{project}-network"

    def command(self, *args, code, timeout=20, check=True):
        try:
            result = subprocess.run(
                ["docker", "--context", self.context, *args],
                capture_output=True, check=False, timeout=timeout, env=self.env,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Refusal(code) from error
        if check:
            require(result.returncode == 0, code)
        return result

    def verify_local(self):
        endpoint = self.command(
            "context", "inspect", self.context, "--format", "{{json .Endpoints.docker.Host}}",
            code="docker_context_unavailable",
        )
        expected = f"unix://{Path.home() / '.orbstack/run/docker.sock'}"
        require(json.loads(endpoint.stdout) == expected, "docker_context_not_local_orbstack")

    def image(self, image_id, *, web):
        result = self.command(
            "image", "inspect", image_id, code="immutable_local_image_unavailable",
        )
        images = json.loads(result.stdout)
        require(len(images) == 1 and images[0]["Id"] == image_id and images[0]["Os"] == "linux",
                "immutable_local_image_mismatch")
        labels = images[0]["Config"].get("Labels") or {}
        revision = labels.get("org.opencontainers.image.revision")
        if web:
            args = images[0]["Config"]
            require(args.get("WorkingDir") == "/app" and args.get("Cmd") == ["node", "server.js"],
                    "image_not_pals_web_runtime")
            require(isinstance(revision, str) and REVISION.fullmatch(revision),
                    "invalid_web_revision_label")
        return {"id": image_id, "platform": f"linux/{images[0]['Architecture']}",
                **({"revision": revision} if web else {})}

    def check_caddy_image(self, image_id):
        self.command(
            "run", "--rm", "--pull", "never", "--network", "none",
            "--label", self.label, "--read-only", "--cap-drop", "ALL",
            "--user", "65532:65532", "--security-opt", "no-new-privileges:true",
            "--entrypoint", "caddy", image_id, "version",
            code="caddy_image_cannot_run_unprivileged",
        )

    def create_network(self):
        self.command("network", "create", "--internal", "--label", self.label, self.network,
                     code="rehearsal_network_create_failed")
        result = self.command("network", "inspect", self.network, code="rehearsal_network_unreadable")
        network, = json.loads(result.stdout)
        require(network["Internal"] and network["Driver"] == "bridge"
                and network["Labels"].get("com.pals.application-web-rehearsal") == self.project,
                "rehearsal_network_not_isolated")

    def start_web(self, role, image_id, *, port=3000):
        name = f"{self.project}-{role}"
        self.command(
            "run", "--detach", "--pull", "never", "--name", name, "--label", self.label,
            "--network", self.network, "--read-only", "--user", "1000:1000",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
            "--cpus", "0.5", "--memory", "768m", "--pids-limit", "128",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=64m,uid=1000,gid=1000,mode=700",
            "--tmpfs", "/app/.next/cache:rw,noexec,nosuid,nodev,size=64m,uid=1000,gid=1000,mode=700",
            "--env", f"PORT={port}", "--env", "HOSTNAME=0.0.0.0",
            "--entrypoint", "node", image_id, "server.js", code="web_container_start_failed",
        )
        self.verify_container(name, image_id)
        return name

    def verify_container(self, name, image_id):
        result = self.command("inspect", name, code="rehearsal_container_unreadable")
        observed, = json.loads(result.stdout)
        require(observed["Image"] == image_id, "rehearsal_container_image_drift")
        require(observed["State"]["Running"], "rehearsal_container_not_running")
        require(observed["Config"]["Labels"].get("com.pals.application-web-rehearsal")
                == self.project, "rehearsal_container_label_drift")
        require(set(observed["NetworkSettings"]["Networks"]) == {self.network},
                "rehearsal_container_network_drift")
        require(not observed["HostConfig"]["PortBindings"], "rehearsal_container_port_published")

    def start_caddy(self, image_id, scratch):
        name = f"{self.project}-proxy"
        self.command(
            "run", "--detach", "--pull", "never", "--name", name, "--label", self.label,
            "--network", self.network,
            "--read-only", "--cap-drop", "ALL", "--user", "65532:65532",
            "--security-opt", "no-new-privileges:true", "--pids-limit", "64",
            "--memory", "128m",
            "--tmpfs", "/config:rw,noexec,nosuid,nodev,size=8m,uid=65532,gid=65532,mode=700",
            "--tmpfs", "/data:rw,noexec,nosuid,nodev,size=8m,uid=65532,gid=65532,mode=700",
            "--mount", f"type=bind,source={scratch},target=/rehearsal,readonly",
            "--entrypoint", "caddy", image_id, "run", "--config", "/rehearsal/Caddyfile",
            "--adapter", "caddyfile", code="caddy_container_start_failed",
        )
        self.verify_container(name, image_id)
        return name

    def response(self, proxy, target="/"):
        require(target.startswith("/") and not target.startswith("//")
                and not any(ord(character) < 32 for character in target),
                "unsafe_local_http_target")
        result = self.command(
            "exec", proxy, "wget", "-S", "-O", "-", "-T", "3", "-Y", "off",
            "--header", "Cache-Control: no-cache", f"http://127.0.0.1:8080{target}",
            code="local_http_probe_unavailable", timeout=5, check=False,
        )
        statuses = re.findall(rb"(?m)^\s*HTTP/\d(?:\.\d)? ([1-5]\d\d)\b", result.stderr)
        roles = re.findall(rb"(?im)^\s*x-pals-rehearsal-release:\s*([a-z]+)\s*$", result.stderr)
        require(len(statuses) == 1 and len(roles) <= 1, "local_http_response_invalid")
        status = int(statuses[0])
        require(status != 200 or result.returncode == 0, "local_http_read_incomplete")
        require(len(result.stdout) <= BODY_LIMIT, "http_response_too_large")
        return status, roles[0].decode("ascii") if roles else None, result.stdout

    def process(self, command, name):
        self.command(command, name, code=f"rehearsal_container_{command}_failed")

    def health(self, name, port):
        # Do not put arbitrary HTML or request data in shell arguments or logs.
        probe = (
            "const p=process.argv[1];fetch('http://127.0.0.1:'+p+'/',"
            "{redirect:'error',signal:AbortSignal.timeout(1500)})"
            ".then(async r=>{if(!r.ok||!r.headers.get('content-type')?.includes('text/html'))"
            "process.exit(1); const b=await r.text();"
            "if(!b.includes('/_next/static/'))process.exit(1)})"
            ".catch(()=>process.exit(1))"
        )
        return self.command("exec", name, "node", "-e", probe, str(port),
                            code="web_readiness_probe_unavailable", timeout=4,
                            check=False).returncode == 0

    def switch(self, proxy, scratch, active, role):
        candidate = scratch / "candidate.Caddyfile"
        candidate.write_text(caddy_config(active, role))
        candidate.chmod(0o644)
        self.command("exec", proxy, "caddy", "validate", "--config",
                     "/rehearsal/candidate.Caddyfile", "--adapter", "caddyfile",
                     code="caddy_config_refused")
        candidate.replace(scratch / "Caddyfile")
        self.command("exec", proxy, "caddy", "reload", "--config", "/rehearsal/Caddyfile",
                     "--adapter", "caddyfile", "--address", "127.0.0.1:2019",
                     code="caddy_reload_failed")

    def cleanup(self):
        counts = {}
        failed = False
        for kind in ("container", "network"):
            try:
                listing = self.command(kind, "ls", *(["--all"] if kind == "container" else []),
                                       "--quiet", "--no-trunc", "--filter", f"label={self.label}",
                                       code="rehearsal_cleanup_inventory_failed")
                ids = listing.stdout.decode("ascii").splitlines()
                counts[kind] = len(ids)
                require(all(re.fullmatch(r"[0-9a-f]{64}", identifier) for identifier in ids),
                        "rehearsal_cleanup_identity_invalid")
                for identifier in ids:
                    result = self.command(kind, "rm", *(["--force"] if kind == "container" else []),
                                          identifier, code="rehearsal_cleanup_failed", check=False)
                    failed |= result.returncode != 0
                remaining = self.command(kind, "ls", *(["--all"] if kind == "container" else []),
                                         "--quiet", "--filter", f"label={self.label}",
                                         code="rehearsal_cleanup_inventory_failed")
                failed |= bool(remaining.stdout.strip())
            except Refusal:
                failed = True
        return {"verified_empty": not failed, "containers_removed": counts.get("container"),
                "networks_removed": counts.get("network")}


def caddy_config(active, role):
    return f"""{{
    admin 127.0.0.1:2019
    auto_https off
}}
:8080 {{
    bind 127.0.0.1
    handle_path /_next/static/* {{
        root * /rehearsal/assets
        header Cache-Control "public, max-age=31536000, immutable"
        file_server
    }}
    handle {{
        reverse_proxy {active}:3000 {{
            header_down X-PALS-Rehearsal-Release {role}
        }}
    }}
}}
"""


class PageAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script":
            value = attrs.get("src")
        elif tag == "link" and attrs.get("rel") in {"stylesheet", "preload"}:
            value = attrs.get("href")
        else:
            return
        if not value or not value.startswith(STATIC_PREFIX):
            return
        url = urlsplit(value)
        path = unquote(url.path.removeprefix(STATIC_PREFIX))
        require(path and not url.netloc and not url.scheme and "\\" not in path
                and all(part not in {"", ".", ".."} for part in path.split("/"))
                and not any(ord(character) < 32 for character in path), "unsafe_static_asset_url")
        self.paths.add((url.path + (f"?{url.query}" if url.query else ""), PurePosixPath(path)))


def page_assets(request, expected_role, static_root):
    status, role, body = request()
    require(status == 200 and role == expected_role, "unexpected_active_web_response")
    parser = PageAssets()
    parser.feed(body.decode("utf-8"))
    require(any(asset.suffix == ".js" for _, asset in parser.paths)
            and any(asset.suffix == ".css" for _, asset in parser.paths), "page_assets_missing")
    for target, asset in parser.paths:
        check_asset(request, target, static_root / asset)
    return parser.paths


def check_asset(request, target, file):
    require(file.is_file(), "static_asset_file_missing")
    status, _, content = request(target)
    require(status == 200 and content and content == file.read_bytes(), "static_asset_bytes_differ")


def copy_assets(docker, scratch, container, role, published):
    source = scratch / f"static-{role}"
    source.mkdir()
    docker.command("cp", f"{container}:/app/.next/static/.", str(source),
                   code="web_static_copy_failed", timeout=30)
    for path in source.rglob("*"):
        require(not path.is_symlink(), "static_asset_symlink_refused")
        target = published / path.relative_to(source)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            target.chmod(0o755)
        elif target.exists():
            require(path.is_file() and target.is_file() and target.read_bytes() == path.read_bytes(),
                    "static_asset_shared_path_changed_bytes")
        else:
            require(path.is_file(), "static_asset_not_regular_file")
            target.parent.mkdir(parents=True, exist_ok=True)
            # File is complete before it can be requested from the proxy.
            with tempfile.NamedTemporaryFile(dir=published, delete=False) as tmp:
                temporary = Path(tmp.name)
                with path.open("rb") as data:
                    shutil.copyfileobj(data, tmp)
            temporary.chmod(0o644)
            temporary.replace(target)
    return source


def wait_for(predicate, code, seconds=READY_SECONDS):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(SAMPLE_INTERVAL)
    raise Refusal(code)


class Samples:
    def __init__(self, request):
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.values = []
        self.thread = threading.Thread(target=self.observe, args=(request,), daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join(timeout=6)

    def observe(self, request):
        while not self.stop.is_set():
            started = time.monotonic()
            try:
                status, role, _ = request()
            except Refusal:
                status, role = 0, None
            with self.lock:
                self.values.append((started, time.monotonic(), status, role))
            self.stop.wait(SAMPLE_INTERVAL)

    def count(self, role):
        with self.lock:
            return sum(status == 200 and observed == role for _, _, status, observed in self.values)

    def report(self):
        require(not self.thread.is_alive() and len(self.values) > 2, "sampling_incomplete")
        return {
            "requests": len(self.values),
            "http_status_counts": dict(sorted(Counter(status for _, _, status, _ in self.values).items())),
            "successful_by_release": {role: self.count(role) for role in (OLDER, NEWER)},
            "max_gap_between_request_starts_ms": round(1000 * max(
                right[0] - left[0] for left, right in zip(self.values, self.values[1:]))),
            "max_response_ms": round(1000 * max(end - start for start, end, _, _ in self.values)),
            "failed_requests": sum(status != 200 or role not in {OLDER, NEWER}
                                   for _, _, status, role in self.values),
        }


def exercise(docker, images, scratch, result):
    published = scratch / "assets"
    published.mkdir(mode=0o755)
    docker.create_network()
    older = docker.start_web(OLDER, images[OLDER]["id"])
    wait_for(lambda: docker.health(older, 3000), "previous_web_not_ready")
    previous_files = copy_assets(docker, scratch, older, OLDER, published)

    config = scratch / "Caddyfile"
    config.write_text(caddy_config(older, OLDER))
    config.chmod(0o644)
    proxy = docker.start_caddy(images["caddy"]["id"], scratch)

    def request(target="/"):
        return docker.response(proxy, target)

    def proxy_ready():
        try:
            status, role, _ = request()
            return status == 200 and role == OLDER
        except Refusal:
            return False

    wait_for(proxy_ready, "proxy_not_ready")
    before = page_assets(request, OLDER, previous_files)
    timings = {}
    with Samples(request) as samples:
        wait_for(lambda: samples.count(OLDER) >= 2, "previous_release_samples_missing")

        bad = docker.start_web("probe-failure", images[NEWER]["id"], port=3101)
        wait_for(lambda: docker.health(bad, 3101), "misconfigured_candidate_did_not_start")
        require(not docker.health(bad, 3000), "misconfigured_candidate_unexpectedly_ready")
        page_assets(request, OLDER, previous_files)
        result["bad_readiness_kept_previous"] = True
        docker.process("stop", bad)

        newer = docker.start_web(NEWER, images[NEWER]["id"])
        wait_for(lambda: docker.health(newer, 3000), "candidate_web_not_ready")
        candidate_files = copy_assets(docker, scratch, newer, NEWER, published)
        started = time.monotonic()
        docker.switch(proxy, scratch, newer, NEWER)
        wait_for(lambda: samples.count(NEWER) >= 2, "candidate_release_samples_missing")
        after = page_assets(request, NEWER, candidate_files)
        timings["promotion_to_sampled_and_verified_ms"] = round(1000 * (time.monotonic() - started))

        # Stopping the previous upstream proves the static path is independent.
        docker.process("stop", older)
        page_assets(request, NEWER, candidate_files)
        for target, asset in before:
            check_asset(request, target, previous_files / asset)
        old_only = {asset for _, asset in before} - {asset for _, asset in after}
        require(old_only, "distinct_previous_asset_required")
        result["retained_previous_assets"] = len(before)
        result["distinct_previous_assets"] = len(old_only)

        docker.process("start", older)
        docker.verify_container(older, images[OLDER]["id"])
        wait_for(lambda: docker.health(older, 3000), "rollback_web_not_ready")
        previous_count = samples.count(OLDER)
        started = time.monotonic()
        docker.switch(proxy, scratch, older, OLDER)
        wait_for(lambda: samples.count(OLDER) >= previous_count + 2, "rollback_samples_missing")
        require(page_assets(request, OLDER, previous_files) == before, "rollback_web_assets_changed")
        for target, asset in after:
            check_asset(request, target, candidate_files / asset)
        timings["rollback_to_sampled_and_verified_ms"] = round(1000 * (time.monotonic() - started))

    result["traffic_samples"] = samples.report()
    result["timings"] = timings
    result["page_asset_counts"] = {OLDER: len(before), NEWER: len(after)}
    require(result["traffic_samples"]["failed_requests"] == 0, "traffic_failed_during_rehearsal")


def interrupted(_signum, _frame):
    raise KeyboardInterrupt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-image", required=True)
    parser.add_argument("--candidate-image", required=True)
    parser.add_argument("--caddy-image", required=True)
    parser.add_argument("--context", choices=["orbstack"], default="orbstack")
    args = parser.parse_args(argv)
    values = {OLDER: args.previous_image, NEWER: args.candidate_image, "caddy": args.caddy_image}
    project = f"pals-web-rehearsal-{uuid4().hex[:12]}"
    docker = Docker(args.context, project)
    result = {"schema_version": "pals.application-web-rehearsal.v1", "status": "failed",
              "rehearsal": project}
    may_create = False
    started = time.monotonic()
    try:
        require(len(set(values.values())) == 3 and all(IMAGE_ID.fullmatch(i) for i in values.values()),
                "distinct_immutable_local_image_ids_required")
        docker.verify_local()
        images = {role: docker.image(value, web=role != "caddy") for role, value in values.items()}
        result["images"] = images
        with tempfile.TemporaryDirectory(prefix=f"{project}-", dir="/private/tmp") as directory:
            scratch = Path(directory)
            # The isolated proxy runs as an unprivileged UID and mounts these
            # public build assets read-only. No private config is placed here.
            scratch.chmod(0o755)
            may_create = True
            try:
                docker.check_caddy_image(images["caddy"]["id"])
                exercise(docker, images, scratch, result)
            finally:
                prior_term = signal.signal(signal.SIGTERM, signal.SIG_IGN)
                prior_int = signal.signal(signal.SIGINT, signal.SIG_IGN)
                try:
                    result["cleanup"] = docker.cleanup()
                finally:
                    signal.signal(signal.SIGINT, prior_int)
                    signal.signal(signal.SIGTERM, prior_term)
        require(result["cleanup"]["verified_empty"], "rehearsal_cleanup_incomplete")
        result["status"] = "passed"
    except KeyboardInterrupt:
        result["code"] = "rehearsal_interrupted"
    except Refusal as error:
        result["code"] = str(error)
    except (OSError, KeyError, ValueError):
        result["code"] = "rehearsal_io_or_invalid_runtime_response"
    if may_create and not result.get("cleanup", {}).get("verified_empty"):
        result["status"] = "failed"
        result["code"] = "rehearsal_cleanup_incomplete"
    result["wall_ms"] = round(1000 * (time.monotonic() - started))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupted)
    sys.exit(main())
