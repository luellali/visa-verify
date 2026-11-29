#!/usr/bin/env python3
"""Start the application with explicitly configured cloud services.

This does not create or migrate the database or storage bucket.
"""

import os
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from dotenv import dotenv_values

root = Path(__file__).resolve().parents[2]
mvp = root / "mvp"
cloud = dotenv_values(mvp / ".env.cloud.local")
certificate = mvp / "supabase/project-ca.crt"
names = ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_DATABASE_URL", "DEEPSEEK_API_KEY")
if any(not cloud.get(name) for name in names) or not certificate.is_file():
    raise SystemExit("云配置或数据库证书不完整。")
params = parse_qs(urlsplit(cloud["SUPABASE_DATABASE_URL"]).query)
if any(name in params for name in ("sslmode", "sslrootcert", "host", "hostaddr", "service")):
    raise SystemExit("数据库连接 URI 包含不支持的连接选项，请使用 Supabase 提供的原始 URI。")

node_bin = root / ".tools/node-v26.13.1-darwin-arm64/bin"
build_env = os.environ.copy()
build_env.update({
    "PATH": f"{node_bin}{os.pathsep}{build_env.get('PATH', '')}",
    "VITE_API_URL": "",
    "VITE_AUTH_PROVIDER": "supabase",
    "VITE_SUPABASE_URL": cloud["SUPABASE_URL"],
    "VITE_SUPABASE_PUBLISHABLE_KEY": cloud["SUPABASE_PUBLISHABLE_KEY"],
})
subprocess.run([str(node_bin / "npm"), "run", "build", "--workspace", "frontend"], cwd=mvp, env=build_env, check=True)

app_env = os.environ.copy()
app_env.update({
    "DATABASE_URL": cloud["SUPABASE_DATABASE_URL"],
    "SUPABASE_URL": cloud["SUPABASE_URL"],
    "SUPABASE_PUBLISHABLE_KEY": cloud["SUPABASE_PUBLISHABLE_KEY"],
    "DEEPSEEK_API_KEY": cloud["DEEPSEEK_API_KEY"],
    "AUTH_PROVIDER": "supabase",
    "STORAGE_PROVIDER": "supabase",
    "PGSSLMODE": "verify-full",
    "PGSSLROOTCERT": str(certificate),
})
os.chdir(mvp / "backend")
server = mvp / ".venv/bin/uvicorn"
os.execve(str(server), [str(server), "app.main:app", "--host", "127.0.0.1", "--port", "8000"], app_env)
