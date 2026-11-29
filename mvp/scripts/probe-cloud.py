#!/usr/bin/env python3
"""Probe configured cloud services without printing credentials or response bodies."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import psycopg
from dotenv import dotenv_values

values = dotenv_values(Path(__file__).resolve().parents[1] / ".env.cloud.local")
parser = argparse.ArgumentParser()
parser.add_argument("--root-certificate", type=Path)
parser.add_argument("--database-only", action="store_true")
args = parser.parse_args()
project_url = values["SUPABASE_URL"].rstrip("/")
project_ref = urlsplit(project_url).hostname.split(".")[0]
db_url = values["SUPABASE_DATABASE_URL"]
db_user = urlsplit(db_url).username or ""
if "." in db_user and db_user.split(".")[-1] != project_ref:
    print("项目地址与数据库连接的项目标识不一致；未连接数据库。")  # noqa: T201
else:
    try:
        options = {"sslrootcert": str(args.root_certificate)} if args.root_certificate else {}
        with psycopg.connect(db_url, sslmode="verify-full", connect_timeout=12, **options) as conn:
            with conn.cursor() as cur:
                cur.execute("select current_database(), current_user")
                database, role = cur.fetchone()
                cur.execute("select tablename from pg_tables where schemaname = 'public' order by tablename")
                tables = [row[0] for row in cur.fetchall()]
                cur.execute("select public from storage.buckets where id = 'visa-documents'")
                bucket = cur.fetchone()
                cur.execute("select policyname from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname like 'visa_owner_%'")
                policies = [row[0] for row in cur.fetchall()]
        print(f"数据库：连接成功；数据库 {database}；角色 {role}；公共表：{tables}；材料桶：{bucket}；相关策略：{policies}")  # noqa: T201
    except Exception as exc:
        print(f"数据库：连接失败（{type(exc).__name__}）；未显示连接详情。")  # noqa: T201

if args.database_only:
    raise SystemExit(0)

try:
    headers = {"apikey": values["SUPABASE_PUBLISHABLE_KEY"]}
    response = httpx.get(f"{project_url}/auth/v1/settings", headers=headers, timeout=15)
    print(f"Supabase Auth：HTTP {response.status_code}")  # noqa: T201
except httpx.HTTPError as exc:
    print(f"Supabase Auth：连接失败（{type(exc).__name__}）。")  # noqa: T201

try:
    response = httpx.post(
        "https://api.deepseek.com/chat/completions",
        headers={"Authorization": f"Bearer {values['DEEPSEEK_API_KEY']}"},
        json={"model": "deepseek-flash", "messages": [{"role": "user", "content": "Reply OK."}], "max_tokens": 8, "stream": False},
        timeout=30,
    )
    print(f"DeepSeek：HTTP {response.status_code}")  # noqa: T201
except httpx.HTTPError as exc:
    print(f"DeepSeek：连接失败（{type(exc).__name__}）。")  # noqa: T201
