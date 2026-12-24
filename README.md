# NovelFinder

Search for an exact title on NovelPhoenix or browse the three-chapter offline demo. Save editions to one local SQLite library. This development app has no accounts or network access controls. Keep it on loopback.

## Setup
Use Linux with CPython 3.14.4, venv, pip and a POSIX shell. From the root of a fresh checkout with no .venv, run the following commands. Package installation needs internet access.
```sh
python3.14 --version
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

## Test
These checks use synthetic responses and isolated databases.
```sh
python -m compileall -q *.py scrapers migrations
python -m ruff check .
python -m ruff format --check .
python -m unittest discover -v
```

## Run
```sh
python -m flask --app app run --host 127.0.0.1 --port 5000
```
Open http://127.0.0.1:5000/ and select **Return of the Runebound Professor** for live metadata. Search sends a normalized title to NovelPhoenix. A cover may load from that site. The provider uses exact URL slugs. Partial, misspelled or non-Latin titles can fail.

Choose **Explore the offline catalog**, then **The Clockwork Estuary**. Select **View details** and **Add to library**. Repeated saves refresh metadata without duplicating membership. Stop with Ctrl+C, restart and open **My library**. A new shell needs `. .venv/bin/activate`. Preview links expire after 30 minutes or a restart. Reopen saved items through the library.

## Local data and controls
The Flask factory applies Alembic migrations at startup. The default file is instance/library.sqlite, excluded from Git. Set NOVELFINDER_DB to an absolute path to isolate a test library. Stop the server and back up the file before upgrades. Restore from backup if needed. No automatic downgrade. Every client reaching the service shares one owner.

Set NOVELFINDER_SOURCE=fixture before starting for offline-only mode. From an activated shell, run `python -m flask --app app source novelphoenix off` to persistently block a provider, including saved details. Replace off with on after review. The fixture source name is fixture. Use the same database for both commands and server. A disabled source retains its saved rows.

Only the original demo provides actual chapter titles. NovelPhoenix is metadata-only. Chapter acquisition is local to the original demo. No third-party chapter downloads or public deployment. The Wikisource candidate awaits [review](https://github.com/itsWoj/NovelBase/issues/1).

## License and scope
Project code is under [Apache License 2.0](LICENSE). The original synthetic story is local test material. Its prose and existing SVGs are outside the code grant. Verify artwork provenance before distribution. No external book, cover or provider rights are granted. See [source review](SOURCE_REVIEW.md).

## Saving demo chapters

If upgrading, stop Flask and back up instance/library.sqlite before starting the new version. Migration 002 runs automatically. Start Flask as shown above. In a second terminal in the same checkout, run one worker with the same NOVELFINDER_DB setting as Flask.

```sh
. .venv/bin/activate
python worker.py
```

Open **My library → The Clockwork Estuary** after adding the offline demo. Choose **From** and **Through**, then **Save chapters**. A queued job waits until the worker runs. Keep the worker running to process jobs. Ctrl+C stops it. Restart the same command to recover unfinished work. An abandoned claim expires in 30 seconds.

The worker copies only this original story's text into SQLite. No chapter request goes to the Internet. Live NovelPhoenix continues to provide metadata only. No reader, EPUB or export is included.

Each successful chapter is committed separately. Cancel preserves saved chapters. After a failure or cancellation select the range again to retry missing entries. Existing chapters with matching revision and evidence are skipped. Transient errors allow three attempts with waits of two and four seconds. Invalid or empty text fails without retries. Source disablement blocks active work. Re-enabling does not restart blocked jobs.

Local limits are 25 chapters per request, 250 stored per owner, one active job per library item and 256 KiB per input chapter. The demo has only three chapters. Do not edit stored rows by hand. Back up the database with both processes stopped.

## Build a local EPUB

Use the Linux x86-64 setup above. The pinned packages include EPUBCheck 5.4.0 and its private Java runtime. Back up the stopped database before opening the updated app. Migration 003 adds one validated EPUB per library item.

Open the saved demo, save a range and choose **Build EPUB**. Confirm if chapters are missing. The book includes all saved chapters in source order. After saving more, choose **Rebuild EPUB**. Builds run on request from SQLite without a provider call. The previous eligible download remains available if validation fails. Retry from the edition page. Downloaded copies are independent of the library.

**Remove from library** requires confirmation. Cancel active work first. This removes membership, its EPUB, job history and unshared stored chapters. It cannot recall downloaded copies. No external source has export access. See [the source review](SOURCE_REVIEW.md).
