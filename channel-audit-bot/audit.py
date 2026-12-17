import datetime
import json
import os
import time
import requests

GRAPH_API = "https://graph.facebook.com/v21.0"
GEMINI_MODELS = ["gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"]

# Channel registry: each channel has its own completely separate OAuth Client ID,
# Client Secret, Refresh Token, Meta Token, Facebook Page ID, and Instagram ID.
# Only GEMINI_API_KEY is shared across all 3 channels.
CHANNELS = [
    {
        "slug": "overthinking_seeker",
        "name": "Overthinking Seeker",
        "niche": "Indian Hinglish psychology / daily life facts / health glitches / animated explainer Shorts & Reels",
        "yt_client_id": "YT_CLIENT_ID",
        "yt_client_secret": "YT_CLIENT_SECRET",
        "yt_refresh_token": "YT_AUDIT_REFRESH_TOKEN",
        "meta_token": "META_USER_TOKEN",
        "fb_page_id": "FB_PAGE_ID",
        "ig_account_id": "IG_ACCOUNT_ID",
    },
    {
        "slug": "khaoftoon",
        "name": "KhaofToon",
        "niche": "Indian Hinglish 2D animated horror stories / paranormal / 'ghar ke niyam' suspense Shorts & Reels",
        "yt_client_id": "KT_YT_CLIENT_ID",
        "yt_client_secret": "KT_YT_CLIENT_SECRET",
        "yt_refresh_token": "KT_YT_AUDIT_REFRESH_TOKEN",
        "meta_token": "KT_META_USER_TOKEN",
        "fb_page_id": "KT_FB_PAGE_ID",
        "ig_account_id": "KT_IG_ACCOUNT_ID",
    },
    {
        "slug": "bgmi",
        "name": "BGMI",
        "niche": "Indian BGMI / Battlegrounds Mobile India gaming news, leaks, updates, tips & gameplay Shorts & Reels",
        "yt_client_id": "BGMI_YT_CLIENT_ID",
        "yt_client_secret": "BGMI_YT_CLIENT_SECRET",
        "yt_refresh_token": "BGMI_YT_AUDIT_REFRESH_TOKEN",
        "meta_token": "BGMI_META_USER_TOKEN",
        "fb_page_id": "BGMI_FB_PAGE_ID",
        "ig_account_id": "BGMI_IG_ACCOUNT_ID",
    },
]


def _env(key):
    val = os.environ.get(key, "").strip()
    return val or None


def get_yt_access_token(cfg):
    client_id = _env(cfg["yt_client_id"])
    client_secret = _env(cfg["yt_client_secret"])
    refresh_token = _env(cfg["yt_refresh_token"])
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


def fetch_youtube_audit(cfg):
    try:
        token = get_yt_access_token(cfg)
        if not token:
            return {"skipped": "Missing YouTube secrets for this channel"}
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Channel profile, branding, stats & uploads playlist
        ch_resp = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet,statistics,contentDetails,status,brandingSettings", "mine": "true"},
            headers=headers,
            timeout=30,
        ).json()
        ch = ch_resp["items"][0]
        uploads_id = ch["contentDetails"]["relatedPlaylists"]["uploads"]

        # 2. Playlists count & titles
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

        # 3. Latest 20 videos with full metadata & status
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

        # 4. Last 28 days Analytics (overview, top 20 videos, traffic sources, demographics)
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

        an_overview = yt_analytics({
            "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes,comments,shares",
        })
        an_top_videos = yt_analytics({
            "dimensions": "video",
            "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained",
            "sort": "-views",
            "maxResults": 20,
        })
        an_traffic = yt_analytics({
            "dimensions": "insightTrafficSourceType",
            "metrics": "views,estimatedMinutesWatched",
            "sort": "-views",
        })
        an_countries = yt_analytics({
            "dimensions": "country",
            "metrics": "views,estimatedMinutesWatched",
            "sort": "-views",
            "maxResults": 10,
        })

        return {
            "channel_id": ch["id"],
            "channel_name": ch["snippet"]["title"],
            "custom_url": ch["snippet"].get("customUrl"),
            "description": ch["snippet"].get("description", ""),
            "country": ch["snippet"].get("country"),
            "statistics": ch["statistics"],
            "playlists": playlists,
            "analytics_28d_overview": an_overview,
            "analytics_28d_traffic_sources": an_traffic,
            "analytics_28d_top_countries": an_countries,
            "analytics_28d_top_videos": an_top_videos,
            "recent_20_videos": recent_videos,
        }
    except Exception as e:
        return {"error": str(e)}


def fetch_facebook_audit(cfg):
    try:
        user_token = _env(cfg["meta_token"])
        page_id = _env(cfg["fb_page_id"])
        if not (user_token and page_id):
            return {"skipped": "Missing Facebook secrets for this channel"}

        # 1. Page profile & Page Access Token
        page_info = requests.get(
            f"{GRAPH_API}/{page_id}",
            params={
                "fields": "name,username,about,category,followers_count,fan_count,link,website,access_token",
                "access_token": user_token,
            },
            timeout=30,
        ).json()
        page_token = page_info.get("access_token", user_token)

        # 2. Facebook Reels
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

        # 3. Facebook Videos fallback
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

        # 4. Standard Posts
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

        # 5. Page Insights (safe per-metric fetch)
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


