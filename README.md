# LeadHunter V6

Business + e-commerce prospecting dashboard with Supabase persistence.

## Two target modes
- **Auto**: bounded OpenStreetMap public business listing discovery in an operator-selected area, only listings with public website fields, maximum 50 websites per run.
- **Manually Target**: research user-entered business websites.

This is not an unrestricted crawler across 10,000+ websites. Broad indiscriminate email harvesting and private account discovery are not provided. Auto source breadth can be expanded responsibly with approved/licensed directory or search APIs, honoring each provider's terms, quota, and privacy requirements.

## Supabase setup
1. Create a project at https://supabase.com.
2. Open SQL Editor and run `supabase_schema.sql`.
3. In Project Settings / API, copy Project URL and the **service_role** key. Treat service_role as a highly sensitive server secret.
4. Create a private GitHub repository and upload `app.py`, `requirements.txt`, and this README. Do not upload keys or `.streamlit/secrets.toml`.
5. Deploy from https://share.streamlit.io.
6. In Streamlit app Settings / Secrets, configure:

```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_SERVICE_ROLE_KEY = "YOUR_SERVICE_ROLE_KEY"
LEADHUNTER_ADMIN_PASSWORD = "A_LONG_RANDOM_PASSWORD"
```

Keep the repo private. Never paste the service role key into chat, commit it, or expose it to browser-side code. If it is exposed, rotate it immediately.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Data and limitations
- Uses Supabase REST for persistent lead/event rows.
- Current dashboard requests at most 1,000 rows for display/export.
- Public email extraction is best-effort, not verification of mailbox existence or consent.
- PayPal markers indicate page-level integration references only, not active account status.
- Auto mode uses public OSM business listings with websites and is capped per run. Respect rate limits and applicable terms.
- Free-tier quotas, sleeping, bandwidth, and service limits change. No claim of unlimited or 24/7 free hosting.
- Protect the app with an access password and deploy only for authorized operators. Service-role backend access means anyone able to operate the app can trigger actions available in the UI.
