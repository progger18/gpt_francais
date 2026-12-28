"""Initial database schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=True, unique=True),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("dev_identifier", sa.String(length=80), nullable=True, unique=True),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "auth_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_auth_sessions_expiry", "auth_sessions", ["expires_at"])
    op.create_table(
        "lexemes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("language_code", sa.String(length=8), nullable=False),
        sa.Column("lemma", sa.String(length=120), nullable=False),
        sa.Column("normalized_lemma", sa.String(length=120), nullable=False),
        sa.Column("part_of_speech", sa.String(length=24), nullable=False),
        sa.Column("translation_ru", sa.String(length=300), nullable=False),
        sa.Column("gender", sa.String(length=16), nullable=True),
        sa.Column("ipa", sa.String(length=120), nullable=True),
        sa.Column("audio_path", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("language_code", "normalized_lemma", "part_of_speech", name="uq_lexeme_identity"),
        sa.CheckConstraint("gender IS NULL OR gender IN ('masculine', 'feminine', 'invariable')", name="ck_lexeme_gender"),
    )
    op.create_table(
        "grammar_exercises",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(length=100), nullable=False, unique=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("level", sa.String(length=2), nullable=False),
        sa.Column("topic", sa.String(length=100), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("accepted_answers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("difficulty", sa.SmallInteger(), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("level IN ('A1', 'A2', 'B1', 'B2', 'C1')", name="ck_grammar_level"),
        sa.CheckConstraint("difficulty BETWEEN 1 AND 5", name="ck_grammar_difficulty"),
    )
    op.create_index("ix_grammar_level_published", "grammar_exercises", ["level", "is_published"])
    op.create_table(
        "user_vocabulary",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lexeme_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("lexemes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source", sa.String(length=24), nullable=False),
        sa.Column("personal_note", sa.Text(), nullable=True),
        sa.Column("added_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "lexeme_id", name="uq_user_lexeme"),
    )
    op.create_index("ix_user_vocabulary_user_added", "user_vocabulary", ["user_id", "added_at"])
    op.create_table(
        "review_cards",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_vocabulary_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_vocabulary.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("repetitions", sa.Integer(), nullable=False),
        sa.Column("interval_days", sa.Integer(), nullable=False),
        sa.Column("ease_factor", sa.Numeric(4, 2), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lapses", sa.Integer(), nullable=False),
        sa.CheckConstraint("repetitions >= 0", name="ck_review_repetitions"),
        sa.CheckConstraint("interval_days >= 0", name="ck_review_interval"),
        sa.CheckConstraint("ease_factor >= 1.30", name="ck_review_ease"),
    )
    op.create_index("ix_review_cards_due", "review_cards", ["due_at"])
    op.create_table(
        "review_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("review_card_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("review_cards.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quality", sa.SmallInteger(), nullable=False),
        sa.Column("previous_interval", sa.Integer(), nullable=False),
        sa.Column("new_interval", sa.Integer(), nullable=False),
        sa.Column("previous_ease", sa.Numeric(4, 2), nullable=False),
        sa.Column("new_ease", sa.Numeric(4, 2), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quality BETWEEN 0 AND 5", name="ck_review_quality"),
    )
    op.create_index("ix_review_logs_card_date", "review_logs", ["review_card_id", "reviewed_at"])
    op.create_table(
        "grammar_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exercise_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("grammar_exercises.id", ondelete="CASCADE"), nullable=False),
        sa.Column("submitted_answer", sa.Text(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_grammar_attempt_user_date", "grammar_attempts", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_grammar_attempt_user_date", table_name="grammar_attempts")
    op.drop_table("grammar_attempts")
    op.drop_index("ix_review_logs_card_date", table_name="review_logs")
    op.drop_table("review_logs")
    op.drop_index("ix_review_cards_due", table_name="review_cards")
    op.drop_table("review_cards")
    op.drop_index("ix_user_vocabulary_user_added", table_name="user_vocabulary")
    op.drop_table("user_vocabulary")
    op.drop_index("ix_grammar_level_published", table_name="grammar_exercises")
    op.drop_table("grammar_exercises")
    op.drop_table("lexemes")
    op.drop_index("ix_auth_sessions_expiry", table_name="auth_sessions")
    op.drop_table("auth_sessions")
    op.drop_table("users")
