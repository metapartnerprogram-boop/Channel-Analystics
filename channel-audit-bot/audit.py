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
        "niche": "Indian Hinglish psychology / daily life facts / health glitches / animated explainer Shorts & Reels",
    },
    "khaoftoon": {
        "name": "KhaofToon",
        "niche": "Indian Hinglish 2D animated horror stories / paranormal / 'ghar ke niyam' suspense Shorts & Reels",
    },
    "bgmi": {
        "name": "BGMI",
        "niche": "Indian BGMI / Battlegrounds Mobile India gaming news, leaks, updates, tips & gameplay Shorts & Reels",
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

        pl_resp = requests.get(
            "https://www.googleapis.com/youtube/v3/playlistItems",
            params={"part": "contentDetails", "playlistId": uploads_id, "maxResults": 20},
            headers=headers,
            timeout=30,
        ).json()
        vid_ids = [i["contentDetails"]["videoId"] for i in pl_resp.get("items", [])]

        recent_videos = []
        if vid_ids:
            v_resp = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "snippet,statistics,contentDetails,status", "id": ",".join(vid_ids)},
                headers=headers,
                timeout=30,
            ).json()
            for v in v_resp.get("items", []):
                recent_videos.append({
                    "id": v["id"],
                    "title": v["snippet"]["title"],
                    "description": (v["snippet"].get("description") or "")[:200],
                    "tags": v["snippet"].get("tags", [])[:15],
                    "published_at": v["snippet"]["publishedAt"],
                    "duration": v["contentDetails"]["duration"],
                    "privacy_status": v["status"].get("privacyStatus"),
                    "upload_status": v["status"].get("uploadStatus"),
                    "made_for_kids": v["status"].get("madeForKids"),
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
            "recent_20_videos": recent_videos,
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
                "fields": "name,username,about,category,followers_count,fan_count,link,website,access_token",
                "access_token": user_token,
            },
            timeout=30,
        ).json()
        page_token = page_info.get("access_token", user_token)

        reels_resp = requests.get(
            f"{GRAPH_API}/{page_id}/video_reels",
            params={
                "fields": "id,description,created_time,length,permalink_url,views,likes.summary(true),comments.summary(true)",
                "limit": 20,
                "access_token": page_token,
            },
            timeout=30,
        ).json()
        reels = [
            {
                "id": r.get("id"),
                "created_time": r.get("created_time"),
                "description": (r.get("description") or "")[:180],
                "length_sec": r.get("length"),
                "views": r.get("views"),
                "likes": r.get("likes", {}).get("summary", {}).get("total_count", 0),
                "comments": r.get("comments", {}).get("summary", {}).get("total_count", 0),
            }
            for r in reels_resp.get("data", [])
        ]

        videos_resp = requests.get(
            f"{GRAPH_API}/{page_id}/videos",
            params={
                "fields": "id,title,description,created_time,length,views,likes.summary(true),comments.summary(true)",
                "limit": 15,
                "access_token": page_token,
            },
            timeout=30,
        ).json()
        videos = [
            {
                "id": v.get("id"),
                "created_time": v.get("created_time"),
                "title": v.get("title"),
                "description": (v.get("description") or "")[:150],
                "length_sec": v.get("length"),
                "views": v.get("views"),
                "likes": v.get("likes", {}).get("summary", {}).get("total_count", 0),
                "comments": v.get("comments", {}).get("summary", {}).get("total_count", 0),
            }
            for v in videos_resp.get("data", [])
        ]

        posts_resp = requests.get(
            f"{GRAPH_API}/{page_id}/posts",
            params={
                "fields": "id,message,created_time,shares,likes.summary(true),comments.summary(true)",
                "limit": 15,
                "access_token": page_token,
            },
            timeout=30,
        ).json()
        posts = [
            {
                "created_time": p.get("created_time"),
                "message": (p.get("message") or "")[:150],
                "likes": p.get("likes", {}).get("summary", {}).get("total_count", 0),
                "comments": p.get("comments", {}).get("summary", {}).get("total_count", 0),
                "shares": p.get("shares", {}).get("count", 0),
            }
            for p in posts_resp.get("data", [])
        ]

        insights = {}
        for metric in [
            "page_impressions_unique",
            "page_post_engagements",
            "page_views_total",
            "page_follows",
            "page_video_views",
        ]:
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
            "link": page_info.get("link"),
            "followers_count": page_info.get("followers_count"),
            "fan_count": page_info.get("fan_count"),
            "insights_28d": insights,
            "recent_reels": reels,
            "recent_videos": videos,
            "recent_posts": posts,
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
                "fields": "username,name,biography,website,followers_count,follows_count,media_count",
                "access_token": token,
            },
            timeout=30,
        ).json()

        media_resp = requests.get(
            f"{GRAPH_API}/{ig_id}/media",
            params={
                "fields": "id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink",
                "limit": 20,
                "access_token": token,
            },
            timeout=30,
        ).json()

        media_items = []
        for idx, m in enumerate(media_resp.get("data", [])):
            ins = requests.get(
                f"{GRAPH_API}/{m['id']}/insights",
                params={"metric": "reach,saved,shares,total_interactions", "access_token": token},
                timeout=30,
            ).json()
            metrics = {d["name"]: d["values"][0]["value"] for d in ins.get("data", []) if d.get("values")}

            sample_comments = []
            if idx < 5 and m.get("comments_count", 0) > 0:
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

        return {
            "profile": profile,
            "recent_20_media": media_items,
        }
    except Exception as e:
        return {"error": str(e)}


