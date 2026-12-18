import datetime
import json
import os
import time
import requests

GRAPH_API = "https://graph.facebook.com/v21.0"
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
GEMINI_MODELS = ["gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"]
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

CHANNEL_META = {
    "overthinking_seeker": {
        "name": "Overthinking Seeker",
        "niche": "Indian Hinglish daily-life curiosity / psychology / human body glitches / animated explainer Shorts & Reels",
    },
    "khaoftoon": {
        "name": "KhaofToon",
        "niche": "Indian Hinglish 2D animated horror stories / paranormal / 'ghar ke niyam' suspense Shorts & Reels",
    },
    "bgmi": {
        "name": "BGMI",
        "niche": "Indian BGMI / BGMI Air gaming news, lag-fix, leaks, updates, tips & gameplay Shorts & Reels",
    },
}

OVERVIEW_HEADERS = [
    "Audit Date",
    "Channel",
    "YT Handle",
    "YT Subs",
    "YT Lifetime Views",
    "YT Videos",
    "YT 28d Views",
    "YT 28d Watch Min",
    "YT 28d AVD (s)",
    "YT 28d AVP (%)",
    "YT 28d Net Subs",
    "FB Followers",
    "FB 28d Video Views",
    "FB 28d Engagements",
    "IG Followers",
    "IG Media Count",
    "IG Avg Reach",
    "IG Avg Interactions",
    "Status Notes",
]

CONTENT_HEADERS = [
    "Audit Date",
    "Channel",
    "Platform",
    "Published (IST)",
    "Duration",
    "Title / Caption",
    "Views / Reach",
    "Likes",
    "Comments",
    "Saves",
    "Shares",
]

AUDIT_HEADERS = [
    "Audit Date",
    "Channel",
    "Section",
    "Master Audit Content",
]


def load_config():
    raw = os.environ.get("AUDIT_CONFIG", "").strip()
    if not raw:
        raise ValueError("Missing AUDIT_CONFIG secret in GitHub Actions.")
    return json.loads(raw)


def _clean(val):
    if val is None:
        return None
    s = str(val).strip()
    return s or None


def _to_ist(iso_str):
    if not iso_str:
        return ""
    try:
        s = iso_str.replace("Z", "+00:00")
        if s.endswith("+0000"):
            s = s[:-5] + "+00:00"
        dt = datetime.datetime.fromisoformat(s).astimezone(IST)
        return dt.strftime("%Y-%m-%d %I:%M %p IST")
    except Exception:
        return iso_str


