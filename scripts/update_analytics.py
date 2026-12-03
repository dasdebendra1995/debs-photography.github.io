
import json
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError

API_VERSION = "v27.0"
BASE_URL = f"https://graph.facebook.com/{API_VERSION}"

ACCESS_TOKEN = os.environ.get("INSTAGRAM_ACCESS_TOKEN")
INSTAGRAM_USER_ID = os.environ.get("INSTAGRAM_USER_ID")
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")


def api_get(endpoint, params=None):
    params = params or {}
    params["access_token"] = ACCESS_TOKEN

    url = f"{BASE_URL}/{endpoint}?{urlencode(params)}"
    request = Request(url)

    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        message = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Meta API error ({error.code}): {message}")
    except URLError as error:
        raise RuntimeError(f"Network error: {error.reason}")


def youtube_get(endpoint, params=None):
    params = params or {}
    params["key"] = YOUTUBE_API_KEY

    url = (
        "https://www.googleapis.com/youtube/v3/"
        f"{endpoint}?{urlencode(params)}"
    )

    request = Request(url)

    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        message = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"YouTube API error ({error.code}): {message}")
    except URLError as error:
        raise RuntimeError(f"YouTube network error: {error.reason}")


def get_insight_value(response, metric_name):
    for item in response.get("data", []):
        if item.get("name") == metric_name:
            if "total_value" in item:
                return item["total_value"].get("value")

            values = item.get("values", [])
            if values:
                return values[-1].get("value")

    return None


def main():

    if not ACCESS_TOKEN or not INSTAGRAM_USER_ID:
        raise RuntimeError("Instagram GitHub secrets are missing.")

    if not YOUTUBE_API_KEY:
        raise RuntimeError("YOUTUBE_API_KEY GitHub secret is missing.")

    # Instagram account
    account = api_get(
        INSTAGRAM_USER_ID,
        {"fields": "id,username,followers_count,media_count"}
    )

    reach_data = api_get(
        f"{INSTAGRAM_USER_ID}/insights",
        {"metric": "reach", "period": "day"}
    )

    interaction_data = api_get(
        f"{INSTAGRAM_USER_ID}/insights",
        {
            "metric": "profile_views,total_interactions",
            "metric_type": "total_value",
            "period": "day"
        }
    )

    reach = get_insight_value(reach_data, "reach")
    profile_views = get_insight_value(
        interaction_data, "profile_views"
    )
    interactions = get_insight_value(
        interaction_data, "total_interactions"
    )

    engagement = None

    if reach and interactions is not None:
        engagement = round((interactions / reach) * 100, 2)

    # Facebook profile
    facebook = api_get("me", {"fields": "id,name,picture"})

    facebook_data = {
        "id": facebook.get("id"),
        "name": facebook.get("name"),
        "followers": 7706,
        "picture_url": (
            facebook.get("picture", {})
            .get("data", {})
            .get("url")
        ),
        "profile_url": (
            f"https://www.facebook.com/profile.php?id={facebook.get('id')}"
            if facebook.get("id") else None
        )
    }

    # YouTube channel
    youtube_response = youtube_get(
        "channels",
        {
            "part": "snippet,statistics",
            "forHandle": "debs_photography"
        }
    )

    youtube_items = youtube_response.get("items", [])

    if not youtube_items:
        raise RuntimeError(
            "YouTube channel not found. Check the channel handle."
        )

    channel = youtube_items[0]
    statistics = channel.get("statistics", {})

    youtube_data = {
        "channel_id": channel.get("id"),
        "channel_name": channel.get("snippet", {}).get("title"),
        "handle": "@debs_photography",
        "subscribers": int(statistics.get("subscriberCount", 0)),
        "total_views": int(statistics.get("viewCount", 0)),
        "videos": int(statistics.get("videoCount", 0)),
        "channel_url": "https://youtube.com/@debs_photography"
    }

    data = {
        "instagram": {
            "username": account.get("username"),
            "followers": account.get("followers_count"),
            "media_count": account.get("media_count"),
            "reach": reach,
            "profile_views": profile_views,
            "interactions": interactions,
            "engagement": engagement
        },
        "facebook": facebook_data,
        "youtube": youtube_data,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "status": "success"
    }

    os.makedirs("data", exist_ok=True)

    with open("data/analytics.json", "w") as file:
        json.dump(data, file, indent=4)

    print("Instagram, Facebook and YouTube data updated successfully.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Analytics update failed: {error}")
        raise
