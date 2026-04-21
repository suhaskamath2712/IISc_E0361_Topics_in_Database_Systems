#!/usr/bin/env python3

"""Read a .sql file, run each query on MonetDB, print time taken per query.

This mirrors the behavior of `postgres_benchmark.py` as closely as practical:
- Splits the SQL file into individual statements (semicolon-aware, respects quotes/comments)
- Extracts Query ID comments ("Query ID: TPCH1") when present
- Measures wall-clock time per statement (execute + optional fetch)
- Emits CSV rows: query_id, wall_s, rows, ok, error

Notes about timeouts:
- MonetDB does not have a universally supported SQL-level per-statement timeout like Postgres.
- This script provides a *client-side* timeout (--client-timeout-ms). On timeout, the
  client raises an error and closes the connection. The server-side query may continue.

Config:
- Uses an INI file with a [monetdb] section. See `monetdb_config.example.ini`.
"""

from __future__ import annotations

import argparse
import configparser
import csv
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple


_QUERY_ID_RE = re.compile(r"(?im)^[ \t]*(?:--|/\*)[ \t]*Query[ \t]*ID[ \t]*:[ \t]*([^\s*]+)")


@dataclass(frozen=True)
class Query:
	query_id: str
	sql: str


def _as_int(s: Optional[str], *, field: str) -> Optional[int]:
	if s is None:
		return None
	s2 = s.strip()
	if not s2:
		return None
	try:
		return int(s2)
	except ValueError as e:
		raise ValueError(f"Invalid integer for {field}: {s!r}") from e


def _as_bool(s: Optional[str], *, field: str) -> Optional[bool]:
	if s is None:
		return None
	s2 = s.strip()
	if not s2:
		return None
	if s2.lower() in ("1", "true", "t", "yes", "y", "on"):
		return True
	if s2.lower() in ("0", "false", "f", "no", "n", "off"):
		return False
	raise ValueError(f"Invalid boolean for {field}: {s!r}")


def load_monetdb_conn_params(config_path: str) -> Dict[str, object]:
	"""Load MonetDB connection parameters from an INI file.

	Expected format:
		[monetdb]
		hostname = localhost
		port = 50000
		database = tpch
		username = monetdb
		password = monetdb
		autocommit = true

	Environment variables (if set) override config values:
		MONETDB_HOSTNAME, MONETDB_PORT, MONETDB_DATABASE, MONETDB_USERNAME, MONETDB_PASSWORD
	"""

	cp = configparser.ConfigParser()
	read_files = cp.read(config_path)
	if not read_files:
		raise FileNotFoundError(
			f"Could not read config file {config_path!r}. "
			"Create it (see monetdb_config.example.ini) or pass --config PATH."
		)

	if "monetdb" not in cp:
		raise KeyError(f"Config file {config_path!r} is missing required [monetdb] section")

	sec = cp["monetdb"]
	params: Dict[str, object] = {}

	# pymonetdb uses these keywords.
	hostname = sec.get("hostname") or sec.get("host")
	if hostname:
		params["hostname"] = hostname
	port = _as_int(sec.get("port"), field="port")
	if port is not None:
		params["port"] = port
	database = sec.get("database") or sec.get("dbname")
	if database:
		params["database"] = database
	username = sec.get("username") or sec.get("user")
	if username:
		params["username"] = username
	password = sec.get("password")
	if password:
		params["password"] = password
	autocommit = _as_bool(sec.get("autocommit"), field="autocommit")
	if autocommit is not None:
		params["autocommit"] = autocommit

	# Env overrides
	env_overrides = {
		"MONETDB_HOSTNAME": ("hostname", str),
		"MONETDB_PORT": ("port", int),
		"MONETDB_DATABASE": ("database", str),
		"MONETDB_USERNAME": ("username", str),
		"MONETDB_PASSWORD": ("password", str),
	}
	for env, (key, caster) in env_overrides.items():
		val = os.environ.get(env)
		if val is None or not val.strip():
			continue
		params[key] = caster(val.strip())

	missing = [k for k in ("hostname", "port", "database", "username") if not params.get(k)]
	if missing:
		raise ValueError(
			"Missing required connection values: "
			+ ", ".join(missing)
			+ f". Please fill them in {config_path!r} under [monetdb]."
		)

	# default autocommit to True for benchmarking
	params.setdefault("autocommit", True)
	return params


