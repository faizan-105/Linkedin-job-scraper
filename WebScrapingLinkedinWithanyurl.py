#!/usr/bin/env python3
"""Export jobs from a public LinkedIn job search URL to CSV."""
import argparse
import sys

try:  # optional: helps on networks with custom certificates
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

COLUMNS = ["Job Designation", "Company", "Job Posted on", "Place of job", "job_link"]


def parse_cards(html):
    soup = BeautifulSoup(html, "lxml")
    out = []
    for job in soup.find_all("div", class_="base-search-card"):
        try:
            out.append((
                job.find("h3", class_="base-search-card__title").get_text(strip=True),
                job.find("h4", class_="base-search-card__subtitle").get_text(strip=True),
                job.find("time").get_text(strip=True),
                job.find("span", class_="job-search-card__location").get_text(strip=True),
                job.find("a")["href"],
            ))
        except (AttributeError, TypeError, KeyError):
            continue
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url", help="LinkedIn job search URL")
    ap.add_argument("-o", "--output", default="jobs_on_linkedin.csv")
    ap.add_argument("-n", "--max-jobs", type=int, default=50)
    args = ap.parse_args()

    rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(user_agent="Mozilla/5.0")
        page.goto(args.url)

        while len(rows) < args.max_jobs:
            try:
                page.wait_for_selector("div.base-search-card", state="attached", timeout=20000)
            except Exception:
                print(f"ERROR: no job cards found. Title: {page.title()} | URL: {page.url}",
                      file=sys.stderr)
                print("LinkedIn may be showing a login wall or blocking the request.",
                      file=sys.stderr)
                browser.close()
                if not rows:
                    sys.exit(1)
                break

            page.wait_for_timeout(2000)
            for row in parse_cards(page.content()):
                if row not in rows:
                    rows.append(row)

            nxt = page.locator("button.pagination-next")
            if nxt.count() == 0 or nxt.first.is_disabled():
                break
            nxt.first.click()
            page.wait_for_timeout(3000)
        browser.close()

    if not rows:
        print("ERROR: no jobs extracted.", file=sys.stderr)
        sys.exit(1)

    rows = rows[: args.max_jobs]
    pd.DataFrame(rows, columns=COLUMNS).to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"Saved {len(rows)} jobs to {args.output}")


if __name__ == "__main__":
    main()
