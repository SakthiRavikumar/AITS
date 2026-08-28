import json
import urllib.request
import urllib.error

url = "http://127.0.0.1:5005/api/generate"
payload = {
    "intent": "1. go to \"https://example.com/login\"\n2. Username: student \n3. Password: Password123\n4. Click Submit",
    "targetUrl": "https://example.com/login",
    "liveBrowser": True
}

data = json.dumps(payload).encode('utf-8')
req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})

try:
    with urllib.request.urlopen(req) as response:
        result = json.loads(response.read())
        with open('login_test_output.json', 'w') as f:
            json.dump(result, f)
        print("Test generated successfully.")
except urllib.error.URLError as e:
    print(f"Network error: {e.reason}")
except Exception as e:
    print(f"Error: {e}")