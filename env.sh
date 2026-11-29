#!/bin/zsh
# 用 source env.sh 加载本项目的本地开发工具。
PROJECT_ROOT="${0:A:h}"
export PATH="$PROJECT_ROOT/.tools/node-v26.13.1-darwin-arm64/bin:$PROJECT_ROOT/.venv/bin:$PATH"
export npm_config_cache="$PROJECT_ROOT/.tools/npm-cache"
