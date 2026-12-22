---

description: "Task list for feature 005: Blackboard Photo Import"
---

# Tasks: Blackboard Photo Import

**Input**: Design documents from `specs/005-blackboard-photo-import/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Included. Constitution principle IV requires every feature to ship with tests. Within each story, write
the tests first and confirm they fail before implementing.

**Organization**: Tasks are grouped by user story:
- US1, P1: put a physical blackboard on the website
- US2, P2: get a faithful, clean copy
- US3, P3: put writing on paper on the website
- US4, P3: understand why a photo was refused

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: The user story this task belongs to (US1 to US4)
- Paths are relative to the repository root

**Applies to every task**:
- Follow constitution III: type hints everywhere (`Final` for module constants), Google-style docstrings on everything
  public, Ruff and ty clean. Any `Any` or ignore for OpenCV's types carries a reason.
- The Content Security Policy does not change: no inline scripts, no `style` attributes. No new hand-written JavaScript,
  and no change to `blackboard-pen/`.
- Render HTML with `website.templating.render()` and send `Cache-Control: no-store`, as in
  `src/website/blackboard/routes.py`.
- Never log file names, photo contents or editors' addresses.
- **The owner's photos are private.** Never commit them, or anything derived from them.
- Tracing constants named below are starting points from the spike. Tune them against the tests.

---

## Phase 1: Setup

**Purpose**: Dependencies, proved to load where the site runs.

- [X] T001 Run `uv add opencv-contrib-python-headless pillow numpy` to update `pyproject.toml` and `uv.lock` (add `--system-certs` if uv reports `UnknownIssuer`). Confirm that `uv lock --check` passes and that `uv.lock` lists `aarch64` wheels for all three.
- [X] T002 In the `docker` job of `.github/workflows/ci.yml`, add `load: true` and a tag to the build step, then a step that runs `python -c "import cv2; cv2.ximgproc.thinning"` in the built image. If a system library is missing, add only that library to the `website-run` stage of `build/Dockerfile`. Depends on T001.
- [X] T003 [P] Add Font Awesome's `image.svg` to `src/website/templates/icons/`, in the same form as `trash.svg`, and `IMAGE = "image.svg"` to `Icon` in `src/website/content.py`. Extend any list of icons in `tests/unit/test_content.py`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Items with a thickness, replacing the board, reading photos safely, and photos to test with.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

### Tests

- [X] T004 [P] Extend `tests/unit/test_board.py`: `new_stroke()` gives thickness 6; an `Item` accepts thickness 1 and 40; `MAX_ITEMS` is 2,000.
- [X] T005 [P] Extend `tests/unit/test_board_store.py`:
  - a database made with the old two-table schema and holding strokes opens with every stroke intact at thickness 6, and opening it again changes nothing
  - thickness survives storing and reading
  - `replace()` leaves exactly the new items in the given order, adds exactly 1 to the version, and does not reuse ids
  - `replace()` with an item that cannot be stored, or with more than 2,000 items, raises and leaves items and version unchanged
  - filling the board to the limit stays quick (use `replace()` instead of 2,000 calls to `add()`)
- [X] T006 [P] Create `tests/photo_samples.py`, which generates photos in memory from a fixed seed and returns the picture with a mask of the true marks and the expected palette colour of each word ([research.md R14](research.md#r14-sample-photos)). Draw words in `src/website/static/fonts/rock-salt-latin-400-normal.woff2` with Pillow and warp them slightly.
  - Blackboard: dark grey, chalk grain, glare on one side, wiped smears, coloured specks; thin white words and a thick light-blue one.
  - Paper: off-white, texture, stains, soft diagonal shadow, optional ruled lines, optional dark sliver along one edge; uneven ink in black, blue and red.
  - Include "!" or ":" for dots, as the font has only capitals. Provide helpers to encode as JPEG, PNG and WebP, and to set an orientation tag. Keep each under 2 seconds to generate and cache them per test session.
- [X] T007 [P] Create `tests/unit/test_photo.py`: JPEG, PNG and WebP are read; each of the eight orientations gives the same upright picture; transparency becomes white; a TIFF, a GIF, text named `.jpg`, a truncated JPEG and an empty file raise the right refusal; a small PNG that declares more than 50 million pixels is refused without being decoded (assert that the loader is not called).

### Implementation

- [X] T008 In `src/website/blackboard/board.py`, add `PEN_THICKNESS = 6` and `MAX_THICKNESS = 40`, set `MAX_ITEMS = 2000`, and add `thickness: int = PEN_THICKNESS` to `Item` ("Board units, 1–40"). `AddStrokeForm` does not gain a thickness. Depends on T004.
- [X] T009 In `src/website/blackboard/store.py`: on opening, in one immediate transaction, add `thickness INTEGER NOT NULL DEFAULT 6` to `stroke` if missing; name columns in every query instead of `SELECT *`; store and read thickness; add `replace(items)`, which deletes everything and inserts the new items through `_change()`, and raises for more than `MAX_ITEMS`. Depends on T005 and T008.
- [X] T010 Show thickness without changing how existing drawings look ([research.md R6](research.md#r6-thickness-on-the-page-without-inline-styles)). Depends on T008.
  - `src/website/templates/blackboard/_items.html`: `stroke-width` on the `<g>` only when it is not 6.
  - `src/website/static/css/site.css`: remove `stroke-width` from the `polyline` rule and the `--pen-width` variable; put `stroke-width: 6` on `.board-layer` and `stroke-width: 40` on `.board .hit`.
  - `tests/e2e/test_blackboard.py`: computed widths are 6 for a hand-drawn item, 13 for one of thickness 13, and 40 for both hit areas; also marked `firefox`.
- [X] T011 [P] Create `src/website/blackboard/photo.py`: `read_photo(data: bytes)` returns an RGB array, or raises `PhotoError` with a kind (`TOO_LARGE`, `UNSUPPORTED`, `DAMAGED`). Use Pillow with `formats=("JPEG", "PNG", "WEBP")`; check "50 million" pixels from the header before decoding; use `draft()` for large JPEGs; apply orientation; flatten transparency onto white; scale to fit 2400 × 1800 (twice the board) without stretching. No web imports. Depends on T001 and T007.

**Checkpoint**: Existing tests pass, an old board opens unchanged, and photos can be read.

---

## Phase 3: User Story 1 - Put a physical blackboard on the website (Priority: P1) 🎯 MVP

**Goal**: An editor uploads a blackboard photo, checks a preview and replaces the board with it.

**Independent Test**: With drawings on the board, import a generated blackboard photo, check the preview, replace the
board, and see in a second browser only the imported, readable drawing.

### Tests for User Story 1

- [X] T012 [P] [US1] Create `tests/unit/test_tracing.py` with a helper that draws the resulting items as a mask and compares it with the true marks, allowing a few units of tolerance. For the generated blackboard: at least 90% of the true marks are covered; the thick word is covered in full, not broken up; every point is on the board; every item has 1–500 points; a line needing more than 500 points becomes several items sharing end points; a dot becomes an item; a blank photo gives no items; the same photo always gives the same items.
- [X] T013 [P] [US1] Create `tests/unit/test_previews.py`: tokens are unguessable and unique; only the same email address can get, take or discard a preview; a newer one replaces that editor's older one; taking it twice returns nothing the second time; a preview put back can be taken again; it is gone after 1 hour (inject the clock or timer).
- [X] T014 [P] [US1] Create `tests/integration/test_import.py` for [contracts/http.md](contracts/http.md): the full flow by plain form posts and redirects; the board is unchanged until "replace"; it holds exactly the previewed items afterwards; cancel leaves it unchanged; every `POST` from another site gives `403`, and from a visitor, an expired session or a withdrawn editor gives `401`, with the board unchanged; the pages redirect visitors to `/blackboard`; someone else's, used and unknown tokens all give the same response; a missing `Content-Length` gives `411`; an oversized or unauthorised upload is refused without its body being read (use an ASGI `receive` that fails if called); a failure in `BoardStore.replace` gives `500`, an unchanged board and a preview that can be used again; the upload's temporary file is closed after success and after every kind of failure (FR-006); `Cache-Control: no-store` throughout.
- [X] T015 [P] [US1] Create `tests/e2e/test_import.py`: choose a file, see the progress bar while the server is held up, reach the preview, replace, and see a second browser's board change without a reload and without ever showing a mixture; cancel; erase one imported stroke; draw afterwards; the whole flow with JavaScript off. Mark the main flow `firefox`.

### Implementation for User Story 1

- [X] T016 [US1] Create `src/website/blackboard/tracing.py`: `trace(picture) -> tuple[Item, ...]`, pure and without web or storage imports, following [research.md R4](research.md#r4-conversion-pipeline). For this story, light marks on dark, every item white and of pen thickness. Depends on T008, T011 and T012.
  - Background: blur (sigma 2), shrink to 1/8, median over 61 pixels (about 240 board units), enlarge.
  - Contrast: brightness minus background, computed in floating point. Thresholds 1.0 and 0.6 × Otsu, keeping weak areas joined to strong ones; close with a 5-pixel ellipse; smooth (sigma 1.5).
  - Drop areas under 60 pixels. Thin with `cv2.ximgproc.thinning`.
  - Trace centre lines between ends and junctions; drop spurs shorter than about 1.3 × half the local thickness; join the straightest pairs within 6 pixels of a junction.
  - Smooth, simplify with `approxPolyDP` (0.6 board units), round to whole units; align to the top left; split paths of more than 500 points at a shared point.
  - Order longest first ([R7](research.md#r7-erasing-among-many-small-strokes)). Raise `TracingError` with a kind: `NOTHING_FOUND`, or `TOO_DETAILED` above `MAX_ITEMS`. Stop early if there are far more segments than that.
- [X] T017 [P] [US1] Create `src/website/blackboard/previews.py`: `Previews`, held in memory and safe between threads, with `add`, `get`, `take`, `put_back` and `discard`, one preview per email address, tokens from `secrets.token_urlsafe`, and removal after "1 hour" by a timer. Depends on T013.
- [X] T018 [US1] Create `src/website/blackboard/import_routes.py` with the five routes in [contracts/http.md](contracts/http.md), and register it and `Previews` in `src/website/app.py`. Depends on T009, T016 and T017.
  - Share `_uncached`, `_sign_in_message` and `_store` with `routes.py` by making them public there, not by copying.
  - The upload route takes only the `Request`: check site, editor and `Content-Length` ("20 MB plus 64 KB"), then read the form, then check the file is at most "20 MB (20,000,000 bytes)". Always close the form.
  - Read and trace in a worker thread, limited to one at a time.
  - Refusals may use one general message until US4.
- [X] T019 [US1] Add the `imported` notice, "Your photo is on the board.", to `_NOTICES` in `src/website/blackboard/routes.py`, with a test in `tests/integration/test_blackboard.py`. Depends on T018.
- [X] T020 [US1] Create `src/website/templates/blackboard/import.html` following [contracts/page-layout.md](contracts/page-layout.md): instructions, status, file field, "Preview" button, progress bar and link back. `enctype="multipart/form-data"` on the form; `hx-disable` for the button; an htmx timeout of 5 minutes instead of 60 seconds, confirmed by a test on the rendered setting. Depends on T018.
- [X] T021 [US1] Create `src/website/templates/blackboard/preview.html`: warning, status, "Replace board" and "Cancel" as two forms above the preview, and the drawing as one labelled image with unique ids and no erase links. Depends on T010 and T018.
- [X] T022 [US1] Add "Import a photo" to the toolbar in `src/website/templates/blackboard/_parts.html`: a link for editors and a disabled button of the same size for visitors. Extend the toolbar tests in `tests/e2e/test_blackboard.py`, including that its size is the same for both. Depends on T003 and T018.
- [X] T023 [US1] Style both pages and the new control in `src/website/static/css/site.css`: progress shown only while the form has `htmx-request`, with its space reserved; usable at 320 px; both themes. Depends on T020, T021 and T022.

**Checkpoint**: A blackboard photo can be put on the website safely, in white. Try it by hand with the owner's own blackboard
photo.

---

## Phase 4: User Story 2 - Get a faithful, clean copy (Priority: P2)

**Goal**: Matching colours and thicknesses, without smudges and with few specks.

**Independent Test**: Import generated photos with smears, glare, specks, two colours and two thicknesses, and compare
them with the known marks.

### Tests for User Story 2

- [X] T024 [P] [US2] Extend `tests/unit/test_tracing.py`: at least 95% of items have the right colour (SC-002); the thick word's items are thicker than the thin words' in about the right proportion, and all are 1–40; no item lies on a smear or in glare away from writing; specks are at most 10% of items (SC-003); the dot of "!" is kept; wide and tall photos both start at the top left, unstretched, and leave the rest empty; marks along the photo's edge are dropped, while writing that merely touches the edge is kept.

### Implementation for User Story 2

- [X] T025 [US2] In `src/website/blackboard/tracing.py`, set each item's colour from the median colour along its path: white below a small colourfulness limit (0.2 in the spike), otherwise the nearest palette hue ([R5](research.md#r5-colours)). Depends on T016 and T024.
- [X] T026 [US2] In `src/website/blackboard/tracing.py`, set each item's thickness to twice the median of the distance transform along its path, in board units, limited to "1–40". Depends on T025.
- [X] T027 [US2] In `src/website/blackboard/tracing.py`, filter noise: keep a small mark (under 4 pen widths across) only if it is within 8 pen widths of a large one and has the same palette colour; drop long marks that run along the photo's edge (new, not tried in the spike). Depends on T025.

**Checkpoint**: Compare by hand with the owner's blackboard photo: right colours, thick lettering kept thick, dots of "i"s kept, few
specks and no smudge lines.

---

## Phase 5: User Story 3 - Put writing on paper on the website (Priority: P3)

**Goal**: Pen on paper is recognised automatically and becomes light writing on the black board.

**Independent Test**: Import a generated paper photo with a shadow and three inks, without saying that it is paper.

### Tests for User Story 3

- [X] T028 [P] [US3] Extend `tests/unit/test_tracing.py` with generated paper, plain and ruled: recognised as paper, and blackboards still as blackboards, including one with strong glare; at least 90% of true marks covered, including faint ink; black becomes white, and blue and red keep their hue; the shadow, stains and dark edge sliver give no items; thick dark lines are solid, not outlines (guards against the overflow in R4).
- [X] T029 [P] [US3] Extend `tests/e2e/test_import.py`: a paper photo gives light strokes on a black board, in the preview and after replacing.

### Implementation for User Story 3

- [X] T030 [US3] In `src/website/blackboard/tracing.py`, detect the polarity: compare the number of strongly lighter and strongly darker pixels; if neither is 3 times the other, use the background's brightness. Depends on T027 and T028.
- [X] T031 [US3] In `src/website/blackboard/tracing.py`, add the paper settings as a second named set of constants: contrast as the fraction of the background's light absorbed, thresholds 0.8 and 0.5 × Otsu, and colours divided by the background before matching. The blackboard's settings and results must not change. Depends on T030.

**Checkpoint**: Try by hand with the owner's paper photo: every line readable and no line at the left edge.

---

## Phase 6: User Story 4 - Understand why a photo was refused (Priority: P3)

**Goal**: Every refusal says what is wrong and what to try.

**Independent Test**: Upload each kind of bad file and check the message and that the board is unchanged.

### Tests for User Story 4

- [X] T032 [P] [US4] Extend `tests/integration/test_import.py` with one case for each row of the table in [contracts/http.md](contracts/http.md#uploading), checking status and exact message, no "Replace board", and an unchanged board. Include no file chosen, a blank photo, and too much detail (patch the limit rather than generating a huge photo).
- [X] T033 [P] [US4] Extend `tests/e2e/test_import.py`: a refusal appears on the upload page in a `role="alert"`, and another photo can be uploaded straight away.

### Implementation for User Story 4

- [X] T034 [US4] In `src/website/blackboard/import_routes.py`, map each kind of `PhotoError` and `TracingError` to its status and message, and add the `preview-gone` notice. Depends on T032.

**Checkpoint**: All four stories work.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T035 [P] Extend `tests/e2e/test_accessibility.py` with the upload page, a refusal and the preview page, in both themes, and check keyboard use and 320 px width.
- [X] T036 [P] Check `tests/e2e/test_blackboard_scale.py` at the new limit (it uses `MAX_ITEMS`). Fill the board with one `replace()`, and update its docstring to cite SC-007 of this feature.
- [X] T037 [P] Update `BLACKBOARD_STATEMENT` in `src/website/content.py`: photos are used only to make the drawing, are not kept and are not sent to anyone. Extend `tests/integration/test_about.py`.
- [X] T038 [P] Mention importing photos in `README.md`, in the page table only. No upgrade or backup notes.
- [ ] T039 Run every gate in `README.md`: lock file, Ruff format and lint, ty, all tests in Chromium, the `firefox` tests, and the Docker build. Fix any failure. **Remaining: the Docker build, which CI runs on the pull request. All else passes.**
- [X] T040 Work through the scenarios in [quickstart.md](quickstart.md) in a browser, with generated photos and the owner's private ones.
- [ ] T041 **Owner, on the Raspberry Pi 4**: deploy, then follow "On the Raspberry Pi" and "Behind Caddy" in [quickstart.md](quickstart.md). If a preview takes more than 5 seconds, lower the working resolution in `src/website/blackboard/photo.py` from 2 to 1.5 times the board and repeat T039. Record the timings in [research.md](research.md) R10.

---

## Dependencies & Execution Order

```text
Phase 1 Setup → Phase 2 Foundational → US1 → US2 → US3
                                          └──→ US4
                                       all → Phase 7
```

- **US1** needs only the foundation.
- **US2** builds on US1's tracing. **US3** follows US2, because it uses the same colour and noise steps.
- **US4** needs only US1, and can be done alongside US2 or US3, as it touches different source files.
- T041 needs a deployed build. An early trial on the Pi after Phase 3 would show sooner whether speed is a problem.

## Parallel Opportunities

- **Phase 2**: T004 to T007 together (four test files); then T011 alongside T008 to T010.
- **US1**: T012 to T015 together; T017 alongside T016.
- **US2 and US4**: T025 to T027 alongside T032 to T034.
- **US3**: T028 and T029 together.
- **Phase 7**: T035 to T038 together.

```text
# Example: the tests for User Story 1
T012 tests/unit/test_tracing.py
T013 tests/unit/test_previews.py
T014 tests/integration/test_import.py
T015 tests/e2e/test_import.py
```

## Implementation Strategy

**MVP**: Phases 1 to 3. Editors can import a blackboard photo in white, with the preview and every safety check in place.

**Then**: US2 for fidelity, US3 for paper, US4 for clearer refusals. Each leaves the site working, so it can be released
or stopped at any checkpoint. Commit after each task or small group, using Conventional Commits.