def fetch_instagram_audit(cfg):
    try:
        token = _env(cfg["meta_token"])
        ig_id = _env(cfg["ig_account_id"])
        if not (token and ig_id):
            return {"skipped": "Missing Instagram secrets for this channel"}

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


def call_gemini(prompt, use_search=False):
    api_key = os.environ["GEMINI_API_KEY"]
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


def generate_master_audit(cfg, data, today):
    data_str = json.dumps(data, indent=2, ensure_ascii=False)
    rules = f"""
STRICT RESEARCH & EVIDENCE RULES (Audit Date: {today} | Brand: {cfg['name']}):
- Language: Natural Hinglish (clean Markdown headings, tables, bullet points).
- Never invent views, followers, CTR, impressions, retention, or competitor numbers. Clearly mark unavailable API metrics as "Unavailable via API (Manual Studio Screenshot Required)".
- If any platform shows `"skipped"`, state clearly that its secrets are not configured yet and skip fabricating metrics for it.
- Separate Facts, Estimates, Assumptions, and Recommendations clearly.
- Never automatically blame "shadowban" — diagnose with evidence first.
- Never guarantee viral views or Day 1 minimums.
"""

    prompt_1 = f"""
Act as a World-Class Social Media Growth Strategist, YouTube/Facebook/Instagram Algorithm Analyst & Distribution Troubleshooting Expert.
{rules}

Using the LIVE JSON analytics below for **{cfg['name']}**, deliver **PARTS 1 to 10** of the ULTIMATE SOCIAL MEDIA MASTER AUDIT in full depth:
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
    part_1 = call_gemini(prompt_1, use_search=False)
    time.sleep(15)

    prompt_2 = f"""
Act as a Competitor Intelligence Researcher, Market Researcher, SEO Specialist & Audience Psychologist.
{rules}
Use Google Search to research REAL, CURRENT (as of {today}) competitors, niche demand, and trending topics in this creator's exact niche ({cfg['niche']}). Cite public sources/handles where found and NEVER pretend private competitor analytics are available.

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
    part_2 = call_gemini(prompt_2, use_search=True)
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
    part_3a = call_gemini(prompt_3a, use_search=False)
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
    part_3b = call_gemini(prompt_3b, use_search=False)

    return (
        f"# {cfg['name'].upper()} — MASTER AUDIT ({today})\n\n"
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


def update_root_index(today):
    lines = [
        f"# Channel Analytics — Latest Audits ({today})",
        "",
        "> Har channel ka latest 27-part audit report neeche links mein available hai:",
        "",
    ]
    for cfg in CHANNELS:
        latest_path = f"reports/{cfg['slug']}/LATEST_AUDIT.md"
        if os.path.exists(latest_path):
            lines.append(f"- **{cfg['name']}:** [{latest_path}]({latest_path})")
        else:
            lines.append(f"- **{cfg['name']}:** *Pending setup / not run yet*")
    with open("LATEST_AUDIT.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    today = datetime.date.today().isoformat()
    target = os.environ.get("TARGET_CHANNEL", "all").strip().lower() or "all"

    selected = CHANNELS if target == "all" else [c for c in CHANNELS if c["slug"] == target]
    if not selected:
        raise ValueError(f"Unknown TARGET_CHANNEL: {target}")

    for cfg in selected:
        print(f"=== Running audit for {cfg['name']} ({cfg['slug']}) ===")
        raw_data = {
            "audit_date": today,
            "channel_slug": cfg["slug"],
            "channel_label": cfg["name"],
            "youtube": fetch_youtube_audit(cfg),
            "facebook": fetch_facebook_audit(cfg),
            "instagram": fetch_instagram_audit(cfg),
        }

        out_dir = os.path.join("reports", cfg["slug"])
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, f"raw_{today}.json"), "w", encoding="utf-8") as f:
            json.dump(raw_data, f, indent=2, ensure_ascii=False)

        if not has_any_platform_data(raw_data):
            print(f"Skipping Gemini report for {cfg['name']}: no platform secrets configured or all failed.")
            continue

        master_report = generate_master_audit(cfg, raw_data, today)
        with open(os.path.join(out_dir, f"master_audit_{today}.md"), "w", encoding="utf-8") as f:
            f.write(master_report)
        with open(os.path.join(out_dir, "LATEST_AUDIT.md"), "w", encoding="utf-8") as f:
            f.write(master_report)

        print(f"Completed 27-Part Master Audit for {cfg['name']}!")
        if cfg != selected[-1]:
            time.sleep(20)

    update_root_index(today)
    print("All selected channel audits finished!")


if __name__ == "__main__":
    main()