# --- Google Sheets Auto-Sync ---

def _get_sheets_token():
    sa_raw = _clean(os.environ.get("GSHEET_SA_JSON"))
    sheet_id = _clean(os.environ.get("GSHEET_ID"))
    if not (sa_raw and sheet_id):
        return None, None
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request as GoogleAuthRequest

    info = json.loads(sa_raw)
    creds = service_account.Credentials.from_service_account_info(
        info,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    creds.refresh(GoogleAuthRequest())
    return sheet_id, creds.token


def _ensure_tabs(sheet_id, headers, tab_headers):
    meta = requests.get(f"{SHEETS_API}/{sheet_id}", params={"fields": "sheets.properties.title"}, headers=headers, timeout=30)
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


def sync_to_google_sheets(all_raw_data):
    sheet_id, token = _get_sheets_token()
    if not sheet_id:
        print("Google Sheets sync skipped (GSHEET_ID or GSHEET_SA_JSON not set).")
        return

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    _ensure_tabs(
        sheet_id,
        headers,
        {"Weekly_Overview": OVERVIEW_HEADERS, "Recent_Content": CONTENT_HEADERS},
    )

    overview_rows = []
    content_rows = []

    for raw in all_raw_data:
        today = raw["audit_date"]
        name = raw["channel_label"]
        notes = []

        # YouTube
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
                yt_28_v = row[0]
                yt_28_m = row[1]
                yt_28_avd = row[2]
                yt_28_avp = row[3]
                yt_28_ns = row[4] - row[5]
            elif "error" in an:
                notes.append("YT Analytics API disabled")

            for v in yt.get("recent_20_videos", []):
                content_rows.append([
                    today, name, "YouTube", _to_ist(v.get("published_at")),
                    v.get("duration", ""), v.get("title", ""),
                    v.get("views", 0), v.get("likes", 0), v.get("comments", 0), "", "",
                ])

        # Facebook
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

            for r in fb.get("recent_reels", []):
                content_rows.append([
                    today, name, "Facebook Reel", _to_ist(r.get("created_time")),
                    f"{r.get('length_sec', '')}s", (r.get("description") or "").replace("\n", " ")[:120],
                    r.get("views", 0), r.get("likes", 0), r.get("comments", 0), "", "",
                ])

        # Instagram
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
            items = ig.get("recent_20_media", [])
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
    _append_rows(sheet_id, headers, "Recent_Content", content_rows)
    print(f"Google Sheets synced: {len(overview_rows)} overview rows, {len(content_rows)} content rows.")


def call_gemini(api_key, prompt, use_search=False):
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }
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
            try:
                resp = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers=headers,
                    json=payload,
                    timeout=300,
                )
                if resp.status_code == 429:
                    time.sleep(25)
                    resp = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                        headers=headers,
                        json=payload,
                        timeout=300,
                    )
                if resp.ok:
                    parts = resp.json()["candidates"][0]["content"]["parts"]
                    return "\n".join(p.get("text", "") for p in parts if "text" in p)
                errors.append(f"{model}(search={mode}): {resp.status_code} {resp.text[:150]}")
            except requests.exceptions.RequestException as ex:
                errors.append(f"{model}(search={mode}): {type(ex).__name__}")
    raise RuntimeError("All Gemini models failed -> " + " | ".join(errors))