def get_yt_access_token(yt_cfg):
    client_id = _clean(yt_cfg.get("client_id"))
    client_secret = _clean(yt_cfg.get("client_secret"))
    refresh_token = _clean(yt_cfg.get("refresh_token"))
    if not (client_id and client_secret and refresh_token):
        return None
    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def fetch_youtube_audit(yt_cfg):
    try:
        token = get_yt_access_token(yt_cfg)
        if not token:
            return {"skipped": "Missing YouTube values in AUDIT_CONFIG"}
        headers = {"Authorization": f"Bearer {token}"}

        ch_resp = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet,statistics,contentDetails,status,brandingSettings", "mine": "true"},
            headers=headers,
            timeout=30,
        ).json()
        ch = ch_resp["items"][0]
        uploads_id = ch["contentDetails"]["relatedPlaylists"]["uploads"]

        pl_list = requests.get(
            "https://www.googleapis.com/youtube/v3/playlists",
            params={"part": "snippet,contentDetails", "mine": "true", "maxResults": 15},
            headers=headers,
            timeout=30,
        ).json()
        playlists = [
            {"title": p["snippet"]["title"], "item_count": p["contentDetails"]["itemCount"]}
            for p in pl_list.get("items", [])
        ]

        # Paginate all lifetime uploads (up to 500 videos per channel)
        vid_ids = []
        page_token = None
        while len(vid_ids) < 500:
            params = {"part": "contentDetails", "playlistId": uploads_id, "maxResults": 50}
            if page_token:
                params["pageToken"] = page_token
            pl_resp = requests.get(
                "https://www.googleapis.com/youtube/v3/playlistItems",
                params=params,
                headers=headers,
                timeout=30,
            ).json()
            items = pl_resp.get("items", [])
            vid_ids.extend(i["contentDetails"]["videoId"] for i in items)
            page_token = pl_resp.get("nextPageToken")
            if not page_token or not items:
                break

        all_videos = []
        for i in range(0, len(vid_ids), 50):
            batch = vid_ids[i:i + 50]
            v_resp = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "snippet,statistics,contentDetails,status", "id": ",".join(batch)},
                headers=headers,
                timeout=30,
            ).json()
            for v in v_resp.get("items", []):
                all_videos.append({
                    "id": v["id"],
                    "title": v["snippet"]["title"],
                    "description": (v["snippet"].get("description") or "")[:200],
                    "tags": v["snippet"].get("tags", [])[:15],
                    "published_at": v["snippet"]["publishedAt"],
                    "duration": v["contentDetails"]["duration"],
                    "privacy_status": v["status"].get("privacyStatus"),
                    "views": int(v["statistics"].get("viewCount", 0)),
                    "likes": int(v["statistics"].get("likeCount", 0)),
                    "comments": int(v["statistics"].get("commentCount", 0)),
                })

        end_date = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        start_date = (datetime.date.today() - datetime.timedelta(days=29)).isoformat()

        def yt_analytics(params):
            p = {"ids": "channel==MINE", "startDate": start_date, "endDate": end_date}
            p.update(params)
            return requests.get(
                "https://youtubeanalytics.googleapis.com/v2/reports",
                params=p,
                headers=headers,
                timeout=30,
            ).json()

        return {
            "channel_id": ch["id"],
            "channel_name": ch["snippet"]["title"],
            "custom_url": ch["snippet"].get("customUrl"),
            "description": ch["snippet"].get("description", ""),
            "country": ch["snippet"].get("country"),
            "statistics": ch["statistics"],
            "playlists": playlists,
            "analytics_28d_overview": yt_analytics({
                "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes,comments,shares",
            }),
            "analytics_28d_traffic_sources": yt_analytics({
                "dimensions": "insightTrafficSourceType",
                "metrics": "views,estimatedMinutesWatched",
                "sort": "-views",
            }),
            "analytics_28d_top_countries": yt_analytics({
                "dimensions": "country",
                "metrics": "views,estimatedMinutesWatched",
                "sort": "-views",
                "maxResults": 10,
            }),
            "analytics_28d_top_videos": yt_analytics({
                "dimensions": "video",
                "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained",
                "sort": "-views",
                "maxResults": 20,
            }),
            "all_videos": all_videos,
        }
    except Exception as e:
        return {"error": str(e)}


def fetch_facebook_audit(meta_cfg):
    try:
        user_token = _clean(meta_cfg.get("meta_user_token"))
        page_id = _clean(meta_cfg.get("fb_page_id"))
        if not (user_token and page_id):
            return {"skipped": "Missing Facebook values in AUDIT_CONFIG"}

        page_info = requests.get(
            f"{GRAPH_API}/{page_id}",
            params={
                "fields": "name,username,about,category,followers_count,fan_count,link,access_token",
                "access_token": user_token,
            },
            timeout=30,
        ).json()
        page_token = page_info.get("access_token", user_token)

        reels = []
        next_url = f"{GRAPH_API}/{page_id}/video_reels"
        params = {
            "fields": "id,description,created_time,length,views,likes.summary(true),comments.summary(true)",
            "limit": 50,
            "access_token": page_token,
        }
        while next_url and len(reels) < 500:
            r_resp = requests.get(next_url, params=params, timeout=30).json()
            params = None
            data = r_resp.get("data", [])
            for r in data:
                reels.append({
                    "id": r.get("id"),
                    "created_time": r.get("created_time"),
                    "description": (r.get("description") or "")[:180],
                    "length_sec": r.get("length"),
                    "views": r.get("views"),
                    "likes": r.get("likes", {}).get("summary", {}).get("total_count", 0),
                    "comments": r.get("comments", {}).get("summary", {}).get("total_count", 0),
                })
            next_url = r_resp.get("paging", {}).get("next") if data else None

        insights = {}
        for metric in ["page_impressions_unique", "page_post_engagements", "page_views_total", "page_follows", "page_video_views"]:
            r = requests.get(
                f"{GRAPH_API}/{page_id}/insights",
                params={"metric": metric, "period": "days_28", "access_token": page_token},
                timeout=30,
            ).json()
            if "data" in r and r["data"]:
                insights[metric] = r["data"][0].get("values", [])[-1:]

        return {
            "page_name": page_info.get("name"),
            "username": page_info.get("username"),
            "category": page_info.get("category"),
            "about": page_info.get("about"),
            "followers_count": page_info.get("followers_count"),
            "fan_count": page_info.get("fan_count"),
            "insights_28d": insights,
            "all_reels": reels,
        }
    except Exception as e:
        return {"error": str(e)}


