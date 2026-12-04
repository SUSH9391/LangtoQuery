"""User accounts table for JWT authentication."""
from alembic import op

revision = "0003_users"
down_revision = "0002_byod_connections"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
      CREATE TABLE IF NOT EXISTS users (
        id VARCHAR(64) PRIMARY KEY,
        email VARCHAR(255) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
      );
      CREATE INDEX IF NOT EXISTS ix_users_email ON users(email);
    """)


def downgrade():
    op.execute("DROP TABLE IF EXISTS users;")