def split_sql_statements(sql_text: str) -> List[str]:
	"""Split SQL text on semicolons that are not inside quotes/comments.

	Conservative splitter supporting:
	- 'single quotes'
	- "double quotes"
	- -- line comments
	- /* block comments */
	- PostgreSQL dollar-quoted strings: $$...$$ or $tag$...$tag$

	(Kept identical to the Postgres benchmark splitter for consistency.)
	"""

	chunks: List[str] = []
	n = len(sql_text)

	in_single = False
	in_double = False
	in_line_comment = False
	in_block_comment = False
	dollar_tag: Optional[str] = None

	i = 0
	start = 0

	def startswith_at(s: str, idx: int) -> bool:
		return sql_text.startswith(s, idx)

	while i < n:
		ch = sql_text[i]

		if in_line_comment:
			if ch == "\n":
				in_line_comment = False
			i += 1
			continue

		if in_block_comment:
			if startswith_at("*/", i):
				in_block_comment = False
				i += 2
			else:
				i += 1
			continue

		if dollar_tag is not None:
			if sql_text.startswith(dollar_tag, i):
				i += len(dollar_tag)
				dollar_tag = None
			else:
				i += 1
			continue

		if in_single:
			if ch == "'":
				if i + 1 < n and sql_text[i + 1] == "'":
					i += 2
				else:
					in_single = False
					i += 1
			else:
				i += 1
			continue

		if in_double:
			if ch == '"':
				if i + 1 < n and sql_text[i + 1] == '"':
					i += 2
				else:
					in_double = False
					i += 1
			else:
				i += 1
			continue

		if startswith_at("--", i):
			in_line_comment = True
			i += 2
			continue
		if startswith_at("/*", i):
			in_block_comment = True
			i += 2
			continue

		if ch == "'":
			in_single = True
			i += 1
			continue
		if ch == '"':
			in_double = True
			i += 1
			continue

		if ch == "$":
			j = i + 1
			while j < n and sql_text[j] != "$" and (sql_text[j].isalnum() or sql_text[j] == "_"):
				j += 1
			if j < n and sql_text[j] == "$":
				dollar_tag = sql_text[i : j + 1]
				i = j + 1
				continue

		if ch == ";":
			end = i + 1
			chunk = sql_text[start:end]
			chunks.append(chunk)
			start = end
			i += 1
			continue

		i += 1

	if start < n:
		tail = sql_text[start:n]
		if tail.strip():
			chunks.append(tail)

	if not chunks and sql_text.strip():
		chunks = [sql_text]

	return chunks


def extract_query_id(sql_chunk: str) -> Optional[str]:
	m = _QUERY_ID_RE.search(sql_chunk)
	if not m:
		return None
	return m.group(1).strip()


def parse_queries_from_file(sql_path: str) -> List[Query]:
	with open(sql_path, "r", encoding="utf-8") as f:
		sql_text = f.read()

	chunks = split_sql_statements(sql_text)

	queries: List[Query] = []
	auto_idx = 1
	for chunk in chunks:
		body = chunk.strip()
		if not body:
			continue

		qid = extract_query_id(body)
		if not qid:
			qid = f"Q{auto_idx}"
			auto_idx += 1

		queries.append(Query(query_id=qid, sql=body))

	return queries


def execute_and_time(cur, sql_text: str, *, fetch: bool, fetch_batch: int) -> Tuple[float, Optional[int]]:
	"""Execute a statement and return (wall_time_seconds, rows_or_None)."""

	t0 = time.perf_counter()
	cur.execute(sql_text)

	rows: Optional[int] = None
	if fetch and getattr(cur, "description", None) is not None:
		cnt = 0
		while True:
			batch = cur.fetchmany(fetch_batch)
			if not batch:
				break
			cnt += len(batch)
		rows = cnt

	t1 = time.perf_counter()
	return (t1 - t0, rows)


def build_arg_parser() -> argparse.ArgumentParser:
	p = argparse.ArgumentParser(description="Time each query in a .sql file on MonetDB")
	default_cfg = str(Path(__file__).resolve().parent / "db_config.ini")
	p.add_argument(
		"--config",
		default=default_cfg,
		help=(
			"Path to INI config file containing MonetDB connection params under [monetdb] "
			f"(default: {default_cfg})"
		),
	)
	p.add_argument("--sql-file", default="tpch.sql", help="Path to .sql file")
	p.add_argument("--warmup", type=int, default=0, help="Warmup runs per query (default: 0)")
	p.add_argument(
		"--no-fetch",
		action="store_true",
		help="Do not fetch result rows (faster client-side, but may undercount true runtime)",
	)
	p.add_argument(
		"--fetch-batch",
		type=int,
		default=10_000,
		help="Rows to fetch per batch when fetching results (default: 10000)",
	)
	p.add_argument(
		"--client-timeout-ms",
		type=int,
		default=0,
		help=(
			"Client-side timeout for execute+fetch per query in milliseconds (0 disables). "
			"On timeout the connection is closed; the server-side query may continue."
		),
	)
	p.add_argument(
		"--only",
		default=None,
		help="Comma-separated Query IDs to run (e.g., TPCH1,TPCH6)",
	)
	p.add_argument(
		"--skip",
		default=None,
		help="Comma-separated Query IDs to skip",
	)
	return p


