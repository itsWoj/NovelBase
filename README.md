# NovelFinder

Local offline Flask demo. From a fresh checkout on Linux, use CPython 3.14.4 with venv and pip, a POSIX shell and network access for package installation. Start at the repository root with no existing .venv. No keys, environment settings, database or migrations are required.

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
Open http://127.0.0.1:5000/ and select **The Clockwork Estuary**. Expect a three-chapter fantasy result. Stop with Ctrl+C. For a new shell, activate again with `. .venv/bin/activate`. Keep the development server local.

The only available title matches exactly ignoring case and surrounding whitespace. Blank searches show the start page. Other titles show a missing result. Supply a single printable q value of at most 200 characters. Invalid input returns 400, blocked sources 403, unexpected page structure 502 and upstream failures 503. The last two are exercised by mocks.

The server selects SOURCE in app.py. Only fixture is registered in scrapers/__init__.py. Set its enabled flag to False and restart to disable it. Unknown sources have no access. NovelPhoenix has no configured transport. The historical sreaper.py diagnostic exits disabled. Tests inject mock responses. There is no live catalog, saved library, chapter retrieval, EPUB or deployment support.

## License and scope
Project code is under [Apache License 2.0](LICENSE). The synthetic story in scrapers/__init__.py is original local test material. Its prose and the existing SVG artwork are excluded from the code grant. Verify asset provenance before redistribution. No external book, cover or provider rights are granted. See [source review](SOURCE_REVIEW.md).
