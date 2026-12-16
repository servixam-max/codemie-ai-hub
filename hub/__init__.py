#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Paquete modular de CodeMie AI Hub v10.0.3."""

import os
import sys

HUB_VERSION = "10.0.3"
HUB_REPO = "servixam-max/codemie-ai-hub"
HUB_RELEASES_URL = f"https://github.com/{HUB_REPO}/releases/latest"
HUB_USER_AGENT = "CodeMie-AI-Hub/10.0.3"

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
