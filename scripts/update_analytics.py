
import json
import os
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError

API_VERSION = "v27.0"
BASE_URL = f"https://graph.facebook.com/{API_VERSION}"

ACCESS_TOKEN = os.environ.get("INSTAGRAM_ACCESS_TOKEN")
INSTAGRAM_USER_ID = os.environ.get("INSTAGRAM_USER_ID")
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")


def api_get(endpoint, params=None):
    params = dict(params or {})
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
    params = dict(params or {})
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


def get_total_value(response, metric_name):
    for item in response.get("data", []):
        if item.get("name") == metric_name:
            total = item.get("total_value")
            if total is not None:
                return total.get("value")

            raise RuntimeError(
                f"Meta did not return an aggregated value for {metric_name}."
            )

    raise RuntimeError(
        f"Meta did not return the requested metric: {metric_name}"
    )


def main():
    if not ACCESS_TOKEN or not INSTAGRAM_USER_ID:
        raise RuntimeError("Instagram GitHub secrets are missing.")

    if not YOUTUBE_API_KEY:
        raise RuntimeError("YOUTUBE_API_KEY GitHub secret is missing.")

    # Last 30 days (UTC)
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=29)

    since = int(
        datetime.combine(
            start_date,
            datetime.min.time(),
            tzinfo=timezone.utc
        ).timestamp()
    )

    until = int(
        datetime.combine(
            today + timedelta(days=1),
            datetime.min.time(),
            tzinfo=timezone.utc
        ).timestamp()
    )

    # Instagram account details and profile picture
    account = api_get(
        INSTAGRAM_USER_ID,
        {
            "fields": (
                "id,username,followers_count,profile_picture_url"
            )
        }
    )

    # Last 30 days: Reach and interactions for engagement calculation
    insights = api_get(
        f"{INSTAGRAM_USER_ID}/insights",
        {
            "metric": "reach,total_interactions",
            "period": "day",
            "metric_type": "total_value",
            "since": since,
            "until": until
        }
    )

    reach = get_total_value(insights, "reach")
    interactions = get_total_value(insights, "total_interactions")

    engagement = None

    if reach is not None and reach > 0 and interactions is not None:
        engagement = round((interactions / reach) * 100, 2)

    instagram_data = {
        "username": account.get("username"),
        "followers": account.get("followers_count"),
        "profile_picture_url": account.get("profile_picture_url"),
        "reach": reach,
        "engagement": engagement,
        "analytics_period": "Last 30 days",
        "analytics_start": start_date.isoformat(),
        "analytics_end": today.isoformat()
    }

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
        "channel_url": "https://youtube.com/@debs_photography"
    }

    data = {
        "instagram": instagram_data,
        "facebook": facebook_data,
        "youtube": youtube_data,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "status": "success"
    }

    os.makedirs("data", exist_ok=True)

    with open("data/analytics.json", "w") as file:
        json.dump(data, file, indent=4)

    print(
        "Instagram 30-day, Facebook and YouTube analytics "
        "updated successfully."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Analytics update failed: {error}")
        raise
