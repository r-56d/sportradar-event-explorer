"""
SportRadar Event Explorer - extract, transform, load.

Live API:     set SPORTRADAR_API_KEY, then
              python etl.py
Offline test: python etl.py --json sample_competitions.json

Steps: (1) fetch JSON from the Sportradar Tennis competitions endpoint,
       (2) flatten nested JSON -> categories + competitions rows,
       (3) load into SQLite (sportradar.db) using schema.sql.
"""
import argparse
import json
import os
import sqlite3
import sys

import requests

BASE_URL = "https://api.sportradar.com/tennis/{access}/v3/{lang}/competitions.json"
HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "sportradar.db")        # always next to this script (same place app.py looks)
SCHEMA_PATH = os.path.join(HERE, "schema.sql")


def fetch_competitions(api_key, access="trial", lang="en", timeout=30):
    """Call the competitions endpoint and return the parsed JSON.
    Check the exact URL/access level (trial|production) in your Sportradar portal."""
    url = BASE_URL.format(access=access, lang=lang)
    r = requests.get(url, params={"api_key": api_key}, timeout=timeout)
    if r.status_code == 403:
        sys.exit("403 Forbidden: check the API key and that it is enabled for the Tennis API.")
    if r.status_code == 429:
        sys.exit("429 Too many requests: trial keys are rate limited (about 1 call/second).")
    r.raise_for_status()
    return r.json()


def flatten(payload):
    """Nested JSON -> (categories, competitions) as lists of dicts."""
    categories, competitions = {}, []
    for item in payload.get("competitions", []):
        cat = item.get("category") or {}
        cid = cat.get("id")
        if not item.get("id") or not item.get("name") or not cid:
            continue                      # skip rows that would violate NOT NULL
        categories[cid] = (cat.get("name") or "Unknown").strip()
        competitions.append({
            "competition_id": item["id"],
            "competition_name": item["name"].strip(),
            "parent_id": item.get("parent_id"),
            "type": item.get("type"),
            "gender": item.get("gender"),
            "category_id": cid,
        })
    cats = [{"category_id": k, "category_name": v} for k, v in categories.items()]
    return cats, competitions


def load(cats, comps, db_path=DB_PATH, schema_path=SCHEMA_PATH):
    con = sqlite3.connect(db_path)
    with open(schema_path) as f:
        con.executescript(f.read())
    cur = con.cursor()
    cur.executemany("INSERT OR REPLACE INTO Categories VALUES (:category_id, :category_name)", cats)
    cur.executemany("""INSERT OR REPLACE INTO Competitions
        (competition_id, competition_name, parent_id, type, gender, category_id)
        VALUES (:competition_id, :competition_name, :parent_id, :type, :gender, :category_id)""", comps)
    con.commit()
    n_c = cur.execute("SELECT COUNT(*) FROM Categories").fetchone()[0]
    n_o = cur.execute("SELECT COUNT(*) FROM Competitions").fetchone()[0]
    con.close()
    return n_c, n_o


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="load a saved API response instead of calling the API")
    ap.add_argument("--access", default="trial", help="trial or production")
    ap.add_argument("--db", default=DB_PATH)
    ap.add_argument("--save-raw", default="raw_competitions.json", help="where to store the raw API response")
    a = ap.parse_args()

    if a.json:
        with open(a.json) as f:
            payload = json.load(f)
    else:
        key = os.getenv("abc")
        if not key:
            sys.exit("Set the SPORTRADAR_API_KEY environment variable (or use --json).")
        payload = fetch_competitions(key, a.access)
        with open(a.save_raw, "w") as f:
            json.dump(payload, f, indent=1)
    cats, comps = flatten(payload)
    if not comps:
        sys.exit("No competitions found in the response - nothing loaded. Check the API key/URL or the JSON file.")
    n_c, n_o = load(cats, comps, a.db)
    print("Database written to:", a.db)
    print(f"Parsed {len(cats)} categories / {len(comps)} competitions -> DB now has {n_c} categories, {n_o} competitions")
