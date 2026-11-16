# Start here — ActionLoop AI

Extract the entire ZIP before running it. On Windows, install Python 3.13 and double-click `Start-ActionLoop.cmd`, or run `py -3.13 scripts/run_local.py` from this folder. The first dependency installation requires internet access.

Open `http://localhost:8080`, choose **Open workspace**, and use the generated `credentials.local.txt`. Start with `admin@actionloop.local`; use `approver@actionloop.local` for the separate approval handoff. Passwords are generated on your computer and are not included in the download. Keep the terminal open; Ctrl+C stops the server without erasing data.

Native mode runs the compiled React application and FastAPI with SQLite/local jobs; no OpenAI key or Node installation is required to run it. For the PostgreSQL/pgvector + Redis/Celery + Nginx stack, read the separately supplied Docker instructions in `README.md`. Docker was not executed in the build environment.

**Readiness:** 33 API/security/recovery tests, 13 connected browser-journey checks using an isolated HTTP test bridge, a TypeScript build, fresh migration/idempotence and source-file integrity checks passed. Native browser cookies/navigation, a clean Windows installation, live OpenAI calls and Docker require testing on the target machine. Read `docs/VALIDATION.md`.

**Scope:** this is a new integrated implementation using 30,505 newly generated source rows, not a verified in-place upgrade of the absent previous repository or an import of its missing original data. The 4,689 included comments are new fictional fixtures. Default AI is a bounded deterministic assistant; optional live AI and semantic retrieval are explicitly gated/limited. Not every enterprise requirement is complete. See `docs/SCOPE_AND_GAPS.md` and `docs/FEATURE_COVERAGE.md`.

Use only fictional data. No independent human labels, organizational results or financial savings have been fabricated. This is a local demonstration package, not production acceptance.
