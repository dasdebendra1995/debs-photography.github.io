import json

data = {
    "instagram": {
        "followers": None,
        "reach": None,
        "profile_views": None,
        "interactions": None,
        "engagement": None
    },
    "status": "Waiting for API integration"
}

with open("data/analytics.json", "w") as file:
    json.dump(data, file, indent=4)
