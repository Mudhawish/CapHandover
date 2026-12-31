import re
import json


def extract_json(text: str):
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise Exception("No JSON found in response")

    json_text = match.group(0)

    try:
        return json.loads(json_text)
    except Exception:
        raise Exception("JSON parsing failed")