class _Timeout:
	"""Unix-only per-query wall-clock timeout using signals."""

	def __init__(self, timeout_ms: int):
		self.timeout_ms = timeout_ms
		self._enabled = timeout_ms > 0
		self._old_handler = None

	def __enter__(self):
		if not self._enabled:
			return self
		# Only works reliably in main thread on Unix.
		import signal

		def _handler(signum, frame):  # pragma: no cover
			raise TimeoutError(f"Timed out after {self.timeout_ms} ms")

		self._old_handler = signal.signal(signal.SIGALRM, _handler)
		signal.setitimer(signal.ITIMER_REAL, self.timeout_ms / 1000.0)
		return self

	def __exit__(self, exc_type, exc, tb):
		if not self._enabled:
			return False
		import signal

		signal.setitimer(signal.ITIMER_REAL, 0)
		if self._old_handler is not None:
			signal.signal(signal.SIGALRM, self._old_handler)
		return False


def main(argv: Sequence[str]) -> int:
	p = build_arg_parser()
	args = p.parse_args(list(argv))

	# Lazy import so `--help` works even when dependency isn't installed.
	try:
		import pymonetdb  # type: ignore
	except Exception as e:  # pragma: no cover
		print(
			"pymonetdb is required but could not be imported. "
			"Install it (e.g., pip install pymonetdb) and retry.\n"
			f"Import error: {e}",
			file=sys.stderr,
		)
		return 2

	config_path = args.config
	if not os.path.isabs(config_path):
		config_path = os.path.join(os.getcwd(), config_path)
	config_path = str(Path(config_path))
	try:
		conn_params = load_monetdb_conn_params(config_path)
	except Exception as e:
		print(f"Error loading MonetDB config: {e}", file=sys.stderr)
		return 2

	sql_file = args.sql_file
	if not os.path.isabs(sql_file):
		sql_file = os.path.join(os.getcwd(), sql_file)
	if not os.path.exists(sql_file):
		print(f"Error: SQL file not found: {sql_file}", file=sys.stderr)
		return 2

	queries = parse_queries_from_file(sql_file)
	if not queries:
		print(f"No queries found in {sql_file}", file=sys.stderr)
		return 2

	only: Optional[set[str]] = None
	if args.only:
		only = {s.strip() for s in args.only.split(",") if s.strip()}
	skip: set[str] = set()
	if args.skip:
		skip = {s.strip() for s in args.skip.split(",") if s.strip()}

	# Connect
	try:
		conn = pymonetdb.connect(**conn_params)
	except Exception as e:
		print(f"Error connecting to MonetDB using {config_path}: {e}", file=sys.stderr)
		return 2

	try:
		cur = conn.cursor()

		# Keep stdout CSV-clean; send any metadata to stderr.
		print(f"SQL file: {sql_file}", file=sys.stderr)
		hostname = conn_params.get("hostname", "")
		port = conn_params.get("port", "")
		database = conn_params.get("database", "")
		username = conn_params.get("username", "")
		print(f"DB: {username}@{hostname}:{port}/{database}", file=sys.stderr)
		print(f"Config: {config_path}", file=sys.stderr)
		if args.client_timeout_ms and args.client_timeout_ms > 0:
			print(f"client_timeout: {int(args.client_timeout_ms)} ms", file=sys.stderr)
		if only is not None:
			print(f"Filter: only={sorted(only)}", file=sys.stderr)
		if skip:
			print(f"Filter: skip={sorted(skip)}", file=sys.stderr)

		w = csv.writer(sys.stdout)
		w.writerow(["query_id", "wall_s", "rows", "ok", "error"])

		for q in queries:
			if only is not None and q.query_id not in only:
				continue
			if q.query_id in skip:
				continue

			# Warmups (ignored in output)
			for _ in range(max(0, args.warmup)):
				try:
					with _Timeout(int(args.client_timeout_ms)):
						execute_and_time(
							cur,
							q.sql,
							fetch=(not args.no_fetch),
							fetch_batch=int(args.fetch_batch),
						)
				except Exception:
					break

			try:
				with _Timeout(int(args.client_timeout_ms)):
					wall_s, rows = execute_and_time(
						cur,
						q.sql,
						fetch=(not args.no_fetch),
						fetch_batch=int(args.fetch_batch),
					)
				w.writerow([q.query_id, f"{wall_s:.6f}", "" if rows is None else rows, 1, ""])
			except Exception as e:
				w.writerow([q.query_id, "", "", 0, str(e)])

	finally:
		try:
			conn.close()
		except Exception:
			pass

	return 0


if __name__ == "__main__":
	raise SystemExit(main(sys.argv[1:]))
