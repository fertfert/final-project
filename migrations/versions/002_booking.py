from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("""CREATE TABLE bookings(
    id bigserial PRIMARY KEY, resource_id bigint NOT NULL REFERENCES resources,
    user_id bigint NOT NULL REFERENCES users, starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL CHECK(ends_at>starts_at),
    status text NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','confirmed','cancelled')),
    comment text, created_at timestamptz NOT NULL DEFAULT now(), calendar_data_stale boolean NOT NULL,
    CONSTRAINT no_overlap EXCLUDE USING gist
    (resource_id WITH =, tstzrange(starts_at,ends_at,'[)') WITH &&) WHERE(status <> 'cancelled'))""")
    op.execute("CREATE INDEX by_start ON bookings(user_id,starts_at,id)")
    op.execute("CREATE INDEX by_creation ON bookings(user_id,created_at,id)")
    op.execute("CREATE INDEX by_resource ON bookings(resource_id,starts_at)")
    op.execute(
        "CREATE INDEX pending_age ON bookings(created_at) WHERE status='pending'"
    )
    op.execute("""CREATE TABLE attempts(user_id bigint REFERENCES users,key uuid,
        payload jsonb NOT NULL,result jsonb NOT NULL,PRIMARY KEY(user_id,key))""")


def downgrade():
    op.execute("DROP TABLE attempts,bookings")
