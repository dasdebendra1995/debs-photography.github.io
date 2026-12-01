#!/usr/bin/env python3
"""Fetch public/account-owned creator metrics and write data/analytics.json.
Secrets are read from environment variables; never commit credentials.
"""
import os, json, urllib.parse, urllib.request, datetime, calendar
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "analytics.json"

def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def env(name, required=False):
    value = os.getenv(name, "").strip()
    if required and not value:
        raise RuntimeError(f"Missing required secret/configuration: {name}")
    return value

def meta_get(path, params):
    version = env("META_GRAPH_VERSION") or "v25.0"
    params["access_token"] = env("META_ACCESS_TOKEN", True)
    url = f"https://graph.facebook.com/{version}/{path}?{urllib.parse.urlencode(params)}"
    return get_json(url)

def first_value(payload):
    try:
        vals = payload.get("data", [])
        if vals and vals[0].get("values"):
            return vals[0]["values"][-1].get("value")
        if vals and "total_value" in vals[0]:
            return vals[0]["total_value"].get("value")
    except (AttributeError, IndexError, TypeError):
        pass
    return None

def month_dates():
    today = datetime.date.today()
    first = today.replace(day=1)
    end = first - datetime.timedelta(days=1)
    start = end.replace(day=1)
    return start.isoformat(), end.isoformat()

def refresh_google_token():
    data = urllib.parse.urlencode({
        "client_id": env("GOOGLE_CLIENT_ID", True),
        "client_secret": env("GOOGLE_CLIENT_SECRET", True),
        "refresh_token": env("GOOGLE_REFRESH_TOKEN", True),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data)
    return get_json(req.full_url, {}) if False else json.loads(urllib.request.urlopen(req, timeout=30).read())

def main():
    metrics = {k: None for k in [
        "instagram","instagram_reach","instagram_views",
        "facebook","facebook_reach","youtube","youtube_views","youtube_monthly_views"
    ]}
    errors = []
    start, end = month_dates()

    # Instagram Professional account (Creator or Business) connected to a Facebook Page.
    ig_id = env("INSTAGRAM_USER_ID")
    if ig_id and env("META_ACCESS_TOKEN"):
        try:
            profile = meta_get(ig_id, {"fields":"username,followers_count,media_count"})
            metrics["instagram"] = profile.get("followers_count")
            try:
                ins = meta_get(f"{ig_id}/insights", {
                    "metric":"reach,views", "period":"day",
                    "since":start, "until":end
                })
                for item in ins.get("data", []):
                    key = "instagram_reach" if item.get("name") == "reach" else "instagram_views"
                    vals = item.get("values", [])
                    if vals:
                        metrics[key] = sum((v.get("value") or 0) for v in vals)
            except Exception as e:
                errors.append("Instagram insights: " + str(e))
        except Exception as e:
            errors.append("Instagram profile: " + str(e))
    else:
        errors.append("Instagram skipped: set INSTAGRAM_USER_ID and META_ACCESS_TOKEN.")

    # Facebook Page followers and rolling 28-day media views.
    page_id = env("FACEBOOK_PAGE_ID")
    if page_id and env("META_ACCESS_TOKEN"):
        try:
            page = meta_get(page_id, {"fields":"name,followers_count"})
            metrics["facebook"] = page.get("followers_count")
            try:
                ins = meta_get(f"{page_id}/insights", {"metric":"page_media_view","period":"days_28"})
                metrics["facebook_reach"] = first_value(ins)
            except Exception as e:
                errors.append("Facebook Page insights: " + str(e))
        except Exception as e:
            errors.append("Facebook Page profile: " + str(e))
    else:
        errors.append("Facebook skipped: set FACEBOOK_PAGE_ID and META_ACCESS_TOKEN.")

    # YouTube public channel totals via Data API key.
    channel_id = env("YOUTUBE_CHANNEL_ID")
    api_key = env("YOUTUBE_API_KEY")
    if channel_id and api_key:
        try:
            q = urllib.parse.urlencode({"part":"statistics,snippet","id":channel_id,"key":api_key})
            data = get_json("https://www.googleapis.com/youtube/v3/channels?"+q)
            items = data.get("items", [])
            if items:
                stats = items[0].get("statistics", {})
                metrics["youtube"] = stats.get("subscriberCount")
                metrics["youtube_views"] = stats.get("viewCount")
        except Exception as e:
            errors.append("YouTube channel stats: " + str(e))
    else:
        errors.append("YouTube public stats skipped: set YOUTUBE_CHANNEL_ID and YOUTUBE_API_KEY.")

    # Private monthly YouTube Analytics requires OAuth refresh token.
    if all(env(k) for k in ["GOOGLE_CLIENT_ID","GOOGLE_CLIENT_SECRET","GOOGLE_REFRESH_TOKEN"]):
        try:
            token = refresh_google_token()["access_token"]
            params = urllib.parse.urlencode({
                "ids":"channel==MINE","startDate":start,"endDate":end,
                "metrics":"views,estimatedMinutesWatched",
            })
            report = get_json("https://youtubeanalytics.googleapis.com/v2/reports?"+params,
                              {"Authorization":"Bearer "+token})
            rows = report.get("rows", [])
            if rows:
                metrics["youtube_monthly_views"] = rows[0][0]
        except Exception as e:
            errors.append("YouTube monthly analytics: " + str(e))
    else:
        errors.append("YouTube monthly analytics skipped: configure Google OAuth refresh-token secrets.")

    result = {
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "reporting_period": f"{start} to {end} (previous completed calendar month)",
        "metrics": metrics,
        "notes": errors
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
