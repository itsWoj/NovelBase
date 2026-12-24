# Phase 0 source review · 2026-12-23

**Local fixture** — The Clockwork Estuary, edition fixture/tide, created for this project. Local search, metadata, ordered catalog and local acquisition of the original three demo chapters only. Revision tide-v1. Bump the revision before changing fixture text. The three synthetic chapter strings are internal test inputs. No cover, external calls, exports or public delivery. Disable the fixture and restart to withdraw it.

## [Issue #1](https://github.com/itsWoj/NovelBase/issues/1) — Review the 1866 English edition of Alice’s Adventures in Wonderland
Decision pending. Keep every Wikisource capability disabled. On 2026-12-23 the owner requested local NovelPhoenix metadata lookup and same-host cover display. Provider permissions for further use remain unverified. No chapter or export access.

1. Identify the [Lewis Carroll edition](https://en.wikisource.org/wiki/Alice%27s_Adventures_in_Wonderland_%281866%29) on English Wikisource, Wikimedia Foundation. Proposed endpoint is https://en.wikisource.org/w/api.php. Record exact revision, publisher, contributors and contact before approval.
2. Verify [API policy](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines), terms, robots, request limits, attribution, edition and transcription rights, retention and intended territories including Jamaica. Exclude illustrations. Edition identification alone cannot establish eligibility.
3. Record dated evidence and a separate decision for search, metadata, catalog, fetch_text, store_text, export, deliver_public and cover. All are currently denied.
4. Require fixed hosts, bounded requests and allow/deny tests before integration. No text acquired.
5. Review quarterly and on policy changes or complaints. Disable on expiry.
6. On revocation disable immediately, stop pending work and serving, and review derived copies and backups before any reactivation.

## 2026-12-24 · Local EPUB scope

Only the project's original tide-v1 demo is enabled for local EPUB creation. The review did not establish NovelPhoenix permission to retrieve chapters, store text or export. Its [robots.txt](https://novelphoenix.com/robots.txt) includes a general search signal but disallows ChatGPT-User and GPTBot. Separate terms were not verified. No automated chapter or catalog test was run. Existing user-initiated metadata lookup is unchanged. Seek explicit provider permission or a licensed feed before extending it.
