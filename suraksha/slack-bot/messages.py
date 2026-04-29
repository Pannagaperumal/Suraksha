    {
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {"type": "plain_text", "text": ":white_check_mark: Approve", "emoji": True},
                "style": "primary",
                "value": f"approve|{review_id}"
            },
            {
                "type": "button",
                "text": {"type": "plain_text", "text": ":x: Deny", "emoji": True},
                "style": "danger",
                "value": f"deny|{review_id}"
            }
        ]
    },
    {"type": "context", "elements": [{"type": "mrkdwn", "text": f"*Reason:* {reason}"}]},
    {"type": "context", "elements": [{"type": "mrkdwn", "text": f"_Auto‑deny in 5 min if no response_"}]},
    {"type": "divider"}
]

# End of file
