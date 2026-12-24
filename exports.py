"""Only publish fully validated snapshots. No provider requests."""

import json
from hashlib import sha256
import epub
from acquisition import catalog, sql, Invalid, REVISION
from library import OWNER
from scrapers import Blocked, TITLE


def snapshot(c, item):
    cat = catalog(c, item)
    if not sql(
        c, "SELECT 1 FROM rights_records WHERE source='fixture' AND export_epub=1"
    ).scalar():
        raise Blocked
    version = sql(
        c, "SELECT manifest_version FROM library_items WHERE id=:i", i=item
    ).scalar_one()
    records = sql(
        c,
        """SELECT h.position,h.title,h.external_id,t.body,t.digest,t.revision,t.evidence
        FROM acquired a JOIN chapter_content t ON t.id=a.content
        JOIN chapters h ON h.edition=t.edition AND h.external_id=t.chapter
        WHERE a.item=:i AND t.edition=:e AND a.chapter=t.chapter ORDER BY h.position""",
        i=item,
        e=cat.edition,
    ).all()
    if (
        len(records)
        != sql(c, "SELECT count(*) FROM acquired WHERE item=:i", i=item).scalar()
    ):
        raise Invalid("Invalid chapter membership.", 409)
    for r in records:
        if r.evidence != cat.evidence or r.revision != REVISION:
            raise Blocked
        if not r.body.strip() or sha256(r.body.encode()).hexdigest() != r.digest:
            raise Invalid("Chapter integrity check failed.", 422)
    manifest = {r.external_id: r.digest for r in records}
    missing = [pos for pos, key, _ in cat.rows if key not in manifest]
    return (
        (version, cat.version, manifest),
        missing,
        [(r.position, r.title, r.body) for r in records],
    )


def publish(engine, item, partial):
    with engine.connect() as c:
        stamp, missing, rows = snapshot(c, item)
    if not rows or (missing and not partial):
        raise Invalid("Save chapters or confirm a partial edition first.", 409)
    data = epub.build(TITLE, "NovelFinder demo", "urn:novelfinder:fixture:tide", rows)
    epub.validate(data)
    with engine.execution_options(writing=True).begin() as c:
        if snapshot(c, item)[0] != stamp:
            raise Invalid("Chapters changed. Please rebuild.", 409)
        sql(
            c,
            """INSERT OR REPLACE INTO exports(item,version,catalog,manifest,digest,data)
            VALUES(:i,:v,:cat,:m,:d,:b)""",
            i=item,
            v=stamp[0],
            cat=stamp[1],
            m=json.dumps(stamp[2]),
            d=sha256(data).hexdigest(),
            b=data,
        )


def download(engine, item):
    with engine.connect() as c:
        (_, catalog_id, current), _, _ = snapshot(c, item)
        old = sql(c, "SELECT * FROM exports WHERE item=:i", i=item).first()
        if not old:
            raise Invalid("Build the EPUB first.", 404)
        if (
            old.catalog != catalog_id
            or not json.loads(old.manifest).items() <= current.items()
        ):
            raise Blocked
        if sha256(old.data).hexdigest() != old.digest:
            raise Invalid("Download damaged. Rebuild the book.", 422)
        return old.data


def remove(engine, item):
    with engine.execution_options(writing=True).begin() as c:
        edition = sql(
            c,
            "SELECT edition FROM library_items WHERE id=:i AND owner=:o",
            i=item,
            o=OWNER,
        ).scalar()
        if not edition:
            raise Invalid("Library item not found.", 404)
        if sql(
            c,
            "SELECT 1 FROM jobs WHERE item=:i AND state IN ('queued','running')",
            i=item,
        ).first():
            raise Invalid("Cancel the active job first.", 409)
        sql(
            c,
            "DELETE FROM job_items WHERE job IN (SELECT id FROM jobs WHERE item=:i)",
            i=item,
        )
        sql(c, "DELETE FROM jobs WHERE item=:i", i=item)
        sql(c, "DELETE FROM acquired WHERE item=:i", i=item)
        sql(c, "DELETE FROM library_items WHERE id=:i", i=item)
        if not sql(
            c, "SELECT 1 FROM library_items WHERE edition=:e", e=edition
        ).first():
            sql(c, "DELETE FROM chapter_content WHERE edition=:e", e=edition)
            sql(c, "DELETE FROM chapters WHERE edition=:e", e=edition)
            sql(c, "DELETE FROM editions WHERE id=:e", e=edition)
