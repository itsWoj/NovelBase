from pathlib import Path
import json
from dataclasses import asdict
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, text, URL
from catalog import Edition, Rights
from scrapers import SOURCES, Blocked, GRANTS

OWNER = 1


def next_id(conn, table):
    return conn.execute(
        text("UPDATE counters SET value=value+1 WHERE name=:name RETURNING value"),
        {"name": table},
    ).scalar_one()


def connect(path):
    engine = create_engine(URL.create("sqlite", database=str(path)))

    @event.listens_for(engine, "connect")
    def foreign_keys(db, _):
        db.isolation_level = None
        db.execute("PRAGMA foreign_keys=ON")

    @event.listens_for(engine, "begin")
    def start(conn):
        conn.exec_driver_sql(
            "BEGIN IMMEDIATE"
            if conn.get_execution_options().get("writing")
            else "BEGIN"
        )

    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    with engine.execution_options(writing=True).begin() as conn:
        config.attributes["connection"] = conn
        command.upgrade(config, "head")
    return engine


def rights(conn, source):
    adapter = SOURCES.get(source)
    if not adapter or not adapter.enabled or not GRANTS <= adapter.capabilities:
        raise Blocked
    row = conn.execute(
        text("""SELECT catalog,evidence FROM rights_records r
        JOIN sources s ON s.id=r.source WHERE s.enabled=1 AND metadata=1
        AND r.source=:source AND trim(evidence)<>''"""),
        {"source": source},
    ).first()
    if not row:
        raise Blocked
    return Rights(
        source, row.catalog == 1 and "catalog" in adapter.capabilities, row.evidence
    )


def save(engine, item):
    data = asdict(item)
    chapters = data.pop("chapters")
    with engine.execution_options(writing=True).begin() as conn:
        grant = rights(conn, item.source)
        if chapters and not grant.catalog:
            raise Blocked
        edition = conn.execute(
            text("""INSERT INTO editions(source,external_id,metadata)
            VALUES(:source,:key,:data) ON CONFLICT(source,external_id)
            DO UPDATE SET metadata=excluded.metadata RETURNING id"""),
            dict(source=item.source, key=item.key, data=json.dumps(data)),
        ).scalar_one()
        for position, (key, title) in enumerate(chapters, 1):
            conn.execute(
                text("""INSERT INTO chapters VALUES(:edition,:key,:position,:title)
                ON CONFLICT(edition,external_id) DO UPDATE SET title=excluded.title,position=excluded.position"""),
                dict(edition=edition, key=key, position=position, title=title),
            )
        args = dict(owner=OWNER, edition=edition)
        existing = conn.execute(
            text(
                "SELECT id FROM library_items WHERE owner=:owner AND edition=:edition"
            ),
            args,
        ).scalar()
        if existing is not None:
            return existing
        key = next_id(conn, "library_items")
        conn.execute(
            text(
                "INSERT INTO library_items(id,owner,edition) VALUES(:id,:owner,:edition)"
            ),
            dict(args, id=key),
        )
        return key


def items(engine, item_id=None):
    query = """SELECT l.id,e.source,e.id AS edition,e.metadata FROM library_items l
        JOIN editions e ON e.id=l.edition WHERE owner=:owner"""
    if item_id is not None:
        query += " AND l.id=:id"
    with engine.connect() as conn:
        for row in conn.execute(
            text(query + " ORDER BY l.id DESC"), dict(owner=OWNER, id=item_id)
        ):
            try:
                grant = rights(conn, row.source)
            except Blocked:
                if item_id is not None:
                    raise
                yield row.id, None
                continue
            chapters = ()
            if grant.catalog and item_id is not None:
                chapters = tuple(
                    tuple(r)
                    for r in conn.execute(
                        text(
                            "SELECT external_id,title FROM chapters WHERE edition=:id ORDER BY position"
                        ),
                        dict(id=row.edition),
                    )
                )
            yield row.id, Edition(**json.loads(row.metadata), chapters=chapters)
