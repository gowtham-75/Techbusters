"""Idempotent seeding: inserts canonical messages/contacts only when missing."""

from __future__ import annotations

from sqlalchemy.orm import Session, sessionmaker

from app.db.models import ContactRecord, MessageRecord
from app.seed.sample_messages import SAMPLE_CONTACTS, SAMPLE_MESSAGES


def seed_database(session_factory: sessionmaker[Session]) -> dict[str, int]:
    inserted = {"messages": 0, "contacts": 0}
    with session_factory() as session, session.begin():
        for order, msg in enumerate(SAMPLE_MESSAGES):
            if session.get(MessageRecord, msg.id) is None:
                session.add(
                    MessageRecord(
                        id=msg.id,
                        sender=msg.sender,
                        initials=msg.initials,
                        content=msg.content,
                        timestamp_label=msg.timestamp_label,
                        source=msg.source,
                        category=msg.category.value,
                        priority=msg.priority.value,
                        unread=msg.unread,
                        avatar_color=msg.avatar_color,
                        sort_order=order,
                    )
                )
                inserted["messages"] += 1
        for contact in SAMPLE_CONTACTS:
            if session.get(ContactRecord, contact.id) is None:
                session.add(ContactRecord(id=contact.id, name=contact.name, initials=contact.initials))
                inserted["contacts"] += 1
    return inserted