def generate_master_audit(api_key, name, niche, data, today):
    data_str = json.dumps(data, indent=2, ensure_ascii=False)
    rules = f"""
STRICT RESEARCH & EVIDENCE RULES (Audit Date: {today} | Brand: {name}):
- Language: Natural Hinglish (clean Markdown headings, tables, bullet points).
- Never invent views, followers, CTR, impressions, retention, or competitor numbers. Clearly mark unavailable API metrics as "Unavailable via API (Manual Studio Screenshot Required)".
- If any platform shows `"skipped"`, state clearly that its values are not configured yet and skip fabricating metrics for it.
- Separate Facts, Estimates, Assumptions, and Recommendations clearly.
- Never automatically blame "shadowban" — diagnose with evidence first.
- Never guarantee viral views or Day 1 minimums.
"""

    prompt_1 = f"""
Act as a World-Class Social Media Growth Strategist, YouTube/Facebook/Instagram Algorithm Analyst & Distribution Troubleshooting Expert.
{rules}

Using the LIVE JSON analytics below for **{name}**, deliver **PARTS 1 to 10** of the ULTIMATE SOCIAL MEDIA MASTER AUDIT in full depth:
- **PART 1: COMPLETE ACCOUNT HEALTH AUDIT** (Audit YouTube, Facebook, Instagram separately across branding, bio, posting frequency, views, reach, engagement, growth, traffic sources, best/worst content; give each platform a Score /100).
- **PART 2: LATEST 10–20 CONTENT AUDIT** (Table + item-by-item analysis of recent uploads across platforms: topic, hook, title/caption, views/reach/retention/saves/shares, why it won or failed, specific fix).
- **PART 3: YOUTUBE DEEP AUDIT** (Growth, watch time, AVD, AVP, traffic sources, Shorts vs long-form, upload consistency, playlists, monetization eligibility, reused-content risk, historical comparison).
- **PART 4: FACEBOOK DEEP AUDIT** (Page performance, Reels vs Videos vs Posts, reach, engagement, posting frequency, optimization, monetization, policy risks, best format).
- **PART 5: INSTAGRAM DEEP AUDIT** (Profile SEO, bio, Reels reach/interactions/saves/shares, follower conversion bottleneck, hooks, captions/hashtags, consistency, growth opportunities).
- **PART 6: ZERO VIEWS DIAGNOSIS** (Evidence-based check of visibility, processing, over-posting throttling, audience/language mismatch, delayed vs genuinely zero views — no blind shadowban claims).
- **PART 7: LOW VIEWS & REACH PROBLEM DIAGNOSIS** (Table with Problem | Evidence | Likely Root Cause | Confidence | Recommended Solution | Priority).
- **PART 8: PLATFORM-SPECIFIC ZERO VIEWS TROUBLESHOOTING** (Separate checklists for YouTube, Facebook, Instagram).
- **PART 9: DAY 1 VIEWS GENERATION STRATEGY** (Realistic launch system: topics, first 3-sec hooks, pacing, publishing windows, first 24h & 48–72h monitoring).
- **PART 10: FIX UNDERPERFORMING VIDEOS & POSTS** (Specific title/hook/caption/CTA fixes & Keep vs Edit vs Repackage decision — never blindly recommend delete & reupload).

LIVE ANALYTICS JSON:
{data_str}
"""
    part_1 = call_gemini(api_key, prompt_1, use_search=False)
    time.sleep(15)

    prompt_2 = f"""
Act as a Competitor Intelligence Researcher, Market Researcher, SEO Specialist & Audience Psychologist.
{rules}
Use Google Search to research REAL, CURRENT (as of {today}) competitors, niche demand, and trending topics in this creator's exact niche ({niche}). Cite public sources/handles where found and NEVER pretend private competitor analytics are available.

Deliver **PARTS 11 to 18** in full depth:
- **PART 11: COMPETITOR INTELLIGENCE** (Analyze 10 relevant real competitors across YouTube, Facebook & Instagram — Direct, Emerging, Fast-growing, Market Leaders, Format References — covering positioning, public scale, breakout formats, hooks, gaps, and how to beat them with original content).
- **PART 12: MARKET & NICHE RESEARCH** (Current demand, rising Hinglish keywords, search intent, saturation vs low-competition pockets, seasonal opportunities).
- **PART 13: VIRAL & TRENDING CONTENT RADAR** (Opportunities for Today, Next 7 Days, Next 15 Days, Next 30 Days — classify each as URGENT, EMERGING, EVERGREEN, SATURATED, or LOW OPPORTUNITY with evidence, demand, competition, best platform, publishing window, confidence).
- **PART 14: AUDIENCE PSYCHOLOGY** (Pain points, emotional triggers, viewing behavior, why they share/save vs why they don't follow yet, based on comments & metrics).
- **PART 15: CONTENT GAP ANALYSIS** (Topics competitors ignored, repeated audience questions, outdated explanations, unique original angles).
- **PART 16: SEO & DISCOVERABILITY AUDIT** (Specific upgrades for YouTube titles/descriptions/tags/playlists, Facebook Page/Reels SEO, Instagram name/bio/caption/on-screen SEO).
- **PART 17: HOOK, STORYTELLING & RETENTION AUDIT** (First 3 sec, pacing, visual resets, retention loops, endings & Follow CTAs with before/after examples).
- **PART 18: FOLLOWER QUALITY & ENGAGEMENT AUDIT** (Evidence-based review of audience relevance, conversion rate, inactive vs active signals — no unverified fake-follower claims).

CREATOR LIVE DATA SUMMARY:
{data_str}
"""
    part_2 = call_gemini(api_key, prompt_2, use_search=True)
    time.sleep(15)

    prompt_3a = f"""
Act as a Chief Content Officer & Monetization Strategist.
{rules}
Deliver **PARTS 19 to 22** cleanly and concisely (use compact Markdown tables):
- **PART 19: MONETIZATION & BRAND AUDIT** (Current eligibility vs future opportunities for YouTube, Facebook, Instagram, sponsorships, affiliates, brand positioning).
- **PART 20: CONTENT REPURPOSING STRATEGY** (How 1 original idea adapts into YT Shorts, YT Long, FB Reels, FB Posts, IG Reels, IG Carousels, IG Stories with distinct hooks/CTAs).
- **PART 21: NEXT 30 VIRAL CONTENT IDEAS** (Compact table of 30 non-repetitive ideas — do not repeat titles in recent_20_videos/media — with #, Topic, Title, 3-Sec Hook, Format, Best Platform, Demand/Comp, Priority /100; group into Shorts/Reels, Long-Form, Carousels/Posts).
- **PART 22: 30-DAY CONTENT CALENDAR** (Compact Day 1 to Day 30 table: Day, Platform, Format, Topic/Title, Hook, CTA, Objective, Priority — realistic 1–2 uploads/day pace).

CREATOR LIVE DATA:
{data_str}
"""
    part_3a = call_gemini(api_key, prompt_3a, use_search=False)
    time.sleep(15)

    prompt_3b = f"""
Act as a Chief Growth Strategist & Algorithm Risk Auditor.
{rules}
Deliver **PARTS 23 to 27** in full depth:
- **PART 23: COMPETITOR-BEATING GROWTH STRATEGY** (7-day, 15-day, 30-day, 60-day, and 90-day roadmap).
- **PART 24: RISK, COPYRIGHT & POLICY AUDIT** (AI/reused content risks, copyright/audio safety, policy compliance & prevention checklist).
- **PART 25: WEEKLY PERFORMANCE DASHBOARD** (Exact week-over-week KPI tracking table & targets).
- **PART 26: ZERO VIEWS EMERGENCY ACTION PLAN** (First 24h, Next 48h, Next 7d, Next 15d, Next 30d — technical checks first, then creative fixes).
- **PART 27: FINAL PROFESSIONAL AUDIT REPORT** (Overall Health Score /100, Platform Scores, Top 10 Strengths, Top 10 Weaknesses, Top 10 Competitor Insights, Biggest Market Opportunities, Top 10 Trending Topics, Top 5 Content Gaps, Top 5 Videos/Posts to Publish NEXT, Top 10 Immediate Improvements, Biggest Growth Blockers, and Exact Studio Screenshots Needed for Missing Private Metrics).

CREATOR LIVE DATA:
{data_str}
"""
    part_3b = call_gemini(api_key, prompt_3b, use_search=False)

    return (
        f"# {name.upper()} — MASTER AUDIT ({today})\n\n"
        f"> **Auto-Generated via GitHub Actions** | Live YouTube + Facebook + Instagram APIs + Live Google Search Grounding\n\n"
        f"{part_1}\n\n"
        f"{part_2}\n\n"
        f"{part_3a}\n\n"
        f"{part_3b}\n"
    )