def fetch_instagram_audit(meta_cfg):
    try:
        token = _clean(meta_cfg.get("meta_user_token"))
        ig_id = _clean(meta_cfg.get("ig_account_id"))
        if not (token and ig_id):
            return {"skipped": "Missing Instagram values in AUDIT_CONFIG"}

        profile = requests.get(
            f"{GRAPH_API}/{ig_id}",
            params={
                "fields": "username,name,biography,followers_count,follows_count,media_count",
                "access_token": token,
            },
            timeout=30,
        ).json()

        media_items = []
        next_url = f"{GRAPH_API}/{ig_id}/media"
        params = {
            "fields": "id,caption,media_type,media_product_type,timestamp,like_count,comments_count",
            "limit": 50,
            "access_token": token,
        }
        while next_url and len(media_items) < 300:
            m_resp = requests.get(next_url, params=params, timeout=30).json()
            params = None
            data = m_resp.get("data", [])
            for m in data:
                ins = requests.get(
                    f"{GRAPH_API}/{m['id']}/insights",
                    params={"metric": "reach,saved,shares,total_interactions", "access_token": token},
                    timeout=30,
                ).json()
                metrics = {d["name"]: d["values"][0]["value"] for d in ins.get("data", []) if d.get("values")}

                sample_comments = []
                if len(media_items) < 10 and m.get("comments_count", 0) > 0:
                    c_resp = requests.get(
                        f"{GRAPH_API}/{m['id']}/comments",
                        params={"fields": "text,timestamp", "limit": 10, "access_token": token},
                        timeout=30,
                    ).json()
                    sample_comments = [c.get("text", "")[:120] for c in c_resp.get("data", [])]

                media_items.append({
                    "timestamp": m.get("timestamp"),
                    "type": m.get("media_product_type") or m.get("media_type"),
                    "caption": (m.get("caption") or "")[:180],
                    "likes": m.get("like_count", 0),
                    "comments": m.get("comments_count", 0),
                    "insights": metrics,
                    "sample_comments": sample_comments,
                })
            next_url = m_resp.get("paging", {}).get("next") if data else None

        return {
            "profile": profile,
            "all_media": media_items,
        }
    except Exception as e:
        return {"error": str(e)}


# --- Google Sheets Sync ---

