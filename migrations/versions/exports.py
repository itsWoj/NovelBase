"""One validated download per library membership."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    # Never recycle public URLs after a book and its jobs are removed.
    op.execute("CREATE TABLE counters(name TEXT PRIMARY KEY, value INTEGER NOT NULL)")
    for table in ("library_items", "jobs"):
        op.execute(
            f"INSERT INTO counters SELECT '{table}', coalesce(max(id),0) FROM {table}"
        )
    op.execute(
        "ALTER TABLE rights_records ADD COLUMN export_epub INTEGER NOT NULL DEFAULT 0"
    )
    op.execute("UPDATE rights_records SET export_epub=1 WHERE source='fixture'")
    op.execute("""CREATE TABLE exports(
        item INTEGER PRIMARY KEY REFERENCES library_items(id) ON DELETE CASCADE,
        version INTEGER NOT NULL, catalog TEXT NOT NULL, manifest TEXT NOT NULL,
        digest TEXT NOT NULL, data BLOB NOT NULL, created INTEGER DEFAULT (unixepoch()))""")


def downgrade():
    raise RuntimeError("Restore a verified backup instead of discarding books.")
