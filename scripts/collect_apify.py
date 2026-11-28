#!/usr/bin/env python3
"""Fetch one verified public Hongguo series detail per enabled watchlist entry via Apify."""
from __future__ import annotations

import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
WATCHLIST = ROOT / "config" / "watchlist.csv"
METRICS = ROOT / "data" / "daily_metrics.csv"
ACTOR = "socialdatax~socialdatax-hongguo-data-api"
API_BASE = "https://api.apify.com/v2/acts/" + ACTOR + "/run-sync-get-dataset-items"
FIELDS = ["date","series_id","title","genre","release_date","episodes","heat","favorites","likes","comments","play_count","board","rank","source_url","collected_at"]


def read_watchlist():
    with WATCHLIST.open(encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if (r.get("enabled") or "").strip().lower() in ("true","1","yes")]


def request_detail(token: str, entry: dict) -> dict:
    sid = (entry.get("series_id") or "").strip()
    share_url = (entry.get("detail_url") or "").strip()
    if not sid and not share_url:
        raise ValueError("watchlist entry needs series_id or detail_url")
    payload = {"operation":"get_series_detail"}
    if sid:
        payload["series_id"] = sid
    else:
        payload["url"] = share_url
    query = urllib.parse.urlencode({"timeout":120,"format":"json","clean":"true"})
    req = urllib.request.Request(
        API_BASE + "?" + query,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type":"application/json","Accept":"application/json","Authorization":"Bearer " + token,"User-Agent":"hongguo-monitor/1.0"},
        method="POST",
    )
    last_error = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=150) as response:
                body = response.read().decode("utf-8")
                data = json.loads(body)
                if not isinstance(data, list) or not data:
                    raise RuntimeError("API returned no series detail rows")
                item = data[0]
                returned_id = str(item.get("series_id") or "")
                if sid and returned_id and returned_id != sid:
                    raise RuntimeError(f"series_id mismatch: requested {sid}, returned {returned_id}")
                return item
        except urllib.error.HTTPError as exc:
            last_error = f"HTTP {exc.code}: {exc.read(500).decode('utf-8','replace')}"
            if exc.code not in (408,429,500,502,503,504) or attempt == 3:
                break
            retry_after = exc.headers.get("Retry-After")
            time.sleep(min(float(retry_after),60) if retry_after and retry_after.isdigit() else 2 ** attempt)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = str(exc)
            if attempt == 3:
                break
            time.sleep(2 ** attempt)
    raise RuntimeError(last_error or "unknown API error")


def make_row(entry: dict, item: dict, today: str) -> dict:
    def val(*keys):
        for key in keys:
            value = item.get(key)
            if value is not None and value != "":
                return value
        return ""
    tags = val("tags")
    if isinstance(tags, list):
        tags = "|".join(str(x) for x in tags)
    # Keep platform counters independent. Missing values remain blank.
    return {
        "date":today,
        "series_id":str(val("series_id") or entry.get("series_id") or ""),
        "title":str(val("title") or entry.get("title") or ""),
        "genre":str(tags or ""),
        "release_date":str(val("release_date") or ""),
        "episodes":val("total_episode_count","episodes_count") or "",
        "heat":val("hot_score") or "",
        "favorites":val("collect_count") or "",
        "likes":val("like_count") or "",
        "comments":val("comment_count") or "",
        "play_count":val("play_count") or "",
        "board":"",
        "rank":"",
        "source_url":str(entry.get("detail_url") or ""),
        "collected_at":datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds"),
    }


def save_rows(new_rows: list[dict]):
    existing = []
    if METRICS.exists():
        with METRICS.open(encoding="utf-8-sig", newline="") as f:
            existing = list(csv.DictReader(f))
    by_key = {(r.get("date"),r.get("series_id")):r for r in existing}
    for row in new_rows:
        by_key[(row["date"],row["series_id"])] = row
    METRICS.parent.mkdir(parents=True,exist_ok=True)
    with METRICS.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        for key in sorted(by_key):
            writer.writerow({k:by_key[key].get(k,"") for k in FIELDS})


def main():
    token = os.environ.get("APIFY_API_TOKEN","").strip()
    if not token:
        print("APIFY_API_TOKEN is not configured; skipped paid data collection.")
        return 0
    entries=read_watchlist()
    if not entries:
        print("No enabled watchlist entries.")
        return 0
    today=datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    successes=[]; failures=[]
    # Conservative concurrency; provider's rate limits and retry-after are respected.
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures={pool.submit(request_detail,token,e):(e) for e in entries}
        for future in as_completed(futures):
            entry=futures[future]
            try:
                item=future.result()
                row=make_row(entry,item,today)
                if not row["series_id"]:
                    raise RuntimeError("API response did not include a series_id")
                successes.append(row)
                print(f"OK {row['series_id']} {row['title']} play_count={row['play_count'] or 'unavailable'}")
            except Exception as exc:
                failures.append((entry.get("series_id",""),str(exc)))
                print(f"FAILED {entry.get('series_id','')}: {exc}",file=sys.stderr)
    if successes:
        save_rows(successes)
    print(f"Collection finished: {len(successes)} success, {len(failures)} failed, {len(entries)} enabled.")
    if failures:
        print("Failed IDs: " + ", ".join(sid for sid,_ in failures),file=sys.stderr)
    # Partial failure should not discard successful observations; surface failure in logs.
    return 0 if successes else (1 if failures else 0)


if __name__=="__main__":
    sys.exit(main())