def _get_sheets_context():
    sa_raw = _clean(os.environ.get("GSHEET_SA_JSON"))
    sheet_id = _clean(os.environ.get("GSHEET_ID"))
    if not (sa_raw and sheet_id):
        raise ValueError("Missing GSHEET_ID or GSHEET_SA_JSON secret in GitHub Actions.")
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request as GoogleAuthRequest

    info = json.loads(sa_raw)
    creds = service_account.Credentials.from_service_account_info(
        info,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    creds.refresh(GoogleAuthRequest())
    headers = {"Authorization": f"Bearer {creds.token}", "Content-Type": "application/json"}
    return sheet_id, headers


def _ensure_tabs(sheet_id, headers, tab_headers):
    meta = requests.get(
        f"{SHEETS_API}/{sheet_id}",
        params={"fields": "sheets.properties.title"},
        headers=headers,
        timeout=30,
    )
    meta.raise_for_status()
    existing = {s["properties"]["title"] for s in meta.json().get("sheets", [])}

    add_reqs = [
        {"addSheet": {"properties": {"title": name}}}
        for name in tab_headers
        if name not in existing
    ]
    if add_reqs:
        requests.post(
            f"{SHEETS_API}/{sheet_id}:batchUpdate",
            headers=headers,
            json={"requests": add_reqs},
            timeout=30,
        ).raise_for_status()

    for tab, hdr in tab_headers.items():
        r = requests.get(
            f"{SHEETS_API}/{sheet_id}/values/{tab}!A1:A1",
            headers=headers,
            timeout=30,
        ).json()
        if not r.get("values"):
            requests.put(
                f"{SHEETS_API}/{sheet_id}/values/{tab}!A1",
                params={"valueInputOption": "RAW"},
                headers=headers,
                json={"values": [hdr]},
                timeout=30,
            ).raise_for_status()


def _append_rows(sheet_id, headers, tab, rows):
    if not rows:
        return
    requests.post(
        f"{SHEETS_API}/{sheet_id}/values/{tab}!A1:append",
        params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"},
        headers=headers,
        json={"values": rows},
        timeout=30,
    ).raise_for_status()


def _replace_tab_rows(sheet_id, headers, tab, end_col, rows):
    requests.post(
        f"{SHEETS_API}/{sheet_id}/values/{tab}!A2:{end_col}:clear",
        headers=headers,
        timeout=30,
    ).raise_for_status()
    if rows:
        requests.put(
            f"{SHEETS_API}/{sheet_id}/values/{tab}!A2",
            params={"valueInputOption": "USER_ENTERED"},
            headers=headers,
            json={"values": rows},
            timeout=30,
        ).raise_for_status()


def sync_metrics_to_sheets(sheet_id, headers, all_raw_data):
    _ensure_tabs(
        sheet_id,
        headers,
        {
            "Weekly_Overview": OVERVIEW_HEADERS,
            "Recent_Content": CONTENT_HEADERS,
            "Master_Audit": AUDIT_HEADERS,
        },
    )

    overview_rows = []
    content_rows = []

    for raw in all_raw_data:
        today = raw["audit_date"]
        name = raw["channel_label"]
        notes = []

        yt = raw.get("youtube", {})
        yt_handle = yt_subs = yt_views = yt_vids = ""
        yt_28_v = yt_28_m = yt_28_avd = yt_28_avp = yt_28_ns = ""
        if "error" in yt:
            notes.append(f"YT error: {yt['error'][:80]}")
        elif "skipped" in yt:
            notes.append("YT skipped")
        else:
            st = yt.get("statistics", {})
            yt_handle = yt.get("custom_url", "")
            yt_subs = int(st.get("subscriberCount", 0))
            yt_views = int(st.get("viewCount", 0))
            yt_vids = int(st.get("videoCount", 0))
            an = yt.get("analytics_28d_overview", {})
            if an.get("rows"):
                row = an["rows"][0]
                yt_28_v, yt_28_m, yt_28_avd, yt_28_avp = row[0], row[1], row[2], row[3]
                yt_28_ns = row[4] - row[5]
            elif "error" in an:
                notes.append("YT Analytics API disabled")

            for v in yt.get("all_videos", []):
                content_rows.append([
                    today, name, "YouTube", _to_ist(v.get("published_at")),
                    v.get("duration", ""), v.get("title", ""),
                    v.get("views", 0), v.get("likes", 0), v.get("comments", 0), "", "",
                ])

        fb = raw.get("facebook", {})
        fb_fol = fb_vviews = fb_eng = ""
        if "error" in fb:
            notes.append(f"FB error: {fb['error'][:80]}")
        elif "skipped" in fb:
            notes.append("FB skipped")
        else:
            fb_fol = fb.get("followers_count", "")
            ins = fb.get("insights_28d", {})
            if ins.get("page_video_views"):
                fb_vviews = ins["page_video_views"][0].get("value", "")
            if ins.get("page_post_engagements"):
                fb_eng = ins["page_post_engagements"][0].get("value", "")

            for r in fb.get("all_reels", []):
                content_rows.append([
                    today, name, "Facebook Reel", _to_ist(r.get("created_time")),
                    f"{r.get('length_sec', '')}s", (r.get("description") or "").replace("\n", " ")[:120],
                    r.get("views", 0), r.get("likes", 0), r.get("comments", 0), "", "",
                ])

        ig = raw.get("instagram", {})
        ig_fol = ig_media = ig_avg_reach = ig_avg_int = ""
        if "error" in ig:
            notes.append(f"IG error: {ig['error'][:80]}")
        elif "skipped" in ig:
            notes.append("IG skipped")
        else:
            prof = ig.get("profile", {})
            ig_fol = prof.get("followers_count", "")
            ig_media = prof.get("media_count", "")
            items = ig.get("all_media", [])
            reaches = [m.get("insights", {}).get("reach") for m in items if m.get("insights", {}).get("reach") is not None]
            inters = [m.get("insights", {}).get("total_interactions") for m in items if m.get("insights", {}).get("total_interactions") is not None]
            if reaches:
                ig_avg_reach = round(sum(reaches) / len(reaches), 1)
            if inters:
                ig_avg_int = round(sum(inters) / len(inters), 1)

            for m in items:
                mi = m.get("insights", {})
                content_rows.append([
                    today, name, "Instagram Reel", _to_ist(m.get("timestamp")),
                    "", (m.get("caption") or "").replace("\n", " ")[:120],
                    mi.get("reach", ""), m.get("likes", 0), m.get("comments", 0),
                    mi.get("saved", ""), mi.get("shares", ""),
                ])

        overview_rows.append([
            today, name, yt_handle, yt_subs, yt_views, yt_vids,
            yt_28_v, yt_28_m, yt_28_avd, yt_28_avp, yt_28_ns,
            fb_fol, fb_vviews, fb_eng,
            ig_fol, ig_media, ig_avg_reach, ig_avg_int,
            " | ".join(notes) or "OK",
        ])

    _append_rows(sheet_id, headers, "Weekly_Overview", overview_rows)
    _replace_tab_rows(sheet_id, headers, "Recent_Content", "K", content_rows)
    print(f"Synced metrics: {len(overview_rows)} overview rows, {len(content_rows)} lifetime content rows.")


# --- 27-Part Gemini Master Audit ---

def call_gemini(api_key, prompt, use_search=False):
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    search_modes = [True, False] if use_search else [False]
    errors = []

    for mode in search_modes:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": 8192},
        }
        if mode:
            payload["tools"] = [{"google_search": {}}]

        for model in GEMINI_MODELS:
            for attempt in range(2):
                try:
                    resp = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                        headers=headers,
                        json=payload,
                        timeout=300,
                    )
                    if resp.ok:
                        parts = resp.json()["candidates"][0]["content"]["parts"]
                        return "\n".join(p.get("text", "") for p in parts if "text" in p)
                    if resp.status_code in (429, 500, 503, 504) and attempt == 0:
                        time.sleep(25)
                        continue
                    errors.append(f"{model}(search={mode}): {resp.status_code} {resp.text[:120]}")
                    break
                except requests.exceptions.RequestException as ex:
                    errors.append(f"{model}(search={mode}): {type(ex).__name__}")
                    break
    raise RuntimeError("All Gemini models failed -> " + " | ".join(errors))


