"""cariere.cristim.ro sometimes answers GitHub-hosted runners with a ~13 KB
bot-check page (HTTP 200, no job cards) instead of the ~1 MB listing
(Tests run 49358312675, 2026-12-14). The scraper does not try to get past
that page. It falls back to the job sitemap the site itself advertises in
robots.txt (wp-sitemap-posts-cariere-1.xml), which lists the same permalinks.
Job permalinks there are nested (/cariere/<city>/<slug>/), hence
``jobPermalinkPattern`` in config/scraper.json.
"""

from __future__ import annotations

import re
from pathlib import Path

from scraper import main
from scraper.config import scraper

_FIXTURES = Path(__file__).parent / "fixtures"
SITEMAP_XML = (_FIXTURES / "sitemap_cristim_cariere.xml").read_text(encoding="utf-8")
CHALLENGE_HTML = "<!doctype html><html><head><title>Just a moment...</title></head><body>" + "x" * 13000 + "</body></html>"


class _Resp:
    def __init__(self, text, status=200):
        self.text = text
        self.status_code = status
        self.ok = 200 <= status < 300
        self.content = text.encode("utf-8")

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(f"HTTP {self.status_code}")


def _fake_get(listing_html):
    def get(url, label=None, **kw):
        if url == scraper["sources"]["sitemap"]:
            return _Resp(SITEMAP_XML)
        if url == scraper["sources"]["listing"]:
            return _Resp(listing_html)
        raise AssertionError(f"unexpected fetch {url}")
    return get


def test_config_points_at_the_robots_txt_job_sitemap():
    assert scraper["sources"]["sitemap"] == "https://cariere.cristim.ro/wp-sitemap-posts-cariere-1.xml"


def test_nested_permalinks_are_recognised_but_category_pages_are_not():
    rx = main._JOB_PERMALINK_RX
    assert rx.search("https://cariere.cristim.ro/cariere/bucuresti/junior-key-account-manager-export/")
    assert not rx.search("https://cariere.cristim.ro/cariere_category/bucuresti/")
    assert not rx.search("https://cariere.cristim.ro/cariere/")


def test_sitemap_yields_all_job_permalinks(monkeypatch):
    monkeypatch.setattr(main.fetch, "get", _fake_get(""))
    entries = main.fetch_sitemap_job_urls()
    assert len(entries) == 16
    assert all(re.search(r"/cariere/[^/]+/[^/]+/$", e["url"]) for e in entries)


def test_bot_check_listing_falls_back_to_sitemap_jobs(monkeypatch):
    monkeypatch.setattr(main.fetch, "get", _fake_get(CHALLENGE_HTML))
    jobs = main.scrape_careers()
    assert len(jobs) == 16
    urls = {j["url"] for j in jobs}
    assert "https://cariere.cristim.ro/cariere/bucuresti/junior-key-account-manager-export/" in urls
    junior = next(j for j in jobs if j["url"].endswith("/junior-key-account-manager-export/"))
    assert junior["title"] == "Junior Key Account Manager Export"
