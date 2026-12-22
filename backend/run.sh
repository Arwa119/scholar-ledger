#!/usr/bin/env sh
cd "$(dirname "$0")" && python -m uvicorn app.main:app --port 8765