def _compact_for_llm(raw_data):
    """Trim video/reel arrays to latest 25 per platform for clean LLM prompt size while keeping full 28d analytics."""
    c = json.loads(json.dumps(raw_data))
    if "all_videos" in c.get("youtube", {}):
        c["youtube"]["recent_25_videos"] = c["youtube"].pop("all_videos")[:25]
    if "all_reels" in c.get("facebook", {}):
        c["facebook"]["recent_25_reels"] = c["facebook"].pop("all_reels")[:25]
    if "all_media" in c.get("instagram", {}):
        c["instagram"]["recent_25_media"] = c["instagram"].pop("all_media")[:25]
    return json.dumps(c, indent=2, ensure_ascii=False)


def _chunk_cell(text, limit=45000):
    if len(text) <= limit:
        return [text]
    return [text[i:i + limit] for i in range(0, len(text), limit)]


def generate_27_part_audit_rows(api_key, name, niche, raw_data, today):
    data_str = _compact_for_llm(raw_data)
    rules = f"""
STRICT RESEARCH & EVIDENCE RULES (Audit Date: {today} | Brand: {name}):
- Language: Natural Hinglish (clean Markdown headings, tables, bullet points).
- Never invent views, followers, CTR, impressions, retention, or competitor numbers. Clearly mark unavailable API metrics as "Unavailable via API (Manual Studio Screenshot Required)".
- If any platform shows "skipped", state clearly that its values are not configured yet and do not fabricate metrics for it.
- Separate Facts, Estimates, Assumptions, and Recommendations clearly.
- Never automatically blame "shadowban" — diagnose with evidence first.
"""

    passes = [
        (
            "Parts 1–10: Account Health, Retention & Zero-Views Diagnosis",
            False,
            f"""Act as a World-Class Social Media Growth Strategist, YouTube/Facebook/Instagram Algorithm Analyst & Retention Expert.
{rules}
Using the LIVE JSON analytics below for **{name}**, deliver **PARTS 1 to 10** in full depth:
- PART 1: COMPLETE ACCOUNT HEALTH AUDIT (YouTube, Facebook, Instagram separately with Score /100)
- PART 2: LATEST 10–20 CONTENT AUDIT (topic, hook, views/reach/retention/saves/shares, why it won or failed)
- PART 3: YOUTUBE DEEP AUDIT (growth, watch time, AVD, AVP, retention drop reasons, traffic sources, playlists, monetization)
- PART 4: FACEBOOK DEEP AUDIT (Reels reach, engagement, bonus/monetization, policy risks)
- PART 5: INSTAGRAM DEEP AUDIT (Reels reach, saves/shares, follower conversion bottleneck, comments)
- PART 6: ZERO VIEWS DIAGNOSIS (evidence-based check — no blind shadowban claims)
- PART 7: LOW VIEWS & REACH PROBLEM DIAGNOSIS (Problem | Evidence | Root Cause | Fix | Priority)
- PART 8: PLATFORM-SPECIFIC ZERO VIEWS TROUBLESHOOTING
- PART 9: DAY 1 VIEWS GENERATION STRATEGY
- PART 10: FIX UNDERPERFORMING VIDEOS & POSTS (Keep vs Edit vs Repackage)

LIVE ANALYTICS JSON:
{data_str}""",
        ),
        (
            "Parts 11–18: Competitors, Trends, Audience Psychology & SEO",
            True,
            f"""Act as a Competitor Intelligence Researcher, SEO Specialist & Audience Psychologist.
{rules}
Use Google Search to research REAL, CURRENT (as of {today}) competitors and trending topics in this exact niche ({niche}).
Deliver **PARTS 11 to 18** in full depth:
- PART 11: COMPETITOR INTELLIGENCE (10 real competitors across YT/FB/IG)
- PART 12: MARKET & NICHE RESEARCH (rising Hinglish keywords & demand)
- PART 13: VIRAL & TRENDING CONTENT RADAR (Today, Next 7d, 15d, 30d)
- PART 14: AUDIENCE PSYCHOLOGY (what subscribers love, why they drop off, emotional triggers)
- PART 15: CONTENT GAP ANALYSIS
- PART 16: SEO & DISCOVERABILITY AUDIT (YT, FB, IG)
- PART 17: HOOK, STORYTELLING & RETENTION AUDIT (first 3 sec, pacing, loops, CTAs)
- PART 18: FOLLOWER QUALITY & ENGAGEMENT AUDIT

CREATOR LIVE DATA:
{data_str}""",
        ),
        (
            "Parts 19–22: Monetization, 30 Viral Ideas & 30-Day Calendar",
            False,
            f"""Act as a Chief Content Officer & Monetization Strategist.
{rules}
Deliver **PARTS 19 to 22** cleanly and concisely:
- PART 19: MONETIZATION & BRAND AUDIT (YT, FB bonus/monetization, IG, sponsors)
- PART 20: CONTENT REPURPOSING STRATEGY (1 idea across YT/FB/IG)
- PART 21: NEXT 30 VIRAL CONTENT IDEAS (non-repetitive table: #, Topic, Title, 3-Sec Hook, Format, Platform, Priority /100)
- PART 22: 30-DAY CONTENT CALENDAR (Day 1 to Day 30 compact table)

CREATOR LIVE DATA:
{data_str}""",
        ),
        (
            "Parts 23–27: Growth Roadmap, Risks, KPIs & Final Scorecard",
            False,
            f"""Act as a Chief Growth Strategist & Algorithm Risk Auditor.
{rules}
Deliver **PARTS 23 to 27** in full depth:
- PART 23: COMPETITOR-BEATING GROWTH STRATEGY (7d, 15d, 30d, 60d, 90d roadmap)
- PART 24: RISK, COPYRIGHT & POLICY AUDIT
- PART 25: WEEKLY PERFORMANCE DASHBOARD (KPIs & targets)
- PART 26: ZERO VIEWS EMERGENCY ACTION PLAN
- PART 27: FINAL PROFESSIONAL AUDIT REPORT (Overall Score /100, Platform Scores, Top 10 Strengths, Top 10 Weaknesses, Top 5 Next Videos to Publish, Top 10 Immediate Fixes, Biggest Blockers)

CREATOR LIVE DATA:
{data_str}""",
        ),
    ]

    rows = []
    for idx, (label, use_search, prompt) in enumerate(passes):
        text = call_gemini(api_key, prompt, use_search=use_search)
        chunks = _chunk_cell(text)
        for c_idx, chunk in enumerate(chunks):
            sec = label if len(chunks) == 1 else f"{label} ({c_idx + 1}/{len(chunks)})"
            rows.append([today, name, sec, chunk])
        if idx < len(passes) - 1:
            time.sleep(15)
    return rows


