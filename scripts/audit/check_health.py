import json
from fastapi.testclient import TestClient
from backend.server import app

client = TestClient(app)
response = client.get("/health")
print(f"Status Code: {response.status_code}")
print(json.dumps(response.json(), indent=2))
