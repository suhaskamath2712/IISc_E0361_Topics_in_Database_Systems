#!/usr/bin/env python3

"""Run two Postgres queries and check result equivalence (unordered, then ordered).

Flow:
  1) Read the config file
  2) Read the query files (from CLI args)
  3) Check the EXPLAIN total cost of both queries
  4) If either cost > 10,000,000: print a message and terminate
  5) Otherwise run both queries and collect all output rows
  6) Check unordered (multiset) equality
  7) If unordered passes, check ordered equality
"""

from __future__ import annotations

import argparse
import configparser
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, Optional, Tuple


try:
	import psycopg2
except Exception as e:  # pragma: no cover
	psycopg2 = None  # type: ignore
	_PSYCOPG2_IMPORT_ERROR = e


MAX_COST = 10_000_000


def _as_int(s: Optional[str]) -> Optional[int]:
	if s is None:
		return None
	s = s.strip()
	if not s:
		return None
	return int(s)


def load_conn_params(config_path: str) -> Dict[str, object]:
	cp = configparser.ConfigParser()
	if not cp.read(config_path):
		raise FileNotFoundError(f"Could not read config file: {config_path}")
	if "postgres" not in cp:
		raise KeyError(f"Missing [postgres] section in: {config_path}")
	sec = cp["postgres"]

	params: Dict[str, object] = {}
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
	port = _as_int(sec.get("port"))
	if port is not None:
		params["port"] = port
	if sec.get("sslmode"):
		params["sslmode"] = sec.get("sslmode")

	# Allow env overrides like the other scripts.
	for env, key, caster in (
		("PGHOST", "host", str),
		("PGPORT", "port", int),
		("PGDATABASE", "dbname", str),
		("PGUSER", "user", str),
		("PGPASSWORD", "password", str),
		("PGSSLMODE", "sslmode", str),
	):
		v = os.environ.get(env)
		if v and v.strip():
			params[key] = caster(v.strip())

	for k in ("host", "dbname", "user"):
		if not params.get(k):
			raise ValueError(f"Missing required Postgres config value: {k}")
	return params


def read_query_file(path: str) -> str:
	with open(path, "r", encoding="utf-8") as f:
		s = f.read().strip()
	return s[:-1].rstrip() if s.endswith(";") else s


def explain_total_cost(cur, sql_text: str) -> Optional[int]:
	cur.execute(f"EXPLAIN (FORMAT JSON) {sql_text}")
	row = cur.fetchone()
	if row is None:
		return None
	payload = row[0]
	obj = json.loads(payload) if isinstance(payload, str) else payload
	root = obj[0] if isinstance(obj, list) and obj else obj
	plan = root.get("Plan", root) if isinstance(root, dict) else {}
	cost = plan.get("Total Cost")
	return None if cost is None else int(math.ceil(float(cost)))


def freeze_row(row: Tuple[object, ...]) -> Tuple[object, ...]:
	# psycopg2 returns rows as tuples; most Postgres types are already hashable.
	# For odd/unhashable values, fall back to repr().
	out = []
	for v in row:
		try:
			hash(v)
			out.append(v)
		except Exception:
			out.append(repr(v))
	return tuple(out)


def main(argv: list[str]) -> int:
	if psycopg2 is None:  # pragma: no cover
		print(
			"psycopg2 is required but could not be imported. "
			"Install it (e.g., pip install psycopg2-binary).\n"
			f"Import error: {_PSYCOPG2_IMPORT_ERROR}",
			file=sys.stderr,
		)
		return 2

	p = argparse.ArgumentParser(description="Check unordered equality, then ordered equality, of two Postgres queries")
	default_cfg = str(Path(__file__).resolve().parent / "db_config.ini")
	p.add_argument("--config", default=default_cfg, help=f"INI file with [postgres] section (default: {default_cfg})")
	p.add_argument("--query1-file", required=True, help="Path to first SQL file")
	p.add_argument("--query2-file", required=True, help="Path to second SQL file")
	args = p.parse_args(argv)

	config_path = args.config
	if not os.path.isabs(config_path):
		config_path = os.path.join(os.getcwd(), config_path)
	conn_params = load_conn_params(str(Path(config_path)))
	print(f"STEP 1 OK: loaded config ({config_path})")

	q1_path = args.query1_file
	q2_path = args.query2_file
	if not os.path.isabs(q1_path):
		q1_path = os.path.join(os.getcwd(), q1_path)
	if not os.path.isabs(q2_path):
		q2_path = os.path.join(os.getcwd(), q2_path)
	q1 = read_query_file(q1_path)
	q2 = read_query_file(q2_path)
	print(f"STEP 2 OK: loaded query files (q1={q1_path}, q2={q2_path})")

	conn = psycopg2.connect(**conn_params)
	try:
		with conn.cursor() as cur:
			print("STEP 3: computing EXPLAIN cost")
			c1 = explain_total_cost(cur, q1)
			c2 = explain_total_cost(cur, q2)
			if c1 is not None and c1 > MAX_COST:
				print(f"COST_TOO_HIGH: query1 cost={c1} > {MAX_COST}. Aborting.")
				return 3
			if c2 is not None and c2 > MAX_COST:
				print(f"COST_TOO_HIGH: query2 cost={c2} > {MAX_COST}. Aborting.")
				return 3
			print(f"STEP 4 OK: cost check passed (q1_cost={c1}, q2_cost={c2}, max={MAX_COST})")

			print("STEP 5: executing query1")
			cur.execute(q1)
			rows1 = cur.fetchall()
			print(f"STEP 5 OK: fetched query1 rows ({len(rows1)})")

			print("STEP 5: executing query2")
			cur.execute(q2)
			rows2 = cur.fetchall()
			print(f"STEP 5 OK: fetched query2 rows ({len(rows2)})")

			# Unordered (multiset) check
			cnt1 = Counter(freeze_row(r) for r in rows1)
			cnt2 = Counter(freeze_row(r) for r in rows2)
			unordered_equal = (cnt1 == cnt2)
			print(f"UNORDERED: {'EQUAL' if unordered_equal else 'NOT_EQUAL'}")
			if not unordered_equal:
				print("NOT_EQUAL")
				return 1
			print("STEP 6 OK: unordered equivalence passed")

			# Ordered check (only if unordered passed)
			print("STEP 7: checking ordered equivalence")
			ordered_equal = (rows1 == rows2)
			print(f"ORDERED: {'EQUAL' if ordered_equal else 'NOT_EQUAL'}")
			print("EQUAL" if ordered_equal else "NOT_EQUAL")
			return 0 if ordered_equal else 1
	finally:
		conn.close()


if __name__ == "__main__":
	raise SystemExit(main(sys.argv[1:]))
