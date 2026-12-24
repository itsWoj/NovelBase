"""Acquisition rights, immutable job selections and versioned chapter text."""

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    for sql in (
        "ALTER TABLE rights_records ADD COLUMN fetch_text INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE rights_records ADD COLUMN store_text INTEGER NOT NULL DEFAULT 0",
        """UPDATE rights_records SET fetch_text=1,store_text=1,
        evidence='Original NovelFinder demo, tide v1, local text storage only, 2026-12-24'
        WHERE source='fixture'""",
        "ALTER TABLE library_items ADD COLUMN manifest_version INTEGER NOT NULL DEFAULT 0",
        """CREATE TABLE chapter_content(
        id INTEGER PRIMARY KEY,edition INTEGER NOT NULL,chapter TEXT NOT NULL,
        revision TEXT NOT NULL,body TEXT NOT NULL,digest TEXT NOT NULL,
        evidence TEXT NOT NULL, attribution TEXT NOT NULL, acquired_at INTEGER NOT NULL,
        FOREIGN KEY(edition,chapter) REFERENCES chapters(edition,external_id),
        UNIQUE(edition,chapter,revision,evidence))""",
        """CREATE TABLE acquired(item INTEGER NOT NULL REFERENCES library_items(id),
        chapter TEXT NOT NULL,content INTEGER NOT NULL REFERENCES chapter_content(id),
        PRIMARY KEY(item,chapter))""",
        """CREATE TABLE jobs(id INTEGER PRIMARY KEY,item INTEGER NOT NULL REFERENCES library_items(id),
        request_key TEXT NOT NULL UNIQUE, catalog TEXT NOT NULL,first INTEGER NOT NULL,last INTEGER NOT NULL,
        state TEXT NOT NULL DEFAULT 'queued', lease TEXT, expires REAL, retry_at REAL DEFAULT 0,
        created INTEGER NOT NULL DEFAULT (unixepoch()))""",
        """CREATE UNIQUE INDEX active_item ON jobs(item) WHERE state IN ('queued','running')""",
        """CREATE TABLE job_items(job INTEGER NOT NULL REFERENCES jobs(id),position INTEGER NOT NULL,
        chapter TEXT NOT NULL,title TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'pending',
        attempts INTEGER NOT NULL DEFAULT 0,error TEXT,PRIMARY KEY(job,chapter),UNIQUE(job,position))""",
    ):
        op.execute(sql)


def downgrade():
    raise RuntimeError("Restore a verified backup to preserve acquired chapters.")
