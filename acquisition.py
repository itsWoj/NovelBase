"""Local owner queue. Only original fixture text has an acquisition grant."""

import hashlib
import math
import time
import json
import re
from dataclasses import dataclass
from sqlalchemy import text
from library import OWNER, rights, next_id
from scrapers import SOURCES, CHAPTERS, Blocked

MAX_RANGE = 25
MAX_TOTAL = 250
REVISION = "tide-v1"


class Invalid(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def sql(conn, statement, **args):
    return conn.execute(text(statement), args)


@dataclass(frozen=True)
class Catalog:
    edition: int
    evidence: str
    rows: list
    version: str


def catalog(conn, item):
    row = sql(
        conn,
        """SELECT e.id,e.source,e.external_id FROM editions e
        JOIN library_items l ON e.id=l.edition WHERE l.id=:item AND l.owner=:owner""",
        item=item,
        owner=OWNER,
    ).first()
    if not row:
        raise Invalid("Library item not found.", 404)
    grant = rights(conn, row.source)
    if (
        (row.source, row.external_id) != ("fixture", "tide")
        or not grant.catalog
        or not {"fetch_text", "store_text"} <= SOURCES[row.source].capabilities
    ):
        raise Blocked
    if not sql(
        conn,
        "SELECT 1 FROM rights_records WHERE source='fixture' AND fetch_text=1 AND store_text=1",
    ).scalar():
        raise Blocked
    rows = [
        tuple(r)
        for r in sql(
            conn,
            "SELECT position,external_id,title FROM chapters WHERE edition=:e ORDER BY position",
            e=row.id,
        )
    ]
    if rows != [(i, k, t) for i, (k, t, _) in enumerate(CHAPTERS, 1)]:
        raise Invalid("Catalog changed. Refresh the saved edition.", 409)
    version = hashlib.sha256(
        json.dumps([item, rows, REVISION, grant.evidence]).encode()
    ).hexdigest()
    return Catalog(row.id, grant.evidence, rows, version)


def enqueue(engine, item, first, last, version, key):
    if not re.fullmatch("[a-f0-9]{32}", key) or not all(
        re.fullmatch("[1-9][0-9]{0,5}", v) for v in (first, last)
    ):
        raise Invalid("Choose whole chapter positions.")
    first, last = int(first), int(last)
    with engine.execution_options(writing=True).begin() as c:
        cat = catalog(c, item)
        if version != cat.version:
            raise Invalid("Catalog changed. Reload before selecting.", 409)
        if not 1 <= first <= last <= len(cat.rows):
            raise Invalid("Select an inclusive range in catalog order.")
        old = sql(c, "SELECT * FROM jobs WHERE request_key=:key", key=key).first()
        if old:
            if (old.item, old.first, old.last, old.catalog) != (
                item,
                first,
                last,
                version,
            ):
                raise Invalid("This form was already used. Reload the edition.", 409)
            return old.id
        if sql(
            c,
            "SELECT 1 FROM jobs WHERE item=:item AND state IN ('queued','running')",
            item=item,
        ).first():
            raise Invalid(
                "A job is already active. Open the edition to see progress.", 409
            )
        selection = cat.rows[first - 1 : last]
        existing = set(
            sql(c, "SELECT chapter FROM acquired WHERE item=:item", item=item).scalars()
        )
        total = sql(
            c,
            "SELECT count(*) FROM acquired JOIN library_items l ON l.id=item WHERE owner=:o",
            o=OWNER,
        ).scalar()
        if (
            len(selection) > MAX_RANGE
            or total + sum(k not in existing for _, k, _ in selection) > MAX_TOTAL
        ):
            raise Invalid("Chapter quota exceeded.", 429)
        job = sql(
            c,
            "INSERT INTO jobs(id,item,request_key,catalog,first,last) VALUES(:id,:item,:key,:version,:first,:last) RETURNING id",
            id=next_id(c, "jobs"),
            item=item,
            key=key,
            version=version,
            first=first,
            last=last,
        ).scalar_one()
        for position, chapter, title in selection:
            sql(
                c,
                "INSERT INTO job_items(job,position,chapter,title) VALUES(:job,:pos,:chapter,:title)",
                job=job,
                pos=position,
                chapter=chapter,
                title=title,
            )
        return job


def lookup(c, job):
    row = sql(
        c,
        """SELECT j.* FROM jobs j JOIN library_items l ON j.item=l.id
        WHERE j.id=:job AND l.owner=:owner""",
        job=job,
        owner=OWNER,
    ).first()
    if not row:
        raise Invalid("Job not found.", 404)
    return row


def stop(c, job, state):
    sql(
        c,
        "UPDATE jobs SET state=:state,lease=NULL,expires=NULL WHERE id=:job AND state IN ('queued','running')",
        state=state,
        job=job,
    )
    sql(
        c,
        "UPDATE job_items SET state=:state WHERE job=:job AND state='pending'",
        state=state,
        job=job,
    )


def cancel(engine, job):
    with engine.execution_options(writing=True).begin() as c:
        lookup(c, job)
        stop(c, job, "cancelled")


def current(c, row):
    try:
        cat = catalog(c, row.item)
        if cat.version == row.catalog:
            return cat
    except (Blocked, Invalid):
        pass
    stop(c, row.id, "blocked")
    return None


def summary(c, row):
    parts = sql(
        c,
        "SELECT position,title,state,attempts,error FROM job_items WHERE job=:j ORDER BY position",
        j=row.id,
    ).all()
    now = time.time()
    message = ""
    if row.state == "queued":
        if row.retry_at > now:
            message = f"Retry in {math.ceil(row.retry_at - now)} s."
        else:
            age = max(0, int(now - max(row.created, row.retry_at)))
            message = f"Waiting for a worker · {age} s."
            if age >= 10:
                message += " Check that python worker.py is running with the same NOVELFINDER_DB as Flask."
    elif row.state == "running":
        part = next(p for p in parts if p.state == "pending")
        remaining = math.ceil(row.expires - now)
        message = (
            f"Processing chapter {part.position} · attempt {part.attempts} · worker lease expires in {remaining} s."
            if remaining > 0
            else "Worker lease expired. Waiting for a worker to resume. Check python worker.py."
        )
    return dict(
        message=message,
        job=row,
        parts=parts,
        total=len(parts),
        done=sum(r.state in ("saved", "skipped") for r in parts),
    )


def overview(engine, item):
    with engine.connect() as c:
        cat = catalog(c, item)
        saved = set(
            sql(
                c,
                """SELECT a.chapter FROM acquired a JOIN chapter_content t ON t.id=a.content
          WHERE a.item=:i AND t.evidence=:e AND t.revision=:v""",
                i=item,
                e=cat.evidence,
                v=REVISION,
            ).scalars()
        )
        job = sql(
            c, "SELECT * FROM jobs WHERE item=:i ORDER BY id DESC LIMIT 1", i=item
        ).first()
        return cat, saved, summary(c, job) if job else None
