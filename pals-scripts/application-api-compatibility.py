#!/usr/bin/env python3
"""Compare the production DB pool defaults from two Git revisions on local PostgreSQL.

Run with the API lockfile's psycopg[binary] and psycopg-pool installed. Pass
the directory containing initdb and pg_ctl. The database is temporary and
accepts connections only through an owner-only Unix socket. The JSON records
local SQL timings, not HTTP/API, Aurora, or release qualification evidence.
"""

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from importlib.metadata import version
from importlib.util import module_from_spec, spec_from_file_location
from math import ceil
from pathlib import Path
from statistics import median
from time import monotonic, perf_counter, sleep

import psycopg
import tomllib
from psycopg.conninfo import make_conninfo

POOL_MODULE = "app/infrastructure/db_pool.py"
DEPENDENCIES = ("psycopg", "psycopg-binary", "psycopg-pool")
OPERATIONS = 64
CONCURRENT_CLIENTS = 8


def output(*command):
    result = subprocess.run(command, capture_output=True, check=False, timeout=40)
    if result.returncode:
        diagnostic = result.stderr.decode().strip() or result.stdout.decode().strip()
        raise RuntimeError(f"{Path(command[0]).name} exited {result.returncode}: {diagnostic}")
    return result.stdout


def source(repo, revision):
    commit = output("git", "-C", repo, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
    commit = commit.decode().strip()
    git_show = ("git", "-C", repo, "show")
    lock = output(*git_show, f"{commit}:uv.lock")
    expected = {
        package["name"]: package["version"]
        for package in tomllib.loads(lock.decode())["package"]
        if package["name"] in DEPENDENCIES
    }
    actual = {name: version(name) for name in DEPENDENCIES}
    if expected != actual or psycopg.pq.__impl__ != "binary":
        raise RuntimeError(f"{commit}: use the locked binary PostgreSQL dependencies: {expected}")
    module = output(*git_show, f"{commit}:{POOL_MODULE}")
    return {"commit": commit, "module_sha256": sha256(module).hexdigest(), "lock_sha256": sha256(lock).hexdigest()}, module


@contextmanager
def temporary_database(pg_bin):
    with tempfile.TemporaryDirectory(prefix="pals-pg-", dir="/tmp") as directory:
        data = Path(directory) / "d"
        pg_ctl = (pg_bin / "pg_ctl", "-D", data, "-w", "-t", "30")
        output(pg_bin / "initdb", "-D", data, "-U", "pals_pool_probe", "--auth-local=trust", "--auth-host=reject",
               "--no-locale", "--encoding=UTF8")
        options = shlex.join(["-k", directory, "-c", "listen_addresses=", "-c", "unix_socket_permissions=0700"])
        try:
            output(*pg_ctl, "-l", Path(directory) / "db.log", "-o", options, "start")
            yield make_conninfo(host=directory, dbname="postgres", user="pals_pool_probe", sslmode="disable")
        except RuntimeError:
            log = Path(directory) / "db.log"
            if log.exists():
                print(log.read_text(), file=sys.stderr, end="")
            raise
        finally:
            if (data / "postmaster.pid").exists():
                output(*pg_ctl, "-m", "fast", "stop")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def workload(pool, dsn, clients):
    def query(_):
        start = perf_counter()
        with pool.connect(dsn) as connection:
            pid, _ = connection.execute("SELECT pg_backend_pid(), pg_sleep(0.005)").fetchone()
        return pid, (perf_counter() - start) * 1000

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=clients) as executor:
        results = list(executor.map(query, range(OPERATIONS)))
    elapsed = perf_counter() - start
    times = sorted(duration for _, duration in results)
    return {
        "observed_backend_count": len({pid for pid, _ in results}),
        "elapsed_ms": round(elapsed * 1000, 2),
        "operation_p50_ms": round(median(times), 2),
        "operation_p95_ms": round(times[ceil(0.95 * len(times)) - 1], 2),
    }


def verify_transactions(pool, dsn):
    with pool.connect(dsn) as connection:
        connection.execute("INSERT INTO pool_probe (id) VALUES (1)")

    class AbortProbe(Exception):
        pass

    try:
        with pool.connect(dsn) as connection:
            connection.execute("INSERT INTO pool_probe (id) VALUES (2)")
            raise AbortProbe
    except AbortProbe:
        pass
    with psycopg.connect(dsn) as connection:
        require(connection.execute("SELECT id FROM pool_probe ORDER BY id").fetchall() == [(1,)],
                "commit/rollback readback differs")
        connection.execute("TRUNCATE pool_probe")


