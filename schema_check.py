from numbers import Real


def safe_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def validate_record(record, schema):
    violations = []
    for field, rule in schema.items():
        value = record.get(field)
        if rule.get("required") and (value is None or str(value).strip() == ""):
            violations.append((field, "required"))
            continue
        kind = rule.get("type")
        converted = None
        if kind == "int":
            converted = safe_int(value)
        elif kind == "float":
            converted = safe_float(value)
        elif kind == "str":
            converted = str(value) if value is not None else None
        if kind in ("int", "float") and converted is None:
            violations.append((field, "type"))
            continue
        if "min" in rule and converted is not None and converted < rule["min"]:
            violations.append((field, "min"))
            continue
        if "max" in rule and converted is not None and converted > rule["max"]:
            violations.append((field, "max"))
            continue
        if "allowed" in rule and value not in rule["allowed"]:
            violations.append((field, "allowed"))
    return violations
