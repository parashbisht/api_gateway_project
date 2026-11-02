from sqlalchemy.orm import declarative_base

Base = declarative_base()

from app.models import user, doctor_profile, availability, blocked_period, appointment  # noqa: F401
