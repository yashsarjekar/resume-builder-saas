#!/usr/bin/env python3
"""
Growth & health report for Resume Builder AI.

Read-only: runs SELECT queries with a read-only database user and plain
HTTP GETs against the live site. Prints a Markdown report and exits with
code 2 when something needs attention (so callers can alert).

Usage:
    READONLY_DATABASE_URL=postgresql://growth_ro:...@host:port/railway \\
        python backend/scripts/growth_report.py --days 1
    python backend/scripts/growth_report.py --days 7 --email   # also emails it

Env:
    READONLY_DATABASE_URL  (required)  read-only Postgres URL
    RESEND_API_KEY         (optional)  to email the report
    REPORT_EMAIL           (optional)  recipient for --email
Deps: psycopg2-binary, httpx
"""

from __future__ import annotations

import argparse
import os
import random
import re
import sys
from datetime import datetime, timezone

import httpx
import psycopg2

SITE = "https://resumebuilder.pulsestack.in"
API = "https://resume-builder-backend-production-f9db.up.railway.app"
FROM = "Growth Bot <onboarding@resumebuilder.pulsestack.in>"

# Same rule the app uses to ignore internal/test accounts in metrics
TEST_EMAIL_SQL = r"(email ~* '(test|example|demo|yash|sarjekar|mailinator|pulsestack)' " \
                 r"or split_part(lower(email),'@',2) in ('example.com','example.org','example.net','email.com'))"


def q(cur, sql, args=()):
    cur.execute(sql, args)
    return cur.fetchall()


def one(cur, sql, args=()):
    return q(cur, sql, args)[0][0]


def db_section(days: int) -> tuple[list[str], list[str]]:
    lines, alerts = [], []
    conn = psycopg2.connect(os.environ["READONLY_DATABASE_URL"], connect_timeout=15)
    cur = conn.cursor()
    real = f"not {TEST_EMAIL_SQL}"
    window = f"now() - interval '{int(days)} days'"

    total_real = one(cur, f"select count(*) from users where {real}")
    new = one(cur, f"select count(*) from users where {real} and created_at > {window}")
    new_active = one(cur, f"select count(*) from users where {real} and created_at > {window} "
                          "and (resume_count > 0 or ats_analysis_count > 0)")
    test_new = one(cur, f"select count(*) from users where {TEST_EMAIL_SQL} and created_at > {window}")
    all_active = one(cur, f"select count(*) from users where {real} and (resume_count > 0 or ats_analysis_count > 0)")
    resumes_new = one(cur, f"select count(*) from resumes where created_at > {window}")

    paid = q(cur, f"select currency, count(*), coalesce(sum(amount),0) from payments "
                  f"where status='SUCCESS' and created_at > {window} group by currency")
    pending = one(cur, f"select count(*) from payments where status='PENDING' and created_at > {window}")
    active_paid = q(cur, "select subscription_type, count(*) from users where subscription_type <> 'FREE' "
                         "and (subscription_expiry is null or subscription_expiry > now()) group by 1")
    paying_ever = one(cur, f"select count(distinct p.user_id) from payments p join users u on u.id=p.user_id "
                           f"where p.status='SUCCESS' and not ({TEST_EMAIL_SQL.replace('email', 'u.email')})")

    lines += [
        f"## Funnel (last {days} day{'s' if days != 1 else ''})",
        f"- New real signups: **{new}** (test/bot signups ignored: {test_new})",
        f"- …of which used the product (resume or ATS check): **{new_active}**"
        + (f" ({new_active * 100 // new}%)" if new else ""),
        f"- Resumes created/uploaded: {resumes_new}",
        f"- Paid: " + (", ".join(f"**{n}** × {c} ({amt / 100:,.0f} {c})" for c, n, amt in paid) or "**0**")
        + f" · abandoned checkouts: {pending}",
        "",
        "## Totals",
        f"- Real users: {total_real} · ever used product: {all_active} "
        f"({all_active * 100 // max(total_real, 1)}%)",
        f"- Distinct real paying customers ever: **{paying_ever}** / goal 100",
        f"- Active paid now: " + (", ".join(f"{t}: {n}" for t, n in active_paid) or "0"),
    ]

    # Blog pipeline
    posts_window = one(cur, f"select count(*) from blog_posts where status='published' and published_at > {window}")
    posts_total = one(cur, "select count(*) from blog_posts where status='published'")
    pending_kw = one(cur, "select count(*) from blog_keywords where status='pending'")
    last_report = q(cur, "select report_date, blogs_published, coalesce(errors::text,'[]') "
                         "from blog_daily_reports order by report_date desc limit 1")
    lines += ["", "## Blog", f"- Published in window: {posts_window} · total: {posts_total} · keywords queued: {pending_kw}"]
    if last_report:
        d, n, errs = last_report[0]
        lines.append(f"- Last cron run {d}: {n} published" + ("" if errs in ("[]", "null") else f" · errors: {errs[:300]}"))
        if d < datetime.now(timezone.utc).date() and datetime.now(timezone.utc).hour >= 5:
            alerts.append(f"Blog cron has not run today (last report {d}).")
        if n == 0:
            alerts.append("Last blog cron run published 0 posts.")
    if days >= 1 and posts_window == 0:
        alerts.append(f"No blog posts published in the last {days} day(s).")
    if new and new_active == 0 and new >= 3:
        alerts.append(f"{new} new signups but none used the product — check the onboarding flow.")
    conn.close()
    return lines, alerts


