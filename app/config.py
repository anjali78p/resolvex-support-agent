"""Brand-level settings. These are the knobs a D2C owner would set."""
REPLACEMENT_LIMIT_INR = 2000      # replacements under this are raised automatically (then owner is notified)
HIGH_VALUE_INR = 3000             # refunds above this go to a human with priority (P5)
STUCK_DAYS_FOR_REFUND = 5         # days past promised date with no movement (P2)
REPORT_WINDOW_DAYS = 2            # wrong/damaged must be reported within 48h (P3)
RETURN_WINDOW_DAYS = 7            # P4
MAX_RETRIES = 2                   # P10

# Which team receives which kind of escalation (department routing)
DEPT = {"high_value": "Finance", "payment_orphan": "Finance", "refund_failed": "Finance",
        "post_approval_verification_failed": "Finance", "delivered_dispute": "Logistics", "conflict": "Logistics",
        "api_failure": "Technical Support", "late_exception": "Support Lead", "kb_miss": "Support Lead",
        "owner_rejected": "Support Lead", "verification_failed": "Operations", "legal": "Management"}
KB_MIN_SCORE = 0.18
