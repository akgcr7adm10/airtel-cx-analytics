import json

from contract import CONTRACT


def clean_for_prompt(text):
    return " ".join(str(text).replace("!", "").split())


def build_prompt(text, feedback=""):
    allowed = {}
    for field, rule in CONTRACT.items():
        if "allowed" in rule:
            allowed[field] = rule["allowed"]
    prompt = "Extract the ticket fields as JSON using exactly these allowed values:\n"
    prompt += json.dumps(allowed)
    if feedback:
        prompt += "\nYour previous response was invalid: " + feedback
    prompt += "\nMESSAGE: " + clean_for_prompt(text)
    return prompt


def parse(raw):
    try:
        result = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid JSON") from exc
    if not isinstance(result, dict):
        raise ValueError("JSON is not an object")
    return result


def check(result):
    problems = []
    for field, rule in CONTRACT.items():
        if field not in result:
            problems.append(f"missing {field}")
            continue
        value = result[field]
        if "allowed" in rule and value not in rule["allowed"]:
            problems.append(f"invalid {field}")
    return problems
