"""
Usage: python -m app.make_admin user@example.com
Promotes an existing user to admin so they can access the fraud review queue.
"""
import sys
from app.core.database import SessionLocal
from app.models.models import User

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m app.make_admin <email>")
        sys.exit(1)

    email = sys.argv[1]
    db = SessionLocal()
    user = db.query(User).filter(User.email == email).one_or_none()
    if not user:
        print(f"No user found with email {email}")
        sys.exit(1)
    user.is_admin = True
    db.commit()
    print(f"{email} is now an admin.")
