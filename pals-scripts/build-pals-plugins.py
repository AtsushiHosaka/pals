#!/usr/bin/env python3
"""Build explicit host packages with shared skills; never register or publish them."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = ROOT / "pals-plugins"
MCP_URL = "https://api.palschat.site/mcp"
HOSTS = {
    "chatgpt": ("plugin.json", "mcp.json", ".zip"),
    "claude": (".claude-plugin/plugin.json", ".mcp.json", ".plugin"),
}


def package_files(host: str) -> dict[str, bytes]:
    source = PLUGIN_ROOT / host
    files: dict[str, bytes] = {}
    for base, prefix in ((source, ""), (PLUGIN_ROOT / "skills", "skills/")):
        if not base.is_dir() or base.is_symlink():
            raise ValueError(f"Missing regular package directory: {base}")
        for path in sorted(base.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"Symlink cannot be bundled: {path}")
            if path.is_dir():
                continue
            if not path.is_file():
                raise ValueError(f"Non-regular package file: {path}")
            name = prefix + path.relative_to(base).as_posix()
            if name in files:
                raise ValueError(f"Duplicate package member: {name}")
            if path.suffix not in {".json", ".md", ".yaml", ".svg", ".png"}:
                raise ValueError(f"Unexpected package file: {name}")
            if any(part in {"__pycache__", ".git", ".env"} for part in path.parts):
                raise ValueError(f"Private/generated package file: {name}")
            files[name] = path.read_bytes()
    manifest_name, mcp_name, _ = HOSTS[host]
    manifest = json.loads(files[manifest_name])
    if manifest.get("name") != "pals-math":
        raise ValueError("Unexpected plugin identity")
    if manifest.get("version") != "0.1.0":
        raise ValueError("Unexpected plugin version")
    servers = json.loads(files[mcp_name])["mcpServers"]
    if set(servers) != {"pals"} or servers["pals"].get("url") != MCP_URL:
        raise ValueError("Unexpected remote MCP dependency")
    server = servers["pals"]
    expected_transport = "streamable-http" if host == "chatgpt" else "http"
    if server.get("type") != expected_transport:
        raise ValueError("Unexpected host transport declaration")
    if set(server) - {"type", "url"}:
        raise ValueError("Only a host-managed remote dependency may be bundled")
    if "skills/pals-math/SKILL.md" not in files:
        raise ValueError("Missing shared skill")
    return files


def build(host: str, output_dir: Path) -> dict[str, object]:
    files = package_files(host)
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"pals-{host}-0.1.0{HOSTS[host][2]}"
    # Exclusive creation preserves previous builds, even when their name matches.
    with (
        output.open("xb") as handle,
        zipfile.ZipFile(handle, "w", compression=zipfile.ZIP_DEFLATED) as archive,
    ):
        for name, content in sorted(files.items()):
            entry = zipfile.ZipInfo(name, date_time=(2026, 10, 4, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content)
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(files):
            raise RuntimeError("Package integrity check failed")
        for name, content in files.items():
            if archive.read(name) != content:
                raise RuntimeError(f"Package content changed: {name}")
    return {
        "host": host,
        "path": str(output.resolve()),
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "files": len(files),
        "packaging_verified": True,
        "host_installation_verified": False,
        "oauth_connection_verified": False,
        "published": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", choices=[*HOSTS, "all"], default="all")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    hosts = HOSTS if args.host == "all" else [args.host]
    print(json.dumps([build(host, args.output_dir) for host in hosts], indent=2))


if __name__ == "__main__":
    main()
