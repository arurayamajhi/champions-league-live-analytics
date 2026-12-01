import requests
import json

url = "https://sportscore.com/api/widget/standings/"

params = {
    "sport": "football",
    "slug": "uefa-champions-league"
}

response = requests.get(url, params=params, timeout=30)

print("Status Code:", response.status_code)

response.raise_for_status()

data = response.json()

print(json.dumps(data, indent=4))