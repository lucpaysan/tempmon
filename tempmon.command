#!/bin/bash
# TempMon 启动脚本（免打包版本）
# 双击此文件即可在 Finder 中启动 GUI。
# 适合开发调试，不需要重新打包即可看到代码修改效果。

set -e
cd "$(dirname "$0")"

# 用系统 python3 运行（macOS 自带），避免 PATH 问题
exec /usr/bin/env python3 tempmon.py "$@"