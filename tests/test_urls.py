# -*- coding: utf-8 -*-
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import config  # noqa: E402
import threads  # noqa: E402


def test_site_url_single_source():
    assert config.SITE_URL == "https://kajo-u8s.github.io/stock-tracker/"
    assert threads.URL == config.SITE_URL


def test_no_old_urls_in_engine():
    bad = []
    for fn in os.listdir(ROOT):
        if fn.endswith(".py") or fn == "README.md":
            txt = open(os.path.join(ROOT, fn), encoding="utf-8").read()
            if "stocktracker-tw" in txt or "market-dashboard" in txt:
                bad.append(fn)
    assert bad == []
