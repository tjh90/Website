# Implementation Plan: Take and Crop Blackboard Photos

**Branch**: `claude/mobile-camera-photo-conversion-fbaf5e` (spec-kit feature id `006-mobile-camera-crop`) |
**Date**: 2026-12-22 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/006-mobile-camera-crop/spec.md`

## Summary

On phones, editors can take a photo straight from the import page. On every device they can crop a photo there before it is
converted.

Technical approach (details in [research.md](research.md)):

- **Camera**: a second file field with `capture="environment"`, shown by CSS where the main pointer is a finger.
- **Cropping**: the photo stays on the device while it is cropped. Four native sliders hold the area, and draggable corners
  over the photo set them.
- **Shared pointer code**: following a pointer and locating it within an element come out of the pen, and serve both
  drawing and cropping. Still one compiled module.
- **Server**: receives the photo and four percentages in one upload, checks them, and crops with Pillow before the
  existing conversion.

## Technical Context

**Language/Version**: Python 3.15; Java 25 compiled by TeaVM 0.17.1; HTML/Jinja2, CSS, SVG

**Primary Dependencies**: FastAPI, Jinja2, htmx, Pillow, TeaVM (all existing). None added.

**Storage**: none added

**Testing**: pytest, FastAPI `TestClient`, pytest-playwright (Chromium and Firefox, with phone emulation),
axe-playwright-python; real phones by hand

**Target Platform**: 64-bit Linux container on a Raspberry Pi, behind Caddy; Safari on iOS, Chrome and Firefox on Android, and
desktop browsers

**Project Type**: Server-rendered web application

**Performance Goals**: cropping adds at most 1 s to an import (SC-005; nothing measurable on a PC)

**Constraints**:
- Scripts stay limited to the site's own files, with no inline styles.
- No photo is on the server except while it is being converted.
- Drawing on the board must not change.

**Scale/Scope**: 1 page changed, no routes added, about 3 new Java classes for cropping and 3 for shared or starting code

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against version 1.1.0, then against 1.2.0 with the amendment below.

| Principle | Gate | Status |
|---|---|---|
| I. Modern Python toolchain | No new packages. Cropping uses Pillow. | ✅ Pass |
| II. Server-rendered UI | Cropping itself happens in Python, and sliders are native HTML. Works without JavaScript, with the whole photo. No `@JSBody`; the loader is unchanged. **But the module must show a chosen file, which the pointer-input exception does not cover.** | ✅ Pass, with the amendment below |
| III. Type safety & style | Crop area is a validated Pydantic type. Java compiles with warnings as errors. | ✅ Pass |
| IV. Testing | Unit, route, Playwright and axe tests; the module runs under the real policy in both browsers. Only the camera app needs checks by hand. | ✅ Pass |
| V. Simplicity | No waiting photos, timers, routes or second module. | ✅ Pass |
| VI. Licence & attribution | No new third-party assets, except perhaps a Font Awesome icon, already credited. The About statement stays true. | ✅ Pass |
| Deployment & gates | Docker build and CI unchanged. | ✅ Pass |

**Post-design re-check (after Phase 1)**: passes. The owner approved the amendment on 2026-12-22.

### Constitution amendment

Version 1.1.0 to 1.2.0 (minor: expanded guidance). In Principle II, the pointer-input exception's first rule becomes:

> MUST only capture pointer input, preview it and submit the result. **Where the input is made on a file that the visitor has
> chosen, it MAY also show that file on the page, from the device.** Validation, storage and all other business logic MUST stay in
> Python on the server.

Approved by the owner and made on 2026-12-22, before any code relied on it. The alternative was to upload first and crop on a
second page ([R4](research.md#r4-where-the-photo-is-while-it-is-being-cropped)).

## Project Structure

### Documentation (this feature)

```text
specs/006-mobile-camera-crop/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   ├── http.md          # Upload fields, refusals, security policy
│   └── page-layout.md   # Import page and its behaviour
└── tasks.md             # Phase 2 output (/speckit-tasks)
```

### Source Code (repository root)

```text
blackboard-pen/
├── pom.xml                         # main class becomes Main
└── src/main/java/website/blackboard/pen/
    ├── Main.java                   # NEW: starts drawing and cropping
    ├── Drag.java                   # NEW, from Pen: follows one pointer from press to release
    ├── Position.java               # NEW, from Board: where a pointer is within an element
    ├── Pen.java                    # uses Drag; otherwise as before
    ├── Board.java                  # uses Position
    ├── Crop.java                   # NEW: corners and sliders
    ├── CropView.java               # NEW: the parts of the import page that Crop uses
    └── ObjectUrls.java             # NEW: binding to show a file from the device

src/website/
├── app.py                          # img-src gains blob:
├── blackboard/photo.py             # + crop area; read_photo crops
├── blackboard/import_routes.py     # + two file fields, crop fields, two refusals
├── static/css/site.css             # + choice buttons, crop
└── templates/blackboard/import.html

tests/
├── unit/test_photo.py              # + crop area rules, orientation, detail, whole photo unchanged
├── integration/                    # + test_import, test_headers; test_pen_files
└── e2e/                            # + test_import, test_accessibility; test_blackboard_drawing must pass unedited

.specify/memory/constitution.md     # 1.2.0
README.md                           # the module now also crops
```

**Structure Decision**: Extend the existing Java module and `website.blackboard` package. The `blackboard-pen` name stays, although
it now also crops, because renaming would touch the Docker build, CI and Dependabot for no benefit to visitors.

## Order of work

1. Constitution amendment (done).
2. Camera button and two-field upload, then try it on real phones. This is User Story 1, and can be released alone.
3. Share the pointer code with no change in behaviour, proved by the existing drawing tests.
4. Cropping on the server, then on the page. This is User Story 2.

## Risks

| Risk | Handling |
|---|---|
| A phone's browser ignores the request for the camera | Tried on real phones at step 2, before anything depends on it. "Choose a photo" always works. |
| Sharing the pointer code breaks drawing | A separate step, with the existing drawing tests unedited in both browsers |
| An iPhone sends HEIC anyway | Refused with the existing message. If it happens in practice, accept HEIC as a later change. |
| Corners at the screen's edge trigger the phone's back gesture | Margin around the photo; the sliders are an alternative; checked by hand |
| The phone discards the page while its camera is open | The page reloads empty and works. Nothing is lost but the picture. |

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| The Java module shows a file chosen by the visitor (Principle II) | An area cannot be marked on a photo that is not visible, and showing it from the device keeps it off the server until it is needed | Uploading first needs no exception, but the server must then hold photos while people crop, with timers and a second wait. That goes against the owner's choice not to keep photos for re-cropping. |
