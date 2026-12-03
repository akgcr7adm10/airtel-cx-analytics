CONTRACT = {
    "urgency": {"type": "string", "allowed": ["urgent", "normal", "low"]},
    "intent": {"type": "string", "allowed": ["billing", "technical", "account", "other"]},
    "issue": {"type": "string", "allowed": ["closing_fee", "outage", "plan_change", "refund", "other"]},
    "resolution": {"type": "string", "allowed": ["contact_support", "wait_for_team", "escalate", "not_applicable"]},
}
