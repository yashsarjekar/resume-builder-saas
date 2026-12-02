"""
Tests for the free-first LLM client and the automated blog pipeline.

No network: httpx calls are served by httpx.MockTransport and the
blog generator's LLM / IndexNow / Google calls are patched.
"""

import json
from datetime import datetime
from unittest.mock import patch

import httpx
import pytest

from app.models.blog import BlogKeyword, BlogPost
from app.services import blog_generator as bg
from app.services.llm_client import LLMClient, LLMError


# ── LLM client ─────────────────────────────────────────────────────────────

def _ok(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


@pytest.fixture
def client_factory(monkeypatch):
    """Build an LLMClient whose HTTP calls go to `handler`."""
    def make(handler, **settings_overrides):
        c = LLMClient()
        defaults = dict(
            GEMINI_API_KEY="g-key", GROQ_API_KEY="q-key", OPENROUTER_API_KEY="o-key",
            ANTHROPIC_API_KEY="", LLM_ALLOW_PAID_FALLBACK=False,
            LLM_PROVIDER_ORDER="gemini,groq,openrouter",
            LLM_LONG_PROVIDER_ORDER="gemini,openrouter,groq",  # explicit for the long-order test
        )
        defaults.update(settings_overrides)
        for k, v in defaults.items():
            monkeypatch.setattr(c.settings, k, v)
        c._http = httpx.Client(transport=httpx.MockTransport(handler))
        monkeypatch.setattr("app.services.llm_client.time.sleep", lambda *_: None)
        return c
    return make


def test_llm_uses_first_provider(client_factory):
    calls = []

    def handler(req):
        calls.append(req.url.host)
        return _ok("hello")

    c = client_factory(handler)
    assert c.complete("sys", "user") == "hello"
    assert calls == ["generativelanguage.googleapis.com"]


def test_llm_falls_back_on_rate_limit(client_factory):
    calls = []

    def handler(req):
        calls.append(req.url.host)
        if "googleapis" in req.url.host:
            return httpx.Response(429, json={"error": "quota"})
        return _ok("from groq")

    c = client_factory(handler)
    assert c.complete("sys", "user") == "from groq"
    # gemini retried once, then groq
    assert calls == ["generativelanguage.googleapis.com"] * 2 + ["api.groq.com"]


def test_llm_falls_back_on_empty_output(client_factory):
    def handler(req):
        if "googleapis" in req.url.host:
            return _ok("   ")
        return _ok("non-empty")

    assert client_factory(handler).complete("s", "u") == "non-empty"


def test_llm_long_task_uses_long_order(client_factory):
    calls = []

    def handler(req):
        calls.append(req.url.host)
        if "googleapis" in req.url.host:
            return httpx.Response(500)
        return _ok("article")

    c = client_factory(handler)
    c.complete("s", "u", task="long")
    assert calls[-1] == "openrouter.ai"  # long order: gemini -> openrouter


def test_llm_retries_without_reasoning_effort(client_factory):
    bodies = []

    def handler(req):
        body = json.loads(req.content)
        bodies.append(body)
        if "reasoning_effort" in body:
            return httpx.Response(400, json={"error": "unsupported"})
        return _ok("ok")

    c = client_factory(handler, GEMINI_REASONING_EFFORT="none")
    assert c.complete("s", "u") == "ok"
    assert "reasoning_effort" in bodies[0] and "reasoning_effort" not in bodies[1]


def test_llm_skips_unconfigured_and_raises_when_none(client_factory):
    c = client_factory(lambda r: _ok("x"), GEMINI_API_KEY="", GROQ_API_KEY="", OPENROUTER_API_KEY="")
    with pytest.raises(LLMError, match="No LLM provider configured"):
        c.complete("s", "u")


def test_llm_all_fail_raises(client_factory):
    c = client_factory(lambda r: httpx.Response(503))
    with pytest.raises(LLMError, match="All LLM providers failed"):
        c.complete("s", "u")


def test_llm_paid_fallback_only_when_enabled(client_factory):
    c = client_factory(lambda r: httpx.Response(503), ANTHROPIC_API_KEY="sk-x")
    assert "anthropic" not in c.available_providers()
    c2 = client_factory(lambda r: httpx.Response(503), ANTHROPIC_API_KEY="sk-x",
                        LLM_ALLOW_PAID_FALLBACK=True)
    assert c2.available_providers()[-1] == "anthropic"


def _rate_limited():
    return httpx.Response(429, json={"error": {"message": "Rate limit reached ... Please try again in 26.8s."}})


def test_llm_background_job_waits_out_rate_limit(client_factory, monkeypatch):
    sleeps, calls = [], []

    def handler(req):
        calls.append(req.url.host)
        return _rate_limited() if len(calls) == 1 else _ok("after wait")

    c = client_factory(handler, GEMINI_API_KEY="", OPENROUTER_API_KEY="")
    monkeypatch.setattr("app.services.llm_client.time.sleep", lambda s: sleeps.append(s))
    assert c.complete("s", "u", max_rate_limit_wait=150) == "after wait"
    assert calls == ["api.groq.com", "api.groq.com"]
    assert sleeps and 26 < sleeps[0] < 30


def test_llm_user_request_does_not_wait_on_rate_limit(client_factory, monkeypatch):
    sleeps = []
    hosts = []

    def handler(req):
        hosts.append(req.url.host)
        return _rate_limited() if "groq" in req.url.host else _ok("openrouter")

    c = client_factory(handler, GEMINI_API_KEY="")
    monkeypatch.setattr("app.services.llm_client.time.sleep", lambda s: sleeps.append(s))
    assert c.complete("s", "u") == "openrouter"          # default: no long wait
    assert all(s < 10 for s in sleeps)


def test_llm_wait_capped(client_factory, monkeypatch):
    monkeypatch.setattr("app.services.llm_client.time.sleep", lambda s: None)
    c = client_factory(lambda r: _rate_limited(), GEMINI_API_KEY="", OPENROUTER_API_KEY="")
    with pytest.raises(LLMError):
        c.complete("s", "u", max_rate_limit_wait=60)   # 2 waits of ~28s max, then gives up


def test_keyword_unicode_dashes_normalised(db_session):
    n = bg._add_keywords(db_session, [("entry\u2011level data scientist  interview tips", "interview-prep", 7)])
    assert n == 1
    assert db_session.query(BlogKeyword).one().keyword == "entry-level data scientist interview tips"


# ── Blog generator ─────────────────────────────────────────────────────────

def _article(title, slug, words=1200):
    meta = {
        "title": title, "slug": slug, "excerpt": "e" * 150,
        "meta_description": "m" * 150, "tags": ["a", "b"], "lsi_keywords": ["x"],
    }
    body = "<p class=\"lead\">Hook</p><h2>Section</h2><p>" + ("word " * words) + "</p>"
    return json.dumps(meta) + "\n" + bg.CONTENT_DELIMITER + "\n" + body


@pytest.fixture
def no_pings():
    with patch.object(bg.indexnow_service, "submit_urls", return_value=(True, "ok")), \
         patch.object(bg.google_indexing_service, "submit_blog_post", return_value=(True, "ok")):
        yield


def _fake_llm(responses_by_keyword=None, keyword_json=None):
    """Return a fake llm_client.complete that writes articles per keyword."""
    def complete(system, user, max_tokens=4096, task="general", temperature=0.7, max_rate_limit_wait=0):
        if task == "long":
            kw = user.split('targeting the keyword: "', 1)[1].split('"', 1)[0]
            if responses_by_keyword and kw in responses_by_keyword:
                return responses_by_keyword[kw]
            return _article(kw.title()[:60], bg._slugify(kw))
        if keyword_json is None:
            raise LLMError("keyword generation unavailable")
        return keyword_json
    return complete


def test_blog_generates_posts_from_pending_keywords(db_session, no_pings):
    for kw, cat in [("resume tips one", "resume-tips"),
                    ("interview tips one", "interview-prep"),
                    ("career tips one", "career-advice")]:
        db_session.add(BlogKeyword(keyword=kw, category=cat, buyer_intent=8, status="pending"))
    db_session.commit()

    with patch.object(bg.llm_client, "complete", side_effect=_fake_llm()):
        report = bg.blog_generator.run_daily_generation(db_session, count=3)

    assert report.blogs_published == 3
    assert db_session.query(BlogPost).count() == 3
    assert db_session.query(BlogKeyword).filter_by(status="pending").count() == 0
    post = db_session.query(BlogPost).first()
    assert post.word_count >= bg.MIN_WORDS and post.indexnow_submitted


def test_blog_replenishes_with_llm_when_bank_exhausted(db_session, no_pings):
    """Production failure: every static keyword used -> previously 0 posts forever."""
    for keyword, category, *_ in bg.GLOBAL_KEYWORD_BANK:
        db_session.add(BlogKeyword(keyword=keyword, category=category, status="used"))
    db_session.commit()

    new_kws = json.dumps([
        {"keyword": "how to write a resume for a nurse returning to work", "category": "resume-tips", "buyer_intent": 8},
        {"keyword": "panel interview tips for teachers", "category": "interview-prep", "buyer_intent": 7},
        {"keyword": "how to move from QA to product management", "category": "career-advice", "buyer_intent": 7},
        {"keyword": bg.GLOBAL_KEYWORD_BANK[0][0], "category": "resume-tips", "buyer_intent": 9},  # dup → ignored
    ])
    with patch.object(bg.llm_client, "complete", side_effect=_fake_llm(keyword_json=new_kws)):
        report = bg.blog_generator.run_daily_generation(db_session, count=3)

    assert report.blogs_published == 3
    assert db_session.query(BlogKeyword).filter(
        BlogKeyword.keyword == bg.GLOBAL_KEYWORD_BANK[0][0]).count() == 1


def test_blog_programmatic_fallback_when_llm_keywords_fail(db_session, no_pings):
    for keyword, category, *_ in bg.GLOBAL_KEYWORD_BANK:
        db_session.add(BlogKeyword(keyword=keyword, category=category, status="used"))
    db_session.commit()

    with patch.object(bg.llm_client, "complete", side_effect=_fake_llm(keyword_json=None)):
        report = bg.blog_generator.run_daily_generation(db_session, count=3)

    assert report.blogs_published == 3
    assert any("LLM keyword generation failed" in e for e in report.errors)
    assert db_session.query(BlogKeyword).filter_by(status="pending").count() > 100


def test_blog_short_output_keeps_keyword_pending(db_session, no_pings):
    db_session.add(BlogKeyword(keyword="short post topic", category="resume-tips", status="pending"))
    db_session.commit()
    short = {"short post topic": _article("Short", "short-post-topic", words=100)}

    with patch.object(bg.llm_client, "complete", side_effect=_fake_llm(short)), \
         patch.object(bg, "replenish_keywords", return_value={"static": 0, "llm": 0, "programmatic": 0, "errors": []}):
        report = bg.blog_generator.run_daily_generation(db_session, count=1)

    assert report.blogs_published == 0
    assert db_session.query(BlogKeyword).filter_by(keyword="short post topic").one().status == "pending"
    assert any("Low-quality" in e for e in report.errors)
    assert any("0 posts generated" in e for e in report.errors)


def test_blog_llm_outage_keeps_keyword_pending(db_session, no_pings):
    db_session.add(BlogKeyword(keyword="outage topic", category="resume-tips", status="pending"))
    db_session.commit()
    with patch.object(bg.llm_client, "complete", side_effect=LLMError("all down")), \
         patch.object(bg, "replenish_keywords", return_value={"static": 0, "llm": 0, "programmatic": 0, "errors": []}):
        report = bg.blog_generator.run_daily_generation(db_session, count=1)
    assert report.blogs_published == 0
    assert db_session.query(BlogKeyword).one().status == "pending"


def test_blog_duplicate_slug_skipped(db_session, no_pings):
    db_session.add(BlogPost(slug="existing-topic", title="Existing", content="<p>x</p>",
                            category="resume-tips", tags=[], author="t", read_time=3,
                            status="published", published_at=datetime.utcnow()))
    db_session.add(BlogKeyword(keyword="existing topic", category="resume-tips", status="pending"))
    db_session.commit()
    with patch.object(bg.llm_client, "complete", side_effect=_fake_llm()), \
         patch.object(bg, "replenish_keywords", return_value={"static": 0, "llm": 0, "programmatic": 0, "errors": []}):
        report = bg.blog_generator.run_daily_generation(db_session, count=1)
    assert report.blogs_published == 0
    assert db_session.query(BlogKeyword).one().status == "used"
    assert db_session.query(BlogPost).count() == 1


def test_blog_parses_preface_and_fenced_html():
    raw = ("Sure! Here is the post:\n" + json.dumps({"title": "T", "slug": "t"})
           + "\n" + bg.CONTENT_DELIMITER + "\n```html\n<p>body</p>\n```")
    with patch.object(bg.llm_client, "complete", return_value=raw):
        data = bg.blog_generator._call_claude("kw", "resume-tips", [])
    assert data["title"] == "T" and data["content"] == "<p>body</p>"


def test_blog_parses_missing_delimiter():
    raw = json.dumps({"title": "T", "slug": "t"}) + "\n<p>body only</p>"
    with patch.object(bg.llm_client, "complete", return_value=raw):
        data = bg.blog_generator._call_claude("kw", "resume-tips", [])
    assert data["content"] == "<p>body only</p>"


# ── Blog + cron HTTP endpoints ─────────────────────────────────────────────

CRON = {"X-Cron-Secret": "test-cron-secret"}


def test_blog_api_endpoints(client, db_session):
    for i in range(3):
        db_session.add(BlogPost(slug=f"post-{i}", title=f"Post {i}", content="<p>c</p>",
                                category="resume-tips", tags=[], author="t", read_time=3,
                                status="published", published_at=datetime.utcnow()))
    db_session.add(BlogPost(slug="draft", title="Draft", content="", category="resume-tips",
                            tags=[], author="t", read_time=3, status="draft"))
    db_session.commit()

    r = client.get("/api/blog?per_page=2&page=2")
    assert r.status_code == 200 and r.json()["total"] == 3 and len(r.json()["posts"]) == 1
    assert len(client.get("/api/blog/slugs").json()) == 3
    assert len(client.get("/api/blog/sitemap-data").json()) == 3
    assert client.get("/api/blog/post-1").json()["content"] == "<p>c</p>"
    assert client.get("/api/blog/draft").status_code == 404


def test_cron_requires_secret(client):
    assert client.post("/api/cron/generate-blogs", headers={"X-Cron-Secret": "bad"}).status_code == 403
    assert client.post("/api/cron/seed-keywords", headers={"X-Cron-Secret": "bad"}).status_code == 403
    assert client.post("/api/cron/llm-health", headers={"X-Cron-Secret": "bad"}).status_code == 403


def test_cron_generate_blogs_endpoint(client, db_session, no_pings, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "BLOG_PUBLISH_WEEKDAYS", "mon,tue,wed,thu,fri,sat,sun")
    with patch.object(bg.llm_client, "complete", side_effect=_fake_llm(keyword_json=None)), \
         patch("app.routes.cron.indexnow_service.submit_pending_posts", return_value={"errors": []}), \
         patch("app.routes.cron.google_indexing_service.submit_pending_posts", return_value={"errors": []}):
        r = client.post("/api/cron/generate-blogs", headers=CRON)
    assert r.status_code == 200
    assert r.json()["blogs_published"] >= 1


def test_cron_seed_keywords_endpoint(client, db_session):
    r = client.post("/api/cron/seed-keywords", headers=CRON)
    assert r.status_code == 200
    assert r.json()["from_static"] > 100 and r.json()["total_pending"] > 100


def test_cron_llm_health_no_providers(client):
    r = client.post("/api/cron/llm-health", headers=CRON)
    assert r.status_code == 200 and r.json()["providers"] == {}


def test_blog_get_not_rate_limited_but_other_public_is():
    """Frontend fetches blog posts server-side from one IP; 429s became cached 404s."""
    import asyncio
    from types import SimpleNamespace
    from app.middleware.rate_limit import RateLimitMiddleware

    class AlwaysLimited:
        async def check_rate_limit(self, *a):
            return False, 0

    settings = SimpleNamespace(RATE_LIMIT_ENABLED=True, PUBLIC_RATE_LIMIT_PER_MINUTE=1)
    mw = RateLimitMiddleware(app=None, redis_service=AlwaysLimited(), settings=settings)

    def req(method, path):
        return SimpleNamespace(
            method=method, url=SimpleNamespace(path=path),
            headers={"X-Forwarded-For": "203.0.113.7"}, client=SimpleNamespace(host="1.2.3.4"),
        )

    async def ok(_):
        return SimpleNamespace(status_code=200, headers={})

    async def status(method, path):
        return (await mw.dispatch(req(method, path), ok)).status_code

    assert asyncio.run(status("GET", "/api/blog")) == 200
    assert asyncio.run(status("GET", "/api/blog/some-post")) == 200
    assert asyncio.run(status("GET", "/api/blogger")) == 429      # prefix must be exact
    assert asyncio.run(status("POST", "/api/blog")) == 429         # writes still limited
    assert asyncio.run(status("GET", "/api/payment/pricing")) == 429


def test_reserved_test_domains_detected():
    from app.utils.auth import is_undeliverable_email
    for e in ("a@example.com", "x@EXAMPLE.org", "b@foo.test", "c@bar.invalid", "d@localhost"):
        assert is_undeliverable_email(e), e
    for e in ("real@gmail.com", "s@cumminscollege.in", "a@examples.com", "z@myexample.com"):
        assert not is_undeliverable_email(e), e


def test_signup_blocks_example_com_only_in_production(client, monkeypatch):
    from app.config import get_settings
    payload = {"email": "bot@example.com", "name": "Bot", "password": "securepass123"}
    monkeypatch.setattr(get_settings(), "ENVIRONMENT", "production")
    r = client.post("/api/auth/signup", json=payload)
    assert r.status_code == 400 and "real email" in r.json()["detail"]
    monkeypatch.setattr(get_settings(), "ENVIRONMENT", "development")
    assert client.post("/api/auth/signup", json=payload).status_code == 201


def test_pass_prices_consistent_between_backend_and_frontend():
    """Razorpay INR + Dodo USD must equal frontend/src/lib/pricing.ts."""
    import re
    from pathlib import Path
    from app.services.razorpay_service import RazorpayService
    from app.services.dodo_service import DodoService
    ts = (Path(__file__).resolve().parents[2] / "frontend/src/lib/pricing.ts").read_text()
    for plan in ("starter", "pro"):
        block = re.search(plan + r":\s*\{\s*INR:\s*\{([^}]*)\},\s*USD:\s*\{([^}]*)\}", ts)
        inr = {int(k): int(v) for k, v in re.findall(r"(\d+):\s*(\d+)", block.group(1))}
        usd = {int(k): int(v) for k, v in re.findall(r"(\d+):\s*(\d+)", block.group(2))}
        assert RazorpayService.PRICING[plan] == inr, plan
        assert {k: v // 100 for k, v in DodoService.PRICING_USD[plan].items()} == usd, plan
        for m in (3, 6, 12):  # longer passes must be cheaper per month
            assert inr[m] / m < inr[1] and usd[m] / m < usd[1], (plan, m)


def test_unlisted_post_served_but_hidden_from_lists(client, db_session):
    for slug, st in (("visible-post", "published"), ("dupe-post", "unlisted"), ("draft-post", "draft")):
        db_session.add(BlogPost(slug=slug, title=slug, content="<p>c</p>", category="resume-tips", tags=[],
                                author="t", read_time=3, status=st, published_at=datetime.utcnow()))
    db_session.commit()
    assert client.get("/api/blog/dupe-post").json()["status"] == "unlisted"   # still readable
    assert client.get("/api/blog/draft-post").status_code == 404
    slugs = {s["slug"] for s in client.get("/api/blog/sitemap-data").json()}
    assert slugs == {"visible-post"}
    assert {p["slug"] for p in client.get("/api/blog").json()["posts"]} == {"visible-post"}


def test_generate_blogs_skips_non_publish_days(client, monkeypatch):
    from app.config import get_settings
    import datetime as dt
    today = dt.datetime.utcnow().strftime("%a").lower()
    other = "sun" if today != "sun" else "mon"
    monkeypatch.setattr(get_settings(), "BLOG_PUBLISH_WEEKDAYS", other)
    r = client.post("/api/cron/generate-blogs", headers=CRON)
    assert r.status_code == 200 and r.json()["status"] == "skipped"
