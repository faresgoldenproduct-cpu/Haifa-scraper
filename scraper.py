import os
import re
import json
import urllib.request
import urllib.error
from html import unescape
from datetime import datetime, timezone

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")


def insert_leads(leads):
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_KEY")

    url = f"{SUPABASE_URL.rstrip('/')}/rest/v1/leads"
    payload = json.dumps(leads).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {SUPABASE_KEY}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            print("Inserted leads response:", body)
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Supabase HTTP {e.code}: {err_body}")


def fetch_city_listings(url: str, city: str, now_iso: str) -> list[dict]:
    leads = []
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        for href, raw_text in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, flags=re.S | re.I):
            clean_text = " ".join(unescape(re.sub(r"<[^>]+>", " ", raw_text)).split())
            if len(clean_text) < 12:
                continue
            if any(k in clean_text for k in ["חדרים", "דירה", "קוטג", "פנטהאוז", "למכירה", "להשכרה"]):
                full_url = href if href.startswith("http") else f"https://www.yad2.co.il{href}"
                price_match = re.search
