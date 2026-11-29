#!/usr/bin/env python3
"""Check the local cloud configuration without displaying its secrets."""

import base64
import json
import stat
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

path = Path(__file__).resolve().parents[1] / ".env.cloud.local"
values = dotenv_values(path)
required = (
    "SUPABASE_URL",
    "SUPABASE_PUBLISHABLE_KEY",
    "SUPABASE_DATABASE_URL",
    "DEEPSEEK_API_KEY",
)
errors = []
if stat.S_IMODE(path.stat().st_mode) & 0o077:
    errors.append("配置文件权限应为 600。")
for name in required:
    if not values.get(name):
        errors.append(f"{name} 尚未填写。")

url = urlsplit(values.get("SUPABASE_URL") or "")
if values.get("SUPABASE_URL") and (
    url.scheme != "https"
    or not (url.hostname or "").endswith(".supabase.co")
    or url.path not in ("", "/")
    or url.query
    or url.fragment
):
    errors.append("SUPABASE_URL 应为 Supabase 项目的 HTTPS 地址。")

key = values.get("SUPABASE_PUBLISHABLE_KEY") or ""
if key.startswith("sb_secret_"):
    errors.append("请填写 publishable key，不要填写 secret key。")
elif key and not key.startswith("sb_publishable_"):
    try:
        payload = key.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        role = json.loads(base64.urlsafe_b64decode(payload)).get("role")
        if role != "anon":
            errors.append("请填写 publishable key 或旧版 anon key，不要填写 service_role key。")
    except (IndexError, ValueError, UnicodeDecodeError):
        errors.append("SUPABASE_PUBLISHABLE_KEY 格式不正确。")

try:
    database = urlsplit(values.get("SUPABASE_DATABASE_URL") or "")
    host = database.hostname or ""
    if values.get("SUPABASE_DATABASE_URL") and (
        database.scheme not in ("postgres", "postgresql")
        or not (host.endswith(".supabase.com") or host.endswith(".supabase.co"))
        or not database.username
        or not database.password
        or not database.path.strip("/")
        or "[YOUR-PASSWORD]" in (database.password or "")
    ):
        errors.append("SUPABASE_DATABASE_URL 应为包含数据库密码的 Supabase 连接 URI。")
except ValueError:
    errors.append("SUPABASE_DATABASE_URL 格式不正确；密码特殊字符需要 URL 编码。")

if errors:
    for error in errors:
        print(error)  # noqa: T201
    raise SystemExit(1)
print("配置格式检查通过；尚未连接或验证云服务。")  # noqa: T201
