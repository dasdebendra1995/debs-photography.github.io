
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
        raise RuntimeError(
            f"Meta API error ({error.code}): {message}"
        )

    except URLError as error:
        raise RuntimeError(f"Network error: {error.reason}")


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
        raise RuntimeError(
            "Required GitHub secrets are missing."
        )

    # Instagram account details
    account = api_get(
        INSTAGRAM_USER_ID,
        {
            "fields": "id,username,followers_count,media_count"
        }
    )

    # Instagram reach
    reach_data = api_get(
        f"{INSTAGRAM_USER_ID}/insights",
        {
            "metric": "reach",
            "period": "day"
        }
    )

    # Instagram profile views and interactions
    interaction_data = api_get(
        f"{INSTAGRAM_USER_ID}/insights",
        {
            "metric": "profile_views,total_interactions",
            "metric_type": "total_value",
            "period": "day"
        }
    )

    reach = get_insight_value(
        reach_data, "reach"
    )

    profile_views = get_insight_value(
        interaction_data, "profile_views"
    )

    interactions = get_insight_value(
        interaction_data, "total_interactions"
    )

    # Engagement calculation
    engagement = None

    if reach and interactions is not None:
        engagement = round(
            (interactions / reach) * 100, 2
        )

    # Facebook personal profile details
    facebook = api_get(
        "me",
        {
            "fields": "id,name,picture"
        }
    )

    facebook_data = {
        "id": facebook.get("id"),
        "name": facebook.get("name"),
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

    # Final analytics data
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

        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "status": "success"
    }

    os.makedirs("data", exist_ok=True)

    with open("data/analytics.json", "w") as file:
        json.dump(data, file, indent=4)

    print("Instagram and Facebook data updated successfully.")


if __name__ == "__main__":

    try:
        main()

    except Exception as error:
        print(f"Analytics update failed: {error}")
        raise
