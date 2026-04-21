#!/usr/bin/env python3

"""Read a .sql file, run each query on Postgres, print time taken per query."""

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


try:
	import psycopg2
except Exception as e:  # pragma: no cover
	psycopg2 = None  # type: ignore
	_PSYCOPG2_IMPORT_ERROR = e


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


def load_conn_params(config_path: str) -> Dict[str, object]:
	"""Load PostgreSQL connection parameters from an INI file.

	Expected format:
		[postgres]
		host = localhost
		port = 5432
		dbname = tpch
		user = postgres
		password = your_password
		sslmode = prefer

	Environment variables (if set) override the config values:
		PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD, PGSSLMODE
	"""

	cp = configparser.ConfigParser()
	read_files = cp.read(config_path)
	if not read_files:
		raise FileNotFoundError(
			f"Could not read config file {config_path!r}. "
			"Create it (see db_config.example.ini) or pass --config PATH."
		)

	if "postgres" not in cp:
		raise KeyError(f"Config file {config_path!r} is missing required [postgres] section")

	sec = cp["postgres"]

	params: Dict[str, object] = {}

	# Common libpq-style keys psycopg2 understands.
	if sec.get("host"):
		params["host"] = sec.get("host")
	if sec.get("dbname"):
		params["dbname"] = sec.get("dbname")
	elif sec.get("database"):
		params["dbname"] = sec.get("database")
	if sec.get("user"):
		params["user"] = sec.get("user")
	if sec.get("password"):
		params["password"] = sec.get("password")
	port = _as_int(sec.get("port"), field="port")
	if port is not None:
		params["port"] = port
	if sec.get("sslmode"):
		params["sslmode"] = sec.get("sslmode")
	connect_timeout = _as_int(sec.get("connect_timeout"), field="connect_timeout")
	if connect_timeout is not None:
		params["connect_timeout"] = connect_timeout
	if sec.get("application_name"):
		params["application_name"] = sec.get("application_name")

	# Environment variable overrides (useful for CI or quick one-offs).
	env_overrides = {
		"PGHOST": ("host", str),
		"PGPORT": ("port", int),
		"PGDATABASE": ("dbname", str),
		"PGUSER": ("user", str),
		"PGPASSWORD": ("password", str),
		"PGSSLMODE": ("sslmode", str),
	}
	for env, (key, caster) in env_overrides.items():
		val = os.environ.get(env)
		if val is None or not val.strip():
			continue
		params[key] = caster(val.strip())

	# Basic validation: these are commonly required.
	missing = [k for k in ("host", "dbname", "user") if not params.get(k)]
	if missing:
		raise ValueError(
			"Missing required connection values: "
			+ ", ".join(missing)
			+ f". Please fill them in {config_path!r} under [postgres]."
		)

	return params

_QUERY_ID_RE = re.compile(r"(?im)^[ \t]*(?:--|/\*)[ \t]*Query[ \t]*ID[ \t]*:[ \t]*([^\s*]+)")


@dataclass(frozen=True)
class Query:
	query_id: str
	sql: str


def split_sql_statements(sql_text: str) -> List[str]:
	"""Split SQL text on semicolons that are not inside quotes/comments.

	Conservative splitter supporting:
	- 'single quotes'
	- "double quotes"
	- -- line comments
	- /* block comments */
	- Postgres dollar-quoted strings: $$...$$ or $tag$...$tag$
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

	# If there were no semicolons, keep the entire file as one statement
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
	"""Replace occurrences of :1, :2, ... with provided SQL snippets.

	This is simple textual replacement. The values should be valid SQL fragments
	(e.g., 15, 'EUROPE', date '1995-01-01').
	"""

	out = sql_text
	# Replace in descending order so :10 doesn't get partially replaced when replacing :1
	for k in sorted(params.keys(), reverse=True):
		out = out.replace(f":{k}", params[k])
	return out


def execute_and_time(cur, sql_text: str, fetch: bool = True) -> Tuple[float, Optional[int]]:
	"""Execute a statement and return (wall_time_seconds, rowcount_or_None)."""

	t0 = time.perf_counter()
	cur.execute(sql_text)

	rows: Optional[int] = None
	if fetch and cur.description is not None:
		# Stream results without storing them all in memory.
		cnt = 0
		while True:
			batch = cur.fetchmany(10_000)
			if not batch:
				break
			cnt += len(batch)
		rows = cnt

	t1 = time.perf_counter()
	return (t1 - t0, rows)


def build_arg_parser() -> argparse.ArgumentParser:
	p = argparse.ArgumentParser(description="Time each query in a .sql file on PostgreSQL")
	default_cfg = str(Path(__file__).resolve().parent / "db_config.ini")
	p.add_argument(
		"--config",
		default=default_cfg,
		help=(
			"Path to INI config file containing PostgreSQL connection params under [postgres] "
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
		"--statement-timeout-ms",
		type=int,
		default=0,
		help="Optional per-statement timeout in milliseconds (0 disables; default: 0)",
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


def main(argv: Sequence[str]) -> int:
	if psycopg2 is None:  # pragma: no cover
		print(
			"psycopg2 is required but could not be imported. "
			"Install it (e.g., pip install psycopg2-binary) and retry.\n"
			f"Import error: {_PSYCOPG2_IMPORT_ERROR}",
			file=sys.stderr,
		)
		return 2

	p = build_arg_parser()
	args = p.parse_args(list(argv))

	config_path = args.config
	if not os.path.isabs(config_path):
		config_path = os.path.join(os.getcwd(), config_path)
	config_path = str(Path(config_path))
	try:
		conn_params = load_conn_params(config_path)
	except Exception as e:
		print(f"Error loading DB config: {e}", file=sys.stderr)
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

	param_map = parse_param_args(args.param)

	try:
		conn = psycopg2.connect(**conn_params)
	except Exception as e:
		print(f"Error connecting to Postgres using {config_path}: {e}", file=sys.stderr)
		return 2
	conn.autocommit = True

	try:
		with conn.cursor() as cur:
			if args.statement_timeout_ms and args.statement_timeout_ms > 0:
				# Applies at session level; safe because this script uses a single connection.
				cur.execute(f"SET statement_timeout = {int(args.statement_timeout_ms)}")

			# Keep stdout CSV-clean; send any metadata to stderr.
			print(f"SQL file: {sql_file}", file=sys.stderr)
			user = conn_params.get("user", "")
			host = conn_params.get("host", "")
			port = conn_params.get("port", 5432)
			dbname = conn_params.get("dbname", "")
			print(f"DB: {user}@{host}:{port}/{dbname}", file=sys.stderr)
			print(f"Config: {config_path}", file=sys.stderr)
			if args.statement_timeout_ms and args.statement_timeout_ms > 0:
				print(f"statement_timeout: {int(args.statement_timeout_ms)} ms", file=sys.stderr)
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

				sql_to_run = apply_positional_params(q.sql, param_map)

				# Warmups (ignored in output)
				for _ in range(max(0, args.warmup)):
					try:
						execute_and_time(cur, sql_to_run, fetch=(not args.no_fetch))
					except Exception:
						break

				try:
					wall_s, rows = execute_and_time(cur, sql_to_run, fetch=(not args.no_fetch))
					w.writerow([q.query_id, f"{wall_s:.6f}", "" if rows is None else rows, 1, ""])
				except Exception as e:
					w.writerow([q.query_id, "", "", 0, str(e)])

	finally:
		conn.close()

	return 0


if __name__ == "__main__":
	raise SystemExit(main(sys.argv[1:]))
