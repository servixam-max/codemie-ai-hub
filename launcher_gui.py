#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CodeMie AI Hub v5.0.0 — Punto de entrada ligero del lanzador WebView2.
"""

from hub import BASE_DIR, HUB_VERSION
from hub.win32_utils import get_running_processes
from hub.registry import detect_local_versions
from hub.backend import HubBackend, main

__all__ = [
    "BASE_DIR",
    "HUB_VERSION",
    "HubBackend",
    "detect_local_versions",
    "get_running_processes",
    "main",
]

if __name__ == "__main__":
    main()
