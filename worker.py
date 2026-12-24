"""Run one local acquisition worker. No HTTP chapter providers are registered."""

import hashlib
import secrets
import time
from dataclasses import dataclass

from bs4 import BeautifulSoup
from acquisition import sql, current, lookup, stop, REVISION
from scrapers import CHAPTERS, Blocked

LEASE = 30
ATTEMPTS = 3
MAX_BYTES = 256 * 1024


@dataclass(frozen=True)
class Claim:
    job: int
    chapter: str
    lease: str
    attempts: int


def fetch(key):
    for uid, _, body in CHAPTERS:
        if uid == key:
            return body
    raise Blocked


def clean(raw):
    if not isinstance(raw, str) or len(raw.encode()) > MAX_BYTES:
        raise ValueError
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup.select("script,style,iframe,object,form,svg,template"):
        tag.decompose()
    body = "\n".join(" ".join(line.split()) for line in soup.stripped_strings)
    if not body or any(ord(ch) < 32 and ch != "\n" for ch in body):
        raise ValueError
    return body


def settle(c, job, now):
    states = list(sql(c, "SELECT state FROM job_items WHERE job=:j", j=job).scalars())
    if "pending" in states:
        state = "queued"
    elif "failed" not in states:
        state = "completed"
    else:
        state = (
            "partial" if any(s in ("saved", "skipped") for s in states) else "failed"
        )
    sql(
        c,
        "UPDATE jobs SET state=:s,lease=NULL,expires=NULL,retry_at=:t WHERE id=:j",
        s=state,
        t=now,
        j=job,
    )


def claim(engine, now):
    with engine.execution_options(writing=True).begin() as c:
        if sql(
            c, "SELECT 1 FROM jobs WHERE state='running' AND expires>:t", t=now
        ).first():
            return None
        row = sql(
            c,
            """SELECT * FROM jobs WHERE (state='queued' AND retry_at<=:t)
            OR (state='running' AND expires<=:t) ORDER BY id LIMIT 1""",
            t=now,
        ).first()
        if not row:
            return None
        cat = current(c, row)
        if cat is None:
            return True
        part = sql(
            c,
            "SELECT * FROM job_items WHERE job=:j AND state='pending' ORDER BY position LIMIT 1",
            j=row.id,
        ).one()
        args = dict(j=row.id, k=part.chapter)
        cached = sql(
            c,
            """SELECT 1 FROM acquired a JOIN chapter_content t ON a.content=t.id
            WHERE a.item=:item AND a.chapter=:k AND t.revision=:rev AND t.evidence=:e""",
            item=row.item,
            k=part.chapter,
            rev=REVISION,
            e=cat.evidence,
        ).first()
        if cached or part.attempts >= ATTEMPTS:
            sql(
                c,
                "UPDATE job_items SET state=:s,error=:err WHERE job=:j AND chapter=:k",
                s="skipped" if cached else "failed",
                err=None if cached else "Worker interrupted repeatedly",
                **args,
            )
            settle(c, row.id, now)
            return True
        lease = secrets.token_hex(16)
        sql(
            c,
            "UPDATE jobs SET state='running',lease=:token,expires=:expiry WHERE id=:j",
            token=lease,
            expiry=now + LEASE,
            j=row.id,
        )
        sql(
            c,
            "UPDATE job_items SET attempts=attempts+1,error=NULL WHERE job=:j AND chapter=:k",
            **args,
        )
        return Claim(row.id, part.chapter, lease, part.attempts + 1)


def finish(engine, task, now, body=None, failure=None, retry=False):
    with engine.execution_options(writing=True).begin() as c:
        row = lookup(c, task.job)
        if row.lease != task.lease or row.expires <= now:
            return
        cat = current(c, row)
        if not cat:
            return
        if failure == "blocked":
            stop(c, row.id, "blocked")
            return
        state = "failed"
        if retry and task.attempts < ATTEMPTS:
            state = "pending"
            now += 2**task.attempts
        elif body:
            digest = hashlib.sha256(body.encode()).hexdigest()
            content = sql(
                c,
                """INSERT INTO chapter_content(edition,chapter,revision,body,digest,evidence,attribution,acquired_at)
              VALUES(:ed,:k,:v,:b,:d,:e,'NovelFinder demo · The Clockwork Estuary',:t)
              ON CONFLICT(edition,chapter,revision,evidence) DO UPDATE SET revision=excluded.revision
              RETURNING id""",
                ed=cat.edition,
                k=task.chapter,
                v=REVISION,
                b=body,
                d=digest,
                e=cat.evidence,
                t=int(now),
            ).scalar_one()
            sql(
                c,
                """INSERT INTO acquired VALUES(:i,:k,:content) ON CONFLICT(item,chapter)
                DO UPDATE SET content=excluded.content""",
                i=row.item,
                k=task.chapter,
                content=content,
            )
            sql(
                c,
                "UPDATE library_items SET manifest_version=manifest_version+1 WHERE id=:i",
                i=row.item,
            )
            state = "saved"
        sql(
            c,
            "UPDATE job_items SET state=:s,error=:err WHERE job=:j AND chapter=:k",
            s=state,
            err=failure,
            j=row.id,
            k=task.chapter,
        )
        settle(c, row.id, now)


def step(engine, clock=time.time):
    task = claim(engine, clock())
    if not isinstance(task, Claim):
        return bool(task)
    try:
        body = clean(fetch(task.chapter))
    except Blocked:
        finish(engine, task, clock(), failure="blocked")
    except (TimeoutError, ConnectionError):
        finish(engine, task, clock(), failure="Temporary source error", retry=True)
    except ValueError:
        finish(engine, task, clock(), failure="Invalid chapter text")
    else:
        finish(engine, task, clock(), body=body)
    return True


if __name__ == "__main__":
    from app import create_app

    engine = create_app().extensions["library"]
    try:
        while True:
            time.sleep(0.5 if step(engine) else 1)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()
