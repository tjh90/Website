# Implementation Plan: Take a Photo for the Blackboard

**Branch**: `blackboard-direct-camera` (spec-kit feature id `006-mobile-camera`) | **Date**: 2026-12-22 |
**Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/006-mobile-camera/spec.md`

## Summary

On phones and tablets, editors can take a photo straight from the import page. They check it in the existing preview, and
cancel and take another if it isn't good enough.

Technical approach (details in [research.md](research.md)):

- **Camera**: a second file field with `capture="environment"`, shown by CSS on devices used mainly by touch.
- **Server**: accepts a photo from either field and refuses two. The conversion, preview and replacement do not change.
- **Static files**: browsers check for updates each time, so that a new page is not shown with old styles.

## Technical Context

**Language/Version**: Python 3.15; HTML/Jinja2, CSS

**Primary Dependencies**: FastAPI, Jinja2, htmx (all existing). None added.

**Storage**: none added

**Testing**: pytest, FastAPI `TestClient`, pytest-playwright (Chromium and Firefox, with phone emulation),
axe-playwright-python; real phones by hand

**Target Platform**: 64-bit Linux container on a Raspberry Pi, behind Caddy; Safari on iOS, Chrome and Firefox on Android, and
desktop browsers

**Project Type**: Server-rendered web application

**Performance Goals**: none beyond 005-blackboard-photo-import's

**Constraints**: works without JavaScript; the size limit covers both fields together

**Scale/Scope**: 1 page changed, no routes added

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against version 1.1.0.

| Principle | Gate | Status |
|---|---|---|
| I. Modern Python toolchain | No new packages | ✅ Pass |
| II. Server-rendered UI | Native file fields and CSS, with no new script | ✅ Pass |
| III. Type safety & style | Type hints, docstrings, Ruff and ty | ✅ Pass |
| IV. Testing | Route, Playwright and axe tests. Only the camera app needs checks by hand. | ✅ Pass |
| V. Simplicity | One more field on an existing form | ✅ Pass |
| VI. Licence & attribution | No third-party assets | ✅ Pass |
| Deployment & gates | Docker build and CI unchanged | ✅ Pass |

**Post-design re-check (after Phase 1)**: passes.

## Project Structure

### Documentation (this feature)

```text
specs/006-mobile-camera/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   ├── http.md          # Upload fields, refusal, caching
│   └── page-layout.md   # Import page
└── tasks.md             # Phase 2 output (/speckit-tasks)
```

There is no `data-model.md`, because no data is added or changed.

### Source Code (repository root)

```text
src/website/
├── app.py                          # static files are checked for updates
├── blackboard/import_routes.py     # two file fields, one refusal
├── static/css/site.css             # shows the camera field on phones and tablets
└── templates/blackboard/import.html

tests/
├── integration/                    # test_import, test_static
└── e2e/                            # test_import, test_accessibility
```

**Structure Decision**: Extend the existing import page and `website.blackboard` package.

## Risks

| Risk | Handling |
|---|---|
| A phone's browser ignores the request for the camera | Checked on real phones. "Choose a photo" always works. |
| The camera field is shown on the wrong devices | Harmless on a computer. On a phone, "Choose a photo" remains. |
| An iPhone sends HEIC anyway | Refused with the existing message. If it happens in practice, accept HEIC as a later change. |
| The phone discards the page while its camera is open | The page reloads empty and works. Nothing is lost but the picture. |

## Complexity Tracking

None.