def verify_shutdown(dsn, application_name):
    with psycopg.connect(dsn, autocommit=True) as observer:
        deadline = monotonic() + 5
        while monotonic() < deadline:
            count = observer.execute("SELECT count(*) FROM pg_stat_activity WHERE application_name = %s",
                                     (application_name,)).fetchone()[0]
            if count == 0:
                return
            sleep(0.05)
    raise RuntimeError("probe connections remain after close_all")


def load_pool(label, source_code):
    with tempfile.TemporaryDirectory(prefix="pals-pool-source-") as directory:
        module_file = Path(directory) / "db_pool.py"
        module_file.write_bytes(source_code)
        spec = spec_from_file_location(f"pals_pool_probe_{label}", module_file)
        if spec is None or spec.loader is None:
            raise RuntimeError("could not import the pinned pool module")
        pool = module_from_spec(spec)
        sys.modules[spec.name] = pool
        spec.loader.exec_module(pool)
    return pool


def verify_override(pool, dsn, enabled):
    require(pool.start().enabled == enabled, "explicit flag did not override the production default")
    connection_type = pool.PooledConnection if enabled else psycopg.Connection
    with pool.connect(dsn) as connection:
        require(type(connection) is connection_type, "connection type differs from flag")
        require(connection.execute("SELECT 1").fetchone() == (1,), "explicit flag query failed")


def compare_revision(dsn, label, source_info, source_code, expected_enabled):
    pool = load_pool(label, source_code)
    config = pool.start()
    try:
        require(config.enabled == expected_enabled, f"{label}: unexpected production pool default")
        tagged_dsn = make_conninfo(dsn, application_name=pool.__name__)
        serial = workload(pool, tagged_dsn, 1)
        concurrent = workload(pool, tagged_dsn, CONCURRENT_CLIENTS)
        expected_count = config.max_size if config.enabled else OPERATIONS
        for case in (serial, concurrent):
            count = case["observed_backend_count"]
            require(count <= expected_count if config.enabled else count == expected_count,
                    f"{label}: observed backend count differs from expected connection behavior")
        verify_transactions(pool, tagged_dsn)
    finally:
        pool.close_all()
    verify_shutdown(dsn, pool.__name__)
    override = not expected_enabled
    os.environ["PALS_DB_POOL_ENABLED"] = "true" if override else "false"
    try:
        verify_override(pool, tagged_dsn, override)
    finally:
        pool.close_all()
        del os.environ["PALS_DB_POOL_ENABLED"]
    verify_shutdown(dsn, pool.__name__)
    return {**source_info, "pool_default_enabled": config.enabled, "serial": serial, "concurrent": concurrent,
            "commit_rollback_verified": True, "shutdown_verified": True, "explicit_override_enabled": override}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-repo", type=Path, required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--postgres-bin", type=Path, required=True)
    args = parser.parse_args()
    baseline = source(args.api_repo, args.baseline)
    candidate = source(args.api_repo, args.candidate)
    for key in tuple(os.environ):
        if key.startswith(("PG", "PALS_DB_POOL_")):
            del os.environ[key]
    os.environ["PALS_ENV"] = "prod"
    with temporary_database(args.postgres_bin.resolve()) as dsn:
        with psycopg.connect(dsn) as connection:
            postgres_version = connection.info.server_version
            require(connection.execute("SELECT inet_server_addr()").fetchone() == (None,), "expected a Unix socket")
            require(connection.execute("SHOW listen_addresses").fetchone() == ("",), "expected no TCP listener")
            connection.execute("CREATE TABLE pool_probe (id int PRIMARY KEY)")
        report = {
            "scope": "isolated_local_postgresql_db_pool_module",
            "postgres_server_version": postgres_version,
            "python": sys.version.split()[0],
            "dependencies": {name: version(name) for name in DEPENDENCIES},
            "workload": {"operations_per_case": OPERATIONS, "concurrent_clients": CONCURRENT_CLIENTS,
                         "query_delay_ms": 5, "order": ["baseline", "candidate"],
                         "case_order": ["serial", "concurrent"]},
            "baseline": compare_revision(dsn, "baseline", *baseline, expected_enabled=False),
            "candidate": compare_revision(dsn, "candidate", *candidate, expected_enabled=True),
        }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
