import datetime
import json
import os
import requests

GRAPH_API = "https://graph.facebook.com/v21.0"


def get_yt_access_token():
    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": os.environ["YT_CLIENT_ID"],
            "client_secret": os.environ["YT_CLIENT_SECRET"],
            "refresh_token": os.environ["YT_AUDIT_REFRESH_TOKEN"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def fetch_youtube_audit():
    try:
        token = get_yt_access_token()
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Channel info & uploads playlist
        ch_resp = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet,statistics,contentDetails", "mine": "true"},
            headers=headers,
            timeout=30,
        ).json()
        ch = ch_resp["items"][0]
        uploads_id = ch["contentDetails"]["relatedPlaylists"]["uploads"]

        # 2. Recent 15 videos
        pl_resp = requests.get(
            "https://www.googleapis.com/youtube/v3/playlistItems",
            params={"part": "contentDetails", "playlistId": uploads_id, "maxResults": 15},
            headers=headers,
            timeout=30,
        ).json()
        vid_ids = [i["contentDetails"]["videoId"] for i in pl_resp.get("items", [])]

        recent_videos = []
        if vid_ids:
            v_resp = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "snippet,statistics,contentDetails", "id": ",".join(vid_ids)},
                headers=headers,
                timeout=30,
            ).json()
            for v in v_resp.get("items", []):
                recent_videos.append({
                    "id": v["id"],
                    "title": v["snippet"]["title"],
                    "published_at": v["snippet"]["publishedAt"],
                    "duration": v["contentDetails"]["duration"],
                    "views": int(v["statistics"].get("viewCount", 0)),
                    "likes": int(v["statistics"].get("likeCount", 0)),
                    "comments": int(v["statistics"].get("commentCount", 0)),
                })

        # 3. Last 28 days Analytics (overview + top videos)
        end_date = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        start_date = (datetime.date.today() - datetime.timedelta(days=29)).isoformat()

        an_overview = requests.get(
            "https://youtubeanalytics.googleapis.com/v2/reports",
            params={
                "ids": "channel==MINE",
                "startDate": start_date,
                "endDate": end_date,
                "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes,comments,shares",
            },
            headers=headers,
            timeout=30,
        ).json()

        an_top_videos = requests.get(
            "https://youtubeanalytics.googleapis.com/v2/reports",
            params={
                "ids": "channel==MINE",
                "startDate": start_date,
                "endDate": end_date,
                "dimensions": "video",
                "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained",
                "sort": "-views",
                "maxResults": 10,
            },
            headers=headers,
            timeout=30,
        ).json()

        return {
            "channel_name": ch["snippet"]["title"],
            "statistics": ch["statistics"],
            "analytics_28d_overview": an_overview,
            "analytics_28d_top_videos": an_top_videos,
            "recent_videos": recent_videos,
        }
    except Exception as e:
        return {"error": str(e)}


def fetch_facebook_audit():
    try:
        user_token = os.environ["META_USER_TOKEN"]
        page_id = os.environ["FB_PAGE_ID"]

        # Get Page info + Page Access Token dynamically
        page_info = requests.get(
            f"{GRAPH_API}/{page_id}",
            params={
                "fields": "name,followers_count,fan_count,access_token",
                "access_token": user_token,
            },
            timeout=30,
        ).json()
        page_token = page_info.get("access_token", user_token)

        # Recent 15 posts
        posts_resp = requests.get(
            f"{GRAPH_API}/{page_id}/posts",
            params={
                "fields": "id,message,created_time,shares,likes.summary(true),comments.summary(true)",
                "limit": 15,
                "access_token": page_token,
            },
            timeout=30,
        ).json()

        posts = []
        for p in posts_resp.get("data", []):
            posts.append({
                "created_time": p.get("created_time"),
                "message": (p.get("message") or "")[:120],
                "likes": p.get("likes", {}).get("summary", {}).get("total_count", 0),
                "comments": p.get("comments", {}).get("summary", {}).get("total_count", 0),
                "shares": p.get("shares", {}).get("count", 0),
            })

        # Page Insights (safe per-metric fetch)
        insights = {}
        for metric in ["page_impressions_unique", "page_post_engagements", "page_views_total", "page_follows"]:
            r = requests.get(
                f"{GRAPH_API}/{page_id}/insights",
                params={"metric": metric, "period": "days_28", "access_token": page_token},
                timeout=30,
            ).json()
            if "data" in r and r["data"]:
                insights[metric] = r["data"][0].get("values", [])[-1:]

        return {
            "page_name": page_info.get("name"),
            "followers_count": page_info.get("followers_count"),
            "fan_count": page_info.get("fan_count"),
            "insights_28d": insights,
            "recent_posts": posts,
        }
    except Exception as e:
        return {"error": str(e)}


