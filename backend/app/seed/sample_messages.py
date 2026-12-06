"""Single backend-owned dataset for the five canonical demo messages.

Message text is preserved exactly. AI analysis is computed by agents and stored
separately; `EXPECTED_ANALYSIS` is used only by tests to verify agent output.
"""

from __future__ import annotations

from app.schemas.contracts import Category, Contact, Message, Priority

SAMPLE_MESSAGES: list[Message] = [
    Message(
        id="MSG001",
        sender="Electricity Board",
        initials="EB",
        content="Your electricity bill of ₹2,450 is due on 15 December. Please pay before the due date.",
        timestamp_label="10:42 AM",
        source="Google Messages",
        category=Category.BILL_DUE,
        priority=Priority.HIGH,
        unread=True,
        avatar_color="#6750A4",
    ),
    Message(
        id="MSG002",
        sender="College Administration",
        initials="CA",
        content="Students must submit their project reports before Friday.",
        timestamp_label="9:20 AM",
        source="WhatsApp",
        category=Category.DEADLINE,
        priority=Priority.HIGH,
        unread=True,
        avatar_color="#5265D8",
    ),
    Message(
        id="MSG003",
        sender="Bank Notification",
        initials="BN",
        content="Your account statement is now available. View it here: https://example.com/account-statement",
        timestamp_label="Yesterday",
        source="Google Messages",
        category=Category.BANK_NOTIFICATION,
        priority=Priority.LOW,
        unread=False,
        avatar_color="#3B8CEB",
    ),
    Message(
        id="MSG004",
        sender="Delivery Service",
        initials="DS",
        content="Your parcel will arrive tomorrow between 10 AM and 2 PM.",
        timestamp_label="Yesterday",
        source="Google Messages",
        category=Category.DELIVERY,
        priority=Priority.MEDIUM,
        unread=False,
        avatar_color="#4C5BB8",
    ),
    Message(
        id="MSG005",
        sender="Family Contact",
        initials="FC",
        content="Please call me when you are free.",
        timestamp_label="Monday",
        source="WhatsApp",
        category=Category.PERSONAL,
        priority=Priority.MEDIUM,
        unread=False,
        avatar_color="#8A6FD1",
    ),
]

SAMPLE_CONTACTS: list[Contact] = [
    Contact(id="ravi", name="Ravi (Son)", initials="R"),
    Contact(id="priya", name="Priya (Daughter)", initials="P"),
    Contact(id="selvi", name="Selvi (Neighbour)", initials="S"),
]

EXPECTED_ANALYSIS: dict[str, dict] = {
    "MSG001": {
        "category": Category.BILL_DUE,
        "intent": "Payment reminder",
        "priority": Priority.HIGH,
        "needs_action": True,
        "entities": {"amount": "₹2,450", "date_phrase": "15 December"},
        "actions": ["MORE_DETAILS", "REPLY", "SET_REMINDER", "FORWARD", "ASK"],
    },
    "MSG002": {
        "category": Category.DEADLINE,
        "intent": "Project submission deadline",
        "priority": Priority.HIGH,
        "needs_action": True,
        "entities": {"deadline_phrase": "before Friday"},
        "actions": ["MORE_DETAILS", "REPLY", "SET_REMINDER", "FORWARD", "ASK"],
    },
    "MSG003": {
        "category": Category.BANK_NOTIFICATION,
        "intent": "Banking information",
        "priority": Priority.LOW,
        "needs_action": False,
        "entities": {"url": "https://example.com/account-statement"},
        "actions": ["MORE_DETAILS", "ASK", "FORWARD", "CHECK_LINK_SAFETY"],
    },
    "MSG004": {
        "category": Category.DELIVERY,
        "intent": "Delivery notification",
        "priority": Priority.MEDIUM,
        "needs_action": True,
        "entities": {"relative_date": "tomorrow", "time_window": "10 AM–2 PM"},
        "actions": ["MORE_DETAILS", "SET_REMINDER", "FORWARD", "ASK"],
    },
    "MSG005": {
        "category": Category.PERSONAL,
        "intent": "Request to call",
        "priority": Priority.MEDIUM,
        "needs_action": True,
        "entities": {},
        "actions": ["MORE_DETAILS", "REPLY", "SET_REMINDER", "FORWARD", "ASK"],
    },
}