def has_any_platform_data(raw_data):
    for platform in ("youtube", "facebook", "instagram"):
        block = raw_data.get(platform, {})
        if block and "skipped" not in block and "error" not in block:
            return True
    return False


def update_root_index(slugs, today):
    lines = [
        f"# Channel Analytics — Latest Audits ({today})",
        "",
        "> Har channel ka latest 27-part audit report neeche links mein available hai:",
        "",
    ]
    for slug in slugs:
        name = CHANNEL_META.get(slug, {}).get("name", slug)
        latest_path = f"reports/{slug}/LATEST_AUDIT.md"
        if os.path.exists(latest_path):
            lines.append(f"- **{name}:** [{latest_path}]({latest_path})")
        else:
            lines.append(f"- **{name}:** *Pending setup / not run yet*")
    with open("LATEST_AUDIT.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    config = load_config()
    gemini_key = _clean(os.environ.get("GEMINI_API_KEY"))

    channels_cfg = config.get("channels", {})
    all_slugs = list(channels_cfg.keys())
    target = os.environ.get("TARGET_CHANNEL", "all").strip().lower() or "all"
    selected_slugs = all_slugs if target == "all" else [s for s in all_slugs if s == target]
    if not selected_slugs:
        raise ValueError(f"Channel '{target}' not found in AUDIT_CONFIG['channels'].")

    today = datetime.date.today().isoformat()
    all_raw_data = []

    for idx, slug in enumerate(selected_slugs):
        ch_cfg = channels_cfg[slug] or {}
        meta = CHANNEL_META.get(slug, {"name": slug, "niche": "Indian Hinglish short-form content"})
        name = ch_cfg.get("name") or meta["name"]
        niche = ch_cfg.get("niche") or meta["niche"]

        print(f"=== Running audit for {name} ({slug}) ===")
        raw_data = {
            "audit_date": today,
            "channel_slug": slug,
            "channel_label": name,
            "youtube": fetch_youtube_audit(ch_cfg.get("youtube", {})),
            "facebook": fetch_facebook_audit(ch_cfg.get("meta", {})),
            "instagram": fetch_instagram_audit(ch_cfg.get("meta", {})),
        }
        all_raw_data.append(raw_data)

        out_dir = os.path.join("reports", slug)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, f"raw_{today}.json"), "w", encoding="utf-8") as f:
            json.dump(raw_data, f, indent=2, ensure_ascii=False)

        if not has_any_platform_data(raw_data):
            print(f"Skipping Gemini report for {name}: no valid platform data.")
            continue

        if gemini_key:
            master_report = generate_master_audit(gemini_key, name, niche, raw_data, today)
            with open(os.path.join(out_dir, f"master_audit_{today}.md"), "w", encoding="utf-8") as f:
                f.write(master_report)
            with open(os.path.join(out_dir, "LATEST_AUDIT.md"), "w", encoding="utf-8") as f:
                f.write(master_report)
            print(f"Completed 27-Part Master Audit for {name}!")
            if idx < len(selected_slugs) - 1:
                time.sleep(20)
        else:
            print(f"Skipping Gemini report for {name}: GEMINI_API_KEY not set (Sheets-only mode).")

    try:
        sync_to_google_sheets(all_raw_data)
    except Exception as e:
        print(f"Google Sheets sync failed: {e}")

    update_root_index(all_slugs, today)
    print("All selected channel audits finished!")


if __name__ == "__main__":
    main()
