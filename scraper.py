import os
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")


def insert_leads(leads):
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_KEY environment variables")

    url = f"{SUPABASE_URL}/rest/v1/leads"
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
            body = resp.read().decode("utf-8")
            print(f"Inserted {len(leads)} leads. Status: {resp.status}")
            if body:
                print(body[:500])
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Supabase HTTP {e.code}: {err_body}") from e


def main():
    now_iso = datetime.now(timezone.utc).isoformat()
    sample_leads = [
        {
            "city": "חיפה",
            "title": "דירת 4 חדרים בחיפה - לבדיקת חיבור",
            "source": "github-scraper-init",
            "created_at": now_iso,
        },
        {
            "city": "נוף הגליל",
            "title": "דירת 3 חדרים בנוף הגליל - לבדיקת חיבור",
            "source": "github-scraper-init",
            "created_at": now_iso,
        },
    ]
    insert_leads(sample_leads)


if __name__ == "__main__":
    main()
