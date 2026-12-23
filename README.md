# NovelFinder

Local Flask app with live NovelPhoenix title lookup. From a fresh checkout on Linux, use CPython 3.14.4 with venv and pip, a POSIX shell and network access for package installation. Start at the repository root with no existing .venv. No keys, environment settings, database or migrations are required.

## Setup
```sh
python3.14 --version
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

## Test
Run in the activated shell. These commands mirror GitHub Actions.
```sh
python -m compileall -q *.py scrapers
python -m ruff check .
python -m ruff format --check .
python -m unittest discover -v
```

## Run
```sh
python -m flask --app app run --host 127.0.0.1 --port 5000
```
Open http://127.0.0.1:5000/ and select **Return of the Runebound Professor**. Stop with Ctrl+C. Restart Flask after code changes. Keep the server local.

Live mode sends a normalized title to NovelPhoenix and displays metadata with an optional same-host cover. Use the full title. Partial matches, spelling correction and non-Latin slugs are unsupported. No library, chapter retrieval or EPUB. No permission for public redistribution is implied.

For offline mode start with `NOVELFINDER_SOURCE=fixture python -m flask --app app run` and try The Clockwork Estuary. Tests use mocks. Unknown or disabled sources return 403. Duplicate queries, nonprintable input or more than 200 characters return 400. Invalid provider pages return 502 and request failures return 503.

## License and scope
Project code is under [Apache License 2.0](LICENSE). The synthetic story in scrapers/__init__.py is original local test material. Its prose and the existing SVG artwork are excluded from the code grant. Verify asset provenance before redistribution. No external book, cover or provider rights are granted. See [source review](SOURCE_REVIEW.md).