def fetch_instagram_audit():
    try:
        token = os.environ["META_USER_TOKEN"]
        ig_id = os.environ["IG_ACCOUNT_ID"]

        profile = requests.get(
            f"{GRAPH_API}/{ig_id}",
            params={
                "fields": "username,followers_count,follows_count,media_count",
                "access_token": token,
            },
            timeout=30,
        ).json()

        media_resp = requests.get(
            f"{GRAPH_API}/{ig_id}/media",
            params={
                "fields": "id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink",
                "limit": 12,
                "access_token": token,
            },
            timeout=30,
        ).json()

        media_items = []
        for m in media_resp.get("data", []):
            ins = requests.get(
                f"{GRAPH_API}/{m['id']}/insights",
                params={"metric": "reach,saved,shares,total_interactions", "access_token": token},
                timeout=30,
            ).json()
            metrics = {d["name"]: d["values"][0]["value"] for d in ins.get("data", []) if d.get("values")}
            media_items.append({
                "timestamp": m.get("timestamp"),
                "type": m.get("media_product_type") or m.get("media_type"),
                "caption": (m.get("caption") or "")[:120],
                "likes": m.get("like_count", 0),
                "comments": m.get("comments_count", 0),
                "insights": metrics,
            })

        return {
            "profile": profile,
            "recent_media": media_items,
        }
    except Exception as e:
        return {"error": str(e)}


def generate_ai_audit(data):
    api_key = os.environ["GEMINI_API_KEY"]
    prompt = f"""
Tum ek senior YouTube, Facebook, aur Instagram Growth Strategist ho.
Niche teeno platforms ka live JSON analytics data diya gaya hai.
Natural Hinglish mein ek sharp, actionable, data-backed **Weekly Channel Audit Report** (Markdown format mein) likho:

1. **Executive Scorecard Table** (YouTube vs Facebook vs Instagram key metrics)
2. **Kya Chal Raha Hai (Top Winners)** — exact videos/Reels, hooks, aur patterns jo outperform kar rahe hain
3. **Red Flags & Bottlenecks** — retention drop, low shares/saves, consistency gaps, ya flop formats
4. **Next 7 Days Action Plan** — 5 concrete agle video/Reel ideas + exact hook/title/posting-time improvements

Agar kisi platform mein error aaya ho toh uska exact cause aur quick fix mention karo. Koi bhi number invent mat karo — sirf diye gaye JSON data par based raho.

DATA:
{json.dumps(data, indent=2, ensure_ascii=False)}
"""
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }
    last_err = None
    for model in ["gemini-3.6-flash", "gemini-3.8-flash", "gemini-2.5-flash-lite"]:
        resp = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers=headers,
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=90,
        )
        if resp.ok:
            return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        last_err = f"{model}: {resp.status_code} {resp.text[:200]}"
    raise RuntimeError(f"All Gemini models failed -> {last_err}")


def main():
    today = datetime.date.today().isoformat()
    raw_data = {
        "audit_date": today,
        "youtube": fetch_youtube_audit(),
        "facebook": fetch_facebook_audit(),
        "instagram": fetch_instagram_audit(),
    }

    os.makedirs("reports", exist_ok=True)
    with open(f"reports/raw_{today}.json", "w", encoding="utf-8") as f:
        json.dump(raw_data, f, indent=2, ensure_ascii=False)

    report_md = generate_ai_audit(raw_data)
    header = f"# Channel Performance Audit ({today})\n\n"

    with open(f"reports/audit_{today}.md", "w", encoding="utf-8") as f:
        f.write(header + report_md)
    with open("LATEST_AUDIT.md", "w", encoding="utf-8") as f:
        f.write(header + report_md)

    print("Audit completed successfully!")


if __name__ == "__main__":
    main()
