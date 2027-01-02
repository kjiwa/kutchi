"""One request to OpenRouter's API."""

import json
import urllib.request

API = "https://openrouter.ai/api/v1"


def call(path, key, body=None, timeout=900):
    request = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)
