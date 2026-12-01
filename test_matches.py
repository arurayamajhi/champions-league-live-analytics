
import requests
import json

url = "https://sportscore.com/api/widget/team/"

params = {
    "sport": "football",
    "slug": "real-madrid",
    "limit": 30
}

response = requests.get(url, params=params, timeout=30)

print("Status Code:", response.status_code)

response.raise_for_status()

data = response.json()

matches = data["matches"]

ucl_matches = [
    match for match in matches
    if match.get("competition_slug") == "uefa-champions-league"
]

print("Total matches retrieved:", len(matches))
print("Champions League matches:", len(ucl_matches))

print(json.dumps(ucl_matches, indent=4))
