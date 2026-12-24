"""Database tables for accounts, saved plans, progress and reminders.

Privacy: no photographs are stored here. Only the confirmed skin summary, questionnaire answers and the
plan itself are kept, and all of it is deleted with the account (see User.delete_everything).
"""
import json

from flask_login import UserMixin

from extensions import db, login_manager
from modules import clock


class JsonText(db.TypeDecorator):
    """A small JSON document stored as text (works on SQLite and PostgreSQL alike)."""
    impl = db.Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else json.dumps(value, ensure_ascii=False)

    def process_result_value(self, value, dialect):
        return None if value is None else json.loads(value)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    language = db.Column(db.String(5), nullable=False, default="en")
    email_verified_at = db.Column(db.DateTime)
    privacy_ack_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=clock.utcnow)
    last_login_at = db.Column(db.DateTime)

    profile = db.relationship("UserProfile", uselist=False, back_populates="user", cascade="all, delete-orphan")
    preferences = db.relationship("NotificationPreference", uselist=False, back_populates="user",
                                  cascade="all, delete-orphan")
    plans = db.relationship("WellnessPlan", back_populates="user", cascade="all, delete-orphan",
                            order_by="WellnessPlan.id.desc()")

    @property
    def verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def first_name(self) -> str:
        return (self.full_name or "").split(" ")[0]


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id)) if str(user_id).isdigit() else None


class UserProfile(db.Model):
    """The latest questionnaire answers, so a returning user does not start from nothing."""
    __tablename__ = "user_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    data = db.Column(JsonText, nullable=False, default=dict)
    updated_at = db.Column(db.DateTime, default=clock.utcnow, onupdate=clock.utcnow)
    user = db.relationship("User", back_populates="profile")


class QuestionnaireResponse(db.Model):
    __tablename__ = "questionnaire_responses"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    data = db.Column(JsonText, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=clock.utcnow)


class AnalysisSummary(db.Model):
    """What the user confirmed about their skin. Never the photo, masks or raw measurements."""
    __tablename__ = "analysis_summaries"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    skin_type = db.Column(db.String(30))
    acne_level = db.Column(db.String(30))
    sensitivity = db.Column(db.String(10))
    created_at = db.Column(db.DateTime, nullable=False, default=clock.utcnow)


class WellnessPlan(db.Model):
    __tablename__ = "wellness_plans"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    questionnaire_id = db.Column(db.Integer, db.ForeignKey("questionnaire_responses.id", ondelete="SET NULL"))
    analysis_id = db.Column(db.Integer, db.ForeignKey("analysis_summaries.id", ondelete="SET NULL"))
    start_date = db.Column(db.Date, nullable=False)           # Day 1, in the user's own timezone
    end_date = db.Column(db.Date, nullable=False)             # Day 7 = start_date + 6
    timezone = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(12), nullable=False, default="active")   # active | completed | replaced
    questionnaire_snapshot = db.Column(JsonText)
    skin_info = db.Column(JsonText)
    summary = db.Column(JsonText)                             # routine steps, face-pack note, guidance (English source)
    review_feedback = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=clock.utcnow)

    user = db.relationship("User", back_populates="plans")
    activities = db.relationship("DailyPlanActivity", back_populates="plan", cascade="all, delete-orphan",
                                 order_by="DailyPlanActivity.day_number, DailyPlanActivity.position")


class DailyPlanActivity(db.Model):
    __tablename__ = "daily_plan_activities"
    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("wellness_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    day_number = db.Column(db.Integer, nullable=False)        # 1..7
    position = db.Column(db.Integer, nullable=False, default=0)
    key = db.Column(db.String(20), nullable=False)
    kind = db.Column(db.String(20), nullable=False)           # Skincare | Meal | Exercise | Rest | Optional | Wellness
    icon = db.Column(db.String(30))
    label = db.Column(db.String(120), nullable=False)         # English source text, translated when shown
    detail = db.Column(db.Text)

    plan = db.relationship("WellnessPlan", back_populates="activities")
    completion = db.relationship("ActivityCompletionRecord", uselist=False, back_populates="activity",
                                 cascade="all, delete-orphan")


class ActivityCompletionRecord(db.Model):
    __tablename__ = "activity_completion_records"
    id = db.Column(db.Integer, primary_key=True)
    activity_id = db.Column(db.Integer, db.ForeignKey("daily_plan_activities.id", ondelete="CASCADE"),
                            unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    completed_at = db.Column(db.DateTime, nullable=False, default=clock.utcnow)
    # done | skipped | unsuitable. "unsuitable" means this item does not suit the person; it is left out of the totals.
    status = db.Column(db.String(12), nullable=False, default="done", server_default="done")
    activity = db.relationship("DailyPlanActivity", back_populates="completion")


class NotificationPreference(db.Model):
    __tablename__ = "notification_preferences"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    reminders_enabled = db.Column(db.Boolean, nullable=False, default=False)
    reminder_time = db.Column(db.String(5), nullable=False, default="09:00")     # local HH:MM
    timezone = db.Column(db.String(64), nullable=False, default="Asia/Kolkata")
    user = db.relationship("User", back_populates="preferences")


class EmailReminderJob(db.Model):
    __tablename__ = "email_reminder_jobs"
    __table_args__ = (db.UniqueConstraint("plan_id", "kind", name="uq_job_plan_kind"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("wellness_plans.id", ondelete="CASCADE"), nullable=False)
    kind = db.Column(db.String(20), nullable=False, default="day7")
    run_at = db.Column(db.DateTime, nullable=False, index=True)             # naive UTC
    status = db.Column(db.String(12), nullable=False, default="pending", index=True)
    # pending | claimed | sent | failed | cancelled
    attempts = db.Column(db.Integer, nullable=False, default=0)
    claimed_at = db.Column(db.DateTime)
    last_error = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, nullable=False, default=clock.utcnow)


class EmailDeliveryRecord(db.Model):
    __tablename__ = "email_delivery_records"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = db.Column(db.Integer, db.ForeignKey("email_reminder_jobs.id", ondelete="SET NULL"))
    kind = db.Column(db.String(20), nullable=False)         # verify | reset | day7
    subject = db.Column(db.String(200), nullable=False)
    mode = db.Column(db.String(10), nullable=False)         # preview (nothing sent) | smtp (handed to the mail server)
    status = db.Column(db.String(10), nullable=False)       # previewed | sent | failed
    error = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, nullable=False, default=clock.utcnow)


class LoginAttempt(db.Model):
    """Failed sign-ins, kept briefly for rate limiting."""
    __tablename__ = "login_attempts"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(300), nullable=False, index=True)    # "email:<hash>" or "ip:<addr>"
    created_at = db.Column(db.DateTime, nullable=False, default=clock.utcnow, index=True)
