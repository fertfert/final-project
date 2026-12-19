from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute(
        "CREATE TABLE equipment(id bigserial PRIMARY KEY,name text NOT NULL, normalized text NOT NULL UNIQUE)"
    )
    op.execute("""CREATE TABLE room_equipment(resource_id bigint REFERENCES resources,
        equipment_id bigint REFERENCES equipment,PRIMARY KEY(resource_id,equipment_id))""")
    op.execute(
        "CREATE INDEX equipment_rooms ON room_equipment(equipment_id,resource_id)"
    )


def downgrade():
    op.execute("DROP TABLE room_equipment,equipment")
