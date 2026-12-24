"""Local owner, source grants and edition membership."""

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    for statement in (
        "CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT NOT NULL)",
        "INSERT INTO users VALUES (1,'Local owner')",
        "CREATE TABLE sources(id TEXT PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 0)",
        "INSERT INTO sources VALUES ('fixture',1),('novelphoenix',1)",
        """CREATE TABLE rights_records(source TEXT PRIMARY KEY REFERENCES sources(id),
            metadata INTEGER NOT NULL DEFAULT 0, catalog INTEGER NOT NULL DEFAULT 0,
            evidence TEXT NOT NULL)""",
        """INSERT INTO rights_records VALUES
            ('fixture',1,1,'Original Clockwork Estuary fixture, local catalog, 2026-12-24'),
            ('novelphoenix',1,0,'Owner-selected local metadata only, 2026-12-24, SOURCE_REVIEW.md')""",
        """CREATE TABLE editions(id INTEGER PRIMARY KEY, source TEXT NOT NULL REFERENCES sources(id),
            external_id TEXT NOT NULL, metadata TEXT NOT NULL, UNIQUE(source,external_id))""",
        """CREATE TABLE chapters(edition INTEGER REFERENCES editions(id), external_id TEXT NOT NULL,
            position INTEGER NOT NULL CHECK(position>0), title TEXT NOT NULL,
            PRIMARY KEY(edition,external_id), UNIQUE(edition,position))""",
        """CREATE TABLE library_items(id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id),
            edition INTEGER NOT NULL REFERENCES editions(id), UNIQUE(owner,edition))""",
    ):
        op.execute(statement)


def downgrade():
    raise RuntimeError("Restore a verified backup instead of dropping library data.")
