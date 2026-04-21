#!/usr/bin/env python3

"""Read a .sql file, run each query on DuckDB, print time taken per query.

This mirrors the behavior of `postgres_benchmark.py` / `monetdb_benchmark.py`:
- Splits the SQL file into individual statements (semicolon-aware, respects quotes/comments)
- Extracts Query ID comments ("Query ID: TPCH1") when present
- Measures wall-clock time per statement (execute + optional fetch)
- Emits CSV rows: query_id, wall_s, rows, ok, error

DuckDB specifics:
- DuckDB is embedded; we connect to either an on-disk database file or `:memory:`.
- Optional client-side timeout is implemented by calling `conn.interrupt()` from a
  watchdog thread. (If interrupted, DuckDB raises an exception for that query.)

Config:
- Optionally uses an INI file with a [duckdb] section (see db_config.example.ini).
  All options can be overridden by CLI flags or environment variables.
"""

from __future__ import annotations

import argparse
import configparser
import csv
import os
import re
import sys
import threading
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


def load_duckdb_config(config_path: str) -> Dict[str, object]:
	"""Load DuckDB configuration from an INI file.

	Expected format:
		[duckdb]
		database = /path/to/tpch.duckdb   # or :memory:
		read_only = false
		threads = 4
		memory_limit = 8GB
		temp_directory = /tmp/duckdb-tmp

	Environment variables (if set) override config values:
		DUCKDB_DATABASE, DUCKDB_READ_ONLY, DUCKDB_THREADS, DUCKDB_MEMORY_LIMIT, DUCKDB_TEMP_DIRECTORY
	"""

	cp = configparser.ConfigParser()
	read_files = cp.read(config_path)
	if not read_files:
		raise FileNotFoundError(
			f"Could not read config file {config_path!r}. "
			"Create it (see db_config.example.ini) or pass --config PATH."
		)

	if "duckdb" not in cp:
		return {}

	sec = cp["duckdb"]
	out: Dict[str, object] = {}

	database = sec.get("database") or sec.get("dbname")
	if database:
		out["database"] = database

	read_only = _as_bool(sec.get("read_only"), field="read_only")
	if read_only is not None:
		out["read_only"] = read_only

	threads = _as_int(sec.get("threads"), field="threads")
	if threads is not None:
		out["threads"] = threads

	memory_limit = sec.get("memory_limit")
	if memory_limit and memory_limit.strip():
		out["memory_limit"] = memory_limit.strip()

	temp_directory = sec.get("temp_directory")
	if temp_directory and temp_directory.strip():
		out["temp_directory"] = temp_directory.strip()

	# Env overrides
	env_overrides = {
		"DUCKDB_DATABASE": ("database", str),
		"DUCKDB_READ_ONLY": ("read_only", lambda s: bool(_as_bool(s, field="DUCKDB_READ_ONLY"))),
		"DUCKDB_THREADS": ("threads", int),
		"DUCKDB_MEMORY_LIMIT": ("memory_limit", str),
		"DUCKDB_TEMP_DIRECTORY": ("temp_directory", str),
	}
	for env, (key, caster) in env_overrides.items():
		val = os.environ.get(env)
		if val is None or not val.strip():
			continue
		out[key] = caster(val.strip())

	return out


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


def apply_positional_params(sql_text: str, params: Dict[int, str]) -> str:
	"""Replace occurrences of :1, :2, ... with provided SQL snippets."""

	out = sql_text
	for k in sorted(params.keys(), reverse=True):
		out = out.replace(f":{k}", params[k])
	return out


def parse_param_args(param_args: Sequence[str]) -> Dict[int, str]:
	out: Dict[int, str] = {}
	for item in param_args:
		if "=" not in item:
			raise SystemExit(f"Invalid --param {item!r}; expected N=SQL")
		k_str, v = item.split("=", 1)
		try:
			k = int(k_str)
		except ValueError:
			raise SystemExit(f"Invalid --param key {k_str!r}; expected integer N")
		out[k] = v
	return out


