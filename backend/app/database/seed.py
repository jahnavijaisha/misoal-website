from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Post, User


def seed_database(db: Session) -> None:
    """Insert the Chunk 1 sample content once; never overwrite user data."""
    if db.scalar(select(User.id).limit(1)) is not None:
        return

    john = User(name="John Doe", username="johndoe", email="john@example.com", bio="Just sharing things I like.", location="Bengaluru", profile_picture="JD")
    maya = User(name="Maya Singh", username="maya.builds", email="maya@example.com", bio="Building with curiosity.", location="Bengaluru", profile_picture="MS")
    arjun = User(name="Arjun Patel", username="arjunframes", email="arjun@example.com", bio="Finding light in the city.", location="Bengaluru", profile_picture="AP")
    db.add_all([john, maya, arjun])
    db.flush()
    db.add_all([
        Post(user_id=john.id, content="A slow Sunday, a strong cup of coffee, and a very good book. That's the whole plan.", created_at=datetime(2026, 9, 15, 8, 30, tzinfo=timezone.utc)),
        Post(user_id=maya.id, content="Tiny reminder: make room in your week for the things that make you curious.", created_at=datetime(2026, 9, 14, 16, 45, tzinfo=timezone.utc)),
        Post(user_id=arjun.id, content="The rain found every neon sign in the city tonight. Bengaluru after dark is something else.", created_at=datetime(2026, 9, 14, 10, 15, tzinfo=timezone.utc)),
    ])
    db.commit()
