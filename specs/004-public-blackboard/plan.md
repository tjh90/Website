# Implementation Plan: Public Blackboard

**Branch**: `claude/speckit-public-blackboard-c714e0` (spec-kit feature id `004-public-blackboard`) |
**Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-public-blackboard/spec.md`

## Summary

Add a Blackboard page at `/blackboard`: one shared black board that anyone can view. People on the owner's
approved list sign in with Google and can add text, draw freehand in eight colours, and change or remove
any item.

Technical approach (details in [research.md](research.md)):

- **Board**: server-rendered SVG. Items are links for editors, so selecting works by mouse, touch, keyboard
  and without JavaScript.
- **Storage**: one SQLite file in a Docker volume, through the standard library.
- **Live updates**: htmx polls every 2 seconds and gets `204` when nothing has changed.
- **Drawing**: a small Java module compiled to JavaScript by TeaVM captures and previews strokes and sends
  them. Python validates and stores them. Proven in a spike under the real security policy.
- **Sign-in**: Google through Authlib, with a signed cookie limited to `/blackboard`.
- **Build**: Maven is a separate step. Docker refuses missing or out-of-date compiled files.

## Technical Context

**Language/Version**: Python 3.15; Java 25 (drawing module only); HTML/Jinja2, CSS, SVG

**Primary Dependencies**: FastAPI, Jinja2, Uvicorn, htmx 4.0.1 (existing). New runtime: `authlib`, `httpx`,
`itsdangerous`. New build-time: TeaVM 0.17.1, `org.jetbrains:annotations`, Maven Wrapper.

**Storage**: SQLite (standard library), one file at `WEBSITE_DATA_DIR`, named volume in production

**Testing**: pytest, FastAPI `TestClient`, pytest-playwright (Chromium and Firefox), axe-playwright-python

**Target Platform**: Linux container behind Caddy; current evergreen browsers, including phones

**Project Type**: Server-rendered web application, plus one client-side module

**Performance Goals**: changes seen within 3 s (SC-003); page opens within 2 s with 500 items (SC-004;
100 ms in the spike); no visible drawing lag (SC-002)

**Constraints**:
- CSP unchanged: no inline scripts or styles, no `unsafe-eval`.
- No cookies except after choosing "Sign in", and then only under `/blackboard`.
- Everything except the drawing gesture works by keyboard; text works without JavaScript.
- No JDK in any Docker stage.

**Scale/Scope**: 1 page, at most 500 items, about 20 simultaneous visitors, 1 Uvicorn process

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against version 1.1.0.

| Principle | Gate | Status |
|---|---|---|
| I. Modern Python toolchain | Python except the pointer-input module. New packages added with `uv add` and locked; all well supported. | ✅ Pass |
| II. Server-rendered UI | Pages, fragments and rules are server-side; htmx handles updates. The Java module captures, previews and submits pointer input only, has no `@JSBody`, and loads only on this page for editors. CSP unchanged. | ✅ Pass, using the pointer-input exception and its loader allowance |
| III. Type safety & style | Typed Python, Pydantic for forms and settings. Java builds with `-Xlint:all -Werror` (verified). | ✅ Pass |
| IV. Testing | Unit, integration and Playwright tests, with the compiled module run in Chromium and Firefox under the real CSP; axe in both themes. | ✅ Pass |
| V. Simplicity | SQLite is justified by FR-015. No broker, socket, cache or ORM. Domain code is separate from routes. | ✅ Pass |
| VI. Licence & attribution | Authlib, httpx and itsdangerous are BSD-3-Clause; TeaVM is Apache-2.0. TeaVM's runtime is inside the compiled file, so its licence is served beside it and it is credited. The cookie statement changes in the same change. | ✅ Pass |
| Deployment & gates | Maven runs before tests and the Docker build, with no JDK in Docker. Stale files fail the build. Dependabot gains Maven. | ✅ Pass |

**Loader justification** (principle II): TeaVM exports `main` without calling it, and the CSP forbids an inline
call. `start.js` is two lines and does nothing else.

**Post-design re-check (after Phase 1)**: still passes. The module also writes the result of a submission
to the status line and places the position marker. Both are part of previewing and submitting pointer input;
it makes no decisions about the board.

## Project Structure

### Documentation (this feature)

```text
specs/004-public-blackboard/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   ├── http.md          # Routes, statuses, fragments, cookie
│   ├── page-layout.md   # Page structure, ids and accessibility
│   └── pen-module.md    # What the Java module reads, writes and sends
└── tasks.md             # Phase 2 output (/speckit-tasks)
```

### Source Code (repository root)

```text
pen/                                # NEW: Maven project for the drawing module
├── pom.xml                         #   pinned JDK release, TeaVM and plugins; -Xlint:all -Werror
├── mvnw, mvnw.cmd, .mvn/wrapper/   #   Maven Wrapper
└── src/main/
    ├── java/website/pen/           #   Pen (entry point), stroke queue, missing JSO bindings
    └── static/                     #   start.js loader, TeaVM licence

src/website/
├── blackboard/                     # NEW package
│   ├── __init__.py
│   ├── board.py                    #   pure domain: items, colours, validation, wrapping, moving
│   ├── store.py                    #   SQLite: items, limit, version, clear
│   ├── auth.py                     #   Google client, session, approval, same-site check
│   ├── routes.py                   #   /blackboard routes and form models
│   └── admin.py                    #   `website-board clear` command
├── app.py                          # + session middleware, store, Google client, blackboard router
├── config.py                       # + data directory, approved editors, Google and session secrets
├── content.py                      # + BLACKBOARD page, cookie and board statements, TeaVM credit
├── static/
│   ├── css/site.css                # + board, palette, tools, hit areas, overlay
│   └── pen/                        # GENERATED by Maven, git-ignored
└── templates/
    ├── about.html                  # + what the Blackboard stores
    ├── blackboard.html             # NEW page
    └── blackboard/                 # NEW: _parts.html macros, _fragments.html

tests/
├── conftest.py                     # + temporary data directory, editor session helper, fake provider
├── unit/                           # + test_board, test_board_store, test_auth, config, content
├── integration/                    # + test_blackboard, test_sign_in, test_pen_files; about, headers,
│                                   #   navigation, static
└── e2e/                            # + test_blackboard, test_blackboard_drawing, accessibility

build/Dockerfile                    # + compiled-file check, /data owned by website
build/compose.yml                   # + board_data volume, new environment variables
build/.env.example                  # + new settings
.github/workflows/ci.yml            # + pen job; test and docker jobs use its output
.github/dependabot.yml              # + maven for /pen
.gitignore, .dockerignore           # + generated files, local data
pyproject.toml                      # + dependencies, website-board command
README.md                           # + page, Java build, sign-in setup, board commands, cookie wording
```

**Structure Decision**: Keep the single web project. The feature is large enough for its own
`website.blackboard` package, with pure domain code apart from storage and routes (principle V). The Java
project stays outside `src/` because it has its own toolchain.

## Complexity Tracking

No constitution violations to justify.
