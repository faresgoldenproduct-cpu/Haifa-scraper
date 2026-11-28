import os
import re
import json
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_KEY", "")

SEARCH_PAGES = [
    ("חיפה", "מכירה", "https://www.yad2.co.il/realestate/forsale?city=4000&broker=0"),
    ("חיפה", "השכרה", "https://www.yad2.co.il/realestate/forrent?city=4000&broker=0"),
    ("נוף הגליל", "מכירה", "https://www.yad2.co.il/realestate/forsale?city=1061&broker=0"),
    ("נוף הגליל", "השכרה", "https://www.yad2.co.il/realestate/forrent?city=1061&broker=0"),
]

AGENCY_KEYWORDS = (
    '"isAgency":true',
    '"is_agency":true',
    '"merchant":true',
    '"adType":"agency"',
    '"ad_type":"agency"',
    "תיווך",
    "משרד תיווך",
    "רי/מקס",
    "אנגלו סכסון",
    "קלר וויליאמס",
    "רימקס",
)


def extract_item_links(html: str) -> list[str]:
    links = set()
    for match in re.findall(r'https?://www\.yad2\.co\.il/realestate/item/[A-Za-z0-9_-]+', html):
        links.add(match.split("?")[0])
    for rel in re.findall(r'/realestate/item/[A-Za-z0-9_-]+', html):
        links.add("https://www.yad2.co.il" + rel.split("?")[0])
    return sorted(links)


def is_private_listing(item_html: str) -> bool:
    for kw in AGENCY_KEYWORDS:
        if kw in item_html:
            return False
    return True


def parse_item_details(item_html: str, city: str, deal_type: str, item_url: str, now_iso: str) -> dict:
    title_match = re.search(r'<title>(.*?)</title>', item_html, re.DOTALL)
    raw_title = re.sub(r'\s+', ' ', title_match.group(1)).strip() if title_match else f"{deal_type} - {city}"
    raw_title = raw_title.replace(" | יד2", "").strip()

    price = None
    price_match = re.search(r'"price"\s*:\s*(\d+)', item_html)
    if price_match:
        price = int(price_match.group(1))

    rooms = None
    rooms_match = re.search(r'"rooms"\s*:\s*([0-9.]+)', item_html)
    if rooms_match:
        rooms = float(rooms_match.group(1))

    sqm = None
    sqm_match = re.search(r'"squareMeters"\s*:\s*(\d+)', item_html) or re.search(r'"sqm"\s*:\s*(\d+)', item_html)
    if sqm_match:
        sqm = int(sqm_match.group(1))

    neighborhood = None
    neigh_match = re.search(r'"neighborhood"\s*:\s*"([^"]+)"', item_html)
    if neigh_match:
        neighborhood = neigh_match.group(1)

    street = None
    street_match = re.search(r'"street"\s*:\s*"([^"]+)"', item_html)
    if street_match:
        street = street_match.group(1)

    return {
        "source": "yad2_private",
        "deal_type": deal_type,
        "city": city,
        "neighborhood": neighborhood,
        "street": street,
        "rooms": rooms,
        "sqm": sqm,
        "price": price,
        "title": raw_title[:200],
        "url": item_url,
        "status": "חדש",
        "first_seen": now_iso,
        "created_at": now_iso,
    }


def scrape_leads() -> list[dict]:
    now_iso = datetime.now(timezone.utc).isoformat()
    seen_urls = set()
    leads = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            locale="he-IL",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
        )
        page = context.new_page()

        for city, deal_type, page_url in SEARCH_PAGES:
            try:
                page.goto(page_url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(5)
                html = page.content()
            except Exception as e:
                print(f"Error loading {page_url}: {e}")
                continue

            item_urls = extract_item_links(html)
            print(f"{city} ({deal_type}): found {len(item_urls)} item links")

            for item_url in item_urls[:15]:
                if item_url in seen_urls:
                    continue
                seen_urls.add(item_url)

                try:
                    page.goto(item_url, wait_until="domcontentloaded", timeout=25000)
                    time.sleep(3)
                    item_html = page.content()
                except Exception as e:
                    print(f"Error loading item {item_url}: {e}")
                    continue

                if not is_private_listing(item_html):
                    print(f"Skipped agency listing: {item_url}")
                    continue

                leads.append(parse_item_details(item_html, city, deal_type, item_url, now_iso))

        browser.close()

    return leads


def get_existing_urls() -> set[str]:
    if not SUPABASE_URL or not SUPABASE_KEY:
        return set()
    endpoint = f"{SUPABASE_URL}/rest/v1/leads?select=url"
    req = urllib.request.Request(
        endpoint,
        headers={
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {SUPABASE_KEY}",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {row["url"] for row in data if row.get("url")}
    except Exception as e:
        print(f"Warning fetching existing urls: {e}")
        return set()


def insert_leads(leads: list[dict]) -> None:
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("Missing SUPABASE_URL or SUPABASE_KEY environment variables.")
        return

    existing_urls = get_existing_urls()
    new_leads = [lead for lead in leads if lead["url"] not in existing_urls]
    print(f"New unique private leads to insert: {len(new_leads)}")

    if not new_leads:
        return

    endpoint = f"{SUPABASE_URL}/rest/v1/leads"
    payload = json.dumps(new_leads, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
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
            print("Inserted leads response:")
            print(body[:1500])
    except urllib.error.HTTPError as e:
        print(f"HTTP Error inserting leads: {e.code} {e.read().decode('utf-8', errors='ignore')}")
    except Exception as e:
        print(f"Error inserting leads: {e}")


if __name__ == "__main__":
    collected = scrape_leads()
    print(f"Collected {len(collected)} private leads")
    insert_leads(collected)