class _InterruptTimeout:
	"""Client-side timeout using DuckDB's `interrupt()` from a watchdog thread."""

	def __init__(self, conn, timeout_ms: int):
		self.conn = conn
		self.timeout_ms = timeout_ms
		self._enabled = timeout_ms > 0
		self._done = threading.Event()
		self.did_interrupt = False
		self._thread: Optional[threading.Thread] = None

	def __enter__(self):
		if not self._enabled:
			return self

		def _watchdog():
			if self._done.wait(self.timeout_ms / 1000.0):
				return
			try:
				self.did_interrupt = True
				self.conn.interrupt()
			except Exception:
				# Best-effort.
				pass

		self._thread = threading.Thread(target=_watchdog, daemon=True)
		self._thread.start()
		return self

	def __exit__(self, exc_type, exc, tb):
		if not self._enabled:
			return False
		self._done.set()
		# Don't block too long in case the watchdog is stuck for any reason.
		if self._thread is not None:
			self._thread.join(timeout=0.1)
		return False


def execute_and_time(conn, sql_text: str, *, fetch: bool, fetch_batch: int, timeout_ms: int) -> Tuple[float, Optional[int]]:
	"""Execute a statement and return (wall_time_seconds, rows_or_None)."""

	t0 = time.perf_counter()

	rows: Optional[int] = None
	with _InterruptTimeout(conn, timeout_ms) as to:
		conn.execute(sql_text)
		if fetch and getattr(conn, "description", None) is not None:
			cnt = 0
			while True:
				batch = conn.fetchmany(fetch_batch)
				if not batch:
					break
				cnt += len(batch)
			rows = cnt

	t1 = time.perf_counter()
	# If an interrupt happened, the execute/fetch would typically raise; this is
	# just a safeguard in case it doesn't.
	if timeout_ms > 0 and "to" in locals() and to.did_interrupt:
		raise TimeoutError(f"Timed out after {timeout_ms} ms")
	return (t1 - t0, rows)


def build_arg_parser() -> argparse.ArgumentParser:
	p = argparse.ArgumentParser(description="Time each query in a .sql file on DuckDB")
	default_cfg = str(Path(__file__).resolve().parent / "db_config.ini")
	p.add_argument(
		"--config",
		default=default_cfg,
		help=(
			"Path to INI config file optionally containing a [duckdb] section "
			f"(default: {default_cfg})"
		),
	)
	p.add_argument(
		"--database",
		default=None,
		help="DuckDB database path (or :memory:). Overrides config/env.",
	)
	p.add_argument(
		"--read-only",
		action="store_true",
		help="Open the DuckDB database in read-only mode (overrides config/env)",
	)
	p.add_argument(
		"--threads",
		type=int,
		default=0,
		help="Set DuckDB PRAGMA threads=N (0 means leave default)",
	)
	p.add_argument(
		"--memory-limit",
		default="",
		help="Set DuckDB memory limit (e.g., 8GB). Empty means leave default",
	)
	p.add_argument(
		"--temp-directory",
		default="",
		help="Set DuckDB temp directory (empty means leave default)",
	)
	p.add_argument("--sql-file", default="tpch.sql", help="Path to .sql file")
	p.add_argument(
		"--init-sql-file",
		default=None,
		help="Optional .sql file to execute once before benchmarking (e.g., schema/load)",
	)
	p.add_argument(
		"--init-sql",
		action="append",
		default=[],
		help="Optional SQL statement to execute once before benchmarking (repeatable)",
	)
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
		help="Client-side timeout per query in milliseconds (0 disables)",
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
	p.add_argument(
		"--param",
		action="append",
		default=[],
		metavar="N=SQL",
		help="Replace placeholders :N with SQL snippet (repeatable). Example: --param 1=15 --param 3='EUROPE'",
	)
	return p


def _abs_path(p: str) -> str:
	if os.path.isabs(p):
		return str(Path(p))
	return str(Path(os.path.join(os.getcwd(), p)))