def site_section() -> tuple[list[str], list[str]]:
    lines, alerts = ["", "## Site health"], []
    with httpx.Client(timeout=30, follow_redirects=True,
                      headers={"User-Agent": "Mozilla/5.0 (compatible; GrowthReport/1.0)"}) as c:
        for path in ("/", "/pricing", "/blog", "/blog/page/1", "/sitemap.xml"):
            r = c.get(SITE + path)
            ok = r.status_code == 200
            lines.append(f"- {'✅' if ok else '❌'} {path} → {r.status_code}")
            if not ok:
                alerts.append(f"{path} returned {r.status_code}")
            if path == "/sitemap.xml" and ok:
                urls = re.findall(r"<loc>([^<]+)</loc>", r.text)
                blog = [u for u in urls if "/blog/" in u and "/blog/page/" not in u]
                sample = random.sample(blog, min(15, len(blog)))
                bad = [u for u in sample if c.get(u).status_code != 200]
                lines.append(f"- Sitemap URLs: {len(urls)} · random blog sample: "
                             f"{len(sample) - len(bad)}/{len(sample)} return 200")
                if bad:
                    alerts.append(f"{len(bad)} sampled blog URLs not 200 (e.g. {bad[0]}) — indexing risk")
        r = c.get(API + "/health")
        lines.append(f"- {'✅' if r.status_code == 200 else '❌'} backend /health → {r.status_code}")
        if r.status_code != 200:
            alerts.append(f"Backend health check returned {r.status_code}")
    return lines, alerts


def send_email(subject: str, body_md: str) -> None:
    key, to = os.environ.get("RESEND_API_KEY"), os.environ.get("REPORT_EMAIL")
    if not key or not to:
        print("(email skipped: RESEND_API_KEY / REPORT_EMAIL not set)", file=sys.stderr)
        return
    r = httpx.post("https://api.resend.com/emails", timeout=30,
                   headers={"Authorization": f"Bearer {key}"},
                   json={"from": FROM, "to": [to], "subject": subject, "text": body_md})
    print(f"(email sent: HTTP {r.status_code})", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=1)
    ap.add_argument("--email", action="store_true")
    a = ap.parse_args()

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    db_lines, db_alerts = db_section(a.days)
    site_lines, site_alerts = site_section()
    alerts = db_alerts + site_alerts

    out = [f"# Resume Builder AI — {'daily' if a.days == 1 else f'{a.days}-day'} report ({now})", ""]
    out += (["## ⚠️ Needs attention"] + [f"- {x}" for x in alerts] + [""]) if alerts else ["✅ No alerts", ""]
    out += db_lines + site_lines
    report = "\n".join(out)
    print(report)
    if a.email:
        flag = "⚠️ " if alerts else ""
        send_email(f"{flag}Resume Builder {'daily' if a.days == 1 else 'weekly'} report", report)
    return 2 if alerts else 0


if __name__ == "__main__":
    sys.exit(main())