def main():
    config = load_config()
    gemini_key = _clean(os.environ.get("GEMINI_API_KEY"))
    run_audit = os.environ.get("RUN_27_PART_AUDIT", "true").strip().lower() != "false"

    channels_cfg = config.get("channels", {})
    all_slugs = list(channels_cfg.keys())
    target = os.environ.get("TARGET_CHANNEL", "all").strip().lower() or "all"
    selected_slugs = all_slugs if target == "all" else [s for s in all_slugs if s == target]
    if not selected_slugs:
        raise ValueError(f"Channel '{target}' not found in AUDIT_CONFIG['channels'].")

    today = datetime.date.today().isoformat()
    all_raw_data = []
    jobs = []

    # Step 1: Fetch full lifetime data + 28d deep analytics for all selected channels
    for slug in selected_slugs:
        ch_cfg = channels_cfg[slug] or {}
        meta = CHANNEL_META.get(slug, {"name": slug, "niche": "Indian Hinglish short-form content"})
        name = ch_cfg.get("name") or meta["name"]
        niche = ch_cfg.get("niche") or meta["niche"]
        print(f"=== Fetching full data for {name} ({slug}) ===")
        raw_data = {
            "audit_date": today,
            "channel_slug": slug,
            "channel_label": name,
            "youtube": fetch_youtube_audit(ch_cfg.get("youtube", {})),
            "facebook": fetch_facebook_audit(ch_cfg.get("meta", {})),
            "instagram": fetch_instagram_audit(ch_cfg.get("meta", {})),
        }
        all_raw_data.append(raw_data)
        jobs.append((slug, name, niche, raw_data))

    # Step 2: Sync Weekly_Overview + Recent_Content to Google Sheets IMMEDIATELY
    sheet_id, sheet_headers = _get_sheets_context()
    sync_metrics_to_sheets(sheet_id, sheet_headers, all_raw_data)

    # Step 3: Generate full 27-Part Master Audit per channel and write to Master_Audit tab
    if run_audit and gemini_key:
        audit_rows = []
        for idx, (slug, name, niche, raw_data) in enumerate(jobs):
            try:
                print(f"=== Generating 27-Part Master Audit for {name} ===")
                rows = generate_27_part_audit_rows(gemini_key, name, niche, raw_data, today)
                audit_rows.extend(rows)
                print(f"Completed 27-Part Master Audit for {name}!")
            except Exception as e:
                print(f"Gemini audit failed for {name}: {e}")
                audit_rows.append([today, name, "ERROR", f"Gemini temporary error: {e}"])
            if idx < len(jobs) - 1:
                time.sleep(20)

        # Refresh Master_Audit tab with latest complete 27-part reports (no clutter)
        sheet_id, sheet_headers = _get_sheets_context()
        _replace_tab_rows(sheet_id, sheet_headers, "Master_Audit", "D", audit_rows)
        print(f"Master_Audit tab updated with {len(audit_rows)} sections!")
    else:
        print("27-Part Master Audit skipped (RUN_27_PART_AUDIT=false or GEMINI_API_KEY missing).")


if __name__ == "__main__":
    main()
