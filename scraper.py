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
