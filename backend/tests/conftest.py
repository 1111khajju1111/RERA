"""Test configuration: the API suites make many requests from one client, so the
per-IP rate limiter is disabled here and tested directly in test_security.py."""

import os

os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("ADMIN_EMAILS", "admin_reviewer@example.com")