def main(argv: Sequence[str]) -> int:
	p = build_arg_parser()
	args = p.parse_args(list(argv))

	# Lazy import so `--help` works even when dependency isn't installed.
	try:
		import duckdb  # type: ignore
	except Exception as e:  # pragma: no cover
		print(
			"duckdb is required but could not be imported. "
			"Install it (e.g., pip install duckdb) and retry.\n"
			f"Import error: {e}",
			file=sys.stderr,
		)
		return 2

	config_path = _abs_path(args.config)
	duck_cfg: Dict[str, object] = {}
	try:
		duck_cfg = load_duckdb_config(config_path)
	except FileNotFoundError as e:
		# Keep the script usable without config. Only warn.
		print(f"Warning: {e}", file=sys.stderr)
		duck_cfg = {}
	except Exception as e:
		print(f"Error loading DuckDB config: {e}", file=sys.stderr)
		return 2

	database = args.database or str(duck_cfg.get("database") or ":memory:")
	read_only = bool(args.read_only or duck_cfg.get("read_only", False))

	sql_file = _abs_path(args.sql_file)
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

	param_map = parse_param_args(args.param)

	# Connect
	try:
		conn = duckdb.connect(database=database, read_only=read_only)
	except Exception as e:
		print(f"Error connecting to DuckDB database {database!r}: {e}", file=sys.stderr)
		return 2

	try:
		# Apply session settings (CLI overrides config).
		threads = int(args.threads) if args.threads and args.threads > 0 else _as_int(str(duck_cfg.get("threads")) if "threads" in duck_cfg else None, field="threads")
		memory_limit = args.memory_limit.strip() or str(duck_cfg.get("memory_limit") or "").strip()
		temp_directory = args.temp_directory.strip() or str(duck_cfg.get("temp_directory") or "").strip()

		if threads is not None and threads > 0:
			conn.execute(f"PRAGMA threads={int(threads)}")
		if memory_limit:
			# DuckDB accepts values like '1GB', '500MB'.
			conn.execute(f"PRAGMA memory_limit='{memory_limit}'")
		if temp_directory:
			conn.execute(f"PRAGMA temp_directory='{temp_directory}'")

		# Metadata to stderr so stdout stays CSV-only.
		print(f"SQL file: {sql_file}", file=sys.stderr)
		print(f"DuckDB database: {database} (read_only={read_only})", file=sys.stderr)
		print(f"Config: {config_path}", file=sys.stderr)
		if threads is not None and threads > 0:
			print(f"threads: {int(threads)}", file=sys.stderr)
		if memory_limit:
			print(f"memory_limit: {memory_limit}", file=sys.stderr)
		if temp_directory:
			print(f"temp_directory: {temp_directory}", file=sys.stderr)
		if args.client_timeout_ms and args.client_timeout_ms > 0:
			print(f"client_timeout: {int(args.client_timeout_ms)} ms", file=sys.stderr)
		if only is not None:
			print(f"Filter: only={sorted(only)}", file=sys.stderr)
		if skip:
			print(f"Filter: skip={sorted(skip)}", file=sys.stderr)

		# Optional init SQL
		if args.init_sql_file:
			init_path = _abs_path(args.init_sql_file)
			if not os.path.exists(init_path):
				print(f"Error: init SQL file not found: {init_path}", file=sys.stderr)
				return 2
			for q in parse_queries_from_file(init_path):
				conn.execute(q.sql)
		if args.init_sql:
			for stmt in args.init_sql:
				if stmt and stmt.strip():
					conn.execute(stmt)

		w = csv.writer(sys.stdout)
		w.writerow(["query_id", "wall_s", "rows", "ok", "error"])

		for q in queries:
			if only is not None and q.query_id not in only:
				continue
			if q.query_id in skip:
				continue

			sql_to_run = apply_positional_params(q.sql, param_map)

			# Warmups (ignored in output)
			for _ in range(max(0, args.warmup)):
				try:
					execute_and_time(
						conn,
						sql_to_run,
						fetch=(not args.no_fetch),
						fetch_batch=int(args.fetch_batch),
						timeout_ms=int(args.client_timeout_ms),
					)
				except Exception:
					break

			try:
				wall_s, rows = execute_and_time(
					conn,
					sql_to_run,
					fetch=(not args.no_fetch),
					fetch_batch=int(args.fetch_batch),
					timeout_ms=int(args.client_timeout_ms),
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
