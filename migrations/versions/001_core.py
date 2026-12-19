from alembic import op
from argon2 import PasswordHasher
from sqlalchemy import text

revision = "001"
down_revision = None


def upgrade():
    op.execute("""CREATE TABLE users(id bigserial PRIMARY KEY, username text UNIQUE NOT NULL,
        password_hash text NOT NULL, admin boolean NOT NULL)""")
    op.execute("""CREATE TABLE tokens(digest text PRIMARY KEY,user_id bigint REFERENCES users NOT NULL,
        expires timestamptz NOT NULL DEFAULT now()+interval '1 day')""")
    op.execute("""CREATE TABLE resources(id bigserial PRIMARY KEY,name text NOT NULL,
        capacity integer NOT NULL CHECK(capacity BETWEEN 1 AND 500), is_active boolean NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("CREATE INDEX resources_active ON resources(is_active,id)")
    for name in ("alice", "bob", "admin"):
        op.get_bind().execute(
            text(
                "INSERT INTO users(username,password_hash,admin) VALUES(:name,:password,:admin)"
            ),
            {
                "name": name,
                "password": PasswordHasher().hash(name + "-secret"),
                "admin": name == "admin",
            },
        )


def downgrade():
    op.execute("DROP TABLE tokens,resources,users")
