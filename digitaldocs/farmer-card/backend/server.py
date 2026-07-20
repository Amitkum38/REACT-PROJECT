#!/usr/bin/env python3
"""Cloud entrypoint — uses PORT from the host (Render/Railway/Fly)."""
from __future__ import annotations

import os

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, proxy_headers=True)
