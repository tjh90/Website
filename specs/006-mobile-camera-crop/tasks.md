---

description: "Task list for feature 006: Take and Crop Blackboard Photos"
---

# Tasks: Take and Crop Blackboard Photos

**Input**: Design documents from `specs/006-mobile-camera-crop/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Included. Constitution principle IV requires every feature to ship with tests. Within each story, write
the tests first and confirm they fail before implementing.

**Organization**: Tasks are grouped by user story:
- US1, P1: take the photo from the import page
- US2, P2: crop the photo on the page

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: The user story this task belongs to (US1 or US2)
- Paths are relative to the repository root. `PEN` means `blackboard-pen/src/main/java/website/blackboard/pen`.

**Applies to every task**:
- Follow constitution III: type hints everywhere (`Final` for module constants), Google-style docstrings on everything
  public, Ruff and ty clean. Java compiles without warnings and is formatted with
  `mvn -f blackboard-pen/pom.xml spotless:apply`.
- No `style` attributes, no `@JSBody`, no new hand-written JavaScript. `start.js` does not change.
- After changing anything in `blackboard-pen/`, run `mvn -f blackboard-pen/pom.xml package` before testing.
- Never log file names, photo contents or editors' addresses.
- **The owner's photos are private.** Never commit them, or anything derived from them.

---

## Phase 1: Setup

**Purpose**: The rule that later work relies on.

- [X] T001 Amend Principle II in `.specify/memory/constitution.md` to version 1.2.0, as approved by the owner on 2026-12-22 ([plan.md](plan.md#constitution-amendment)).

---

## Phase 2: Foundational (Blocking Prerequisites)

None. User Story 1 needs nothing beyond the existing import. What only cropping needs is at the start of Phase 4, so that
User Story 1 can be released first.

---

## Phase 3: User Story 1 - Take the photo from the import page (Priority: P1) 🎯 MVP

**Goal**: On a phone, "Take a photo" opens the camera, and the picture is imported like any other.

**Independent Test**: On an iPhone and an Android phone, take a photo from the page and import it. On a computer, see only
"Choose a photo".

### Tests for User Story 1

- [X] T002 [P] [US1] Extend `tests/integration/test_import.py`:
  - a photo sent as `camera`, with an empty `photo`, gives a preview; so does the reverse
  - both filled gives `422` and "Choose one photo, not two."; both empty still gives "Choose a photo to import."
  - refusals and access rules apply to `camera` as to `photo` (FR-004)
  - the page's `camera` field has `capture="environment"`, both fields have `accept="image/jpeg,image/png,image/webp"`, and neither is `required`
- [X] T003 [P] [US1] Extend `tests/e2e/test_import.py`:
  - use the new label "Choose a photo" in `_choose`
  - "Take a photo" is visible with Playwright's iPhone 15 and Pixel 7 settings (Chromium only) and hidden on desktop
  - a photo given to "Take a photo" can be imported, including one stored on its side

### Implementation for User Story 1

- [X] T004 [US1] In `src/website/blackboard/import_routes.py`, make `_read_upload` accept the file fields `camera` and `photo` (`max_files=2`), use whichever has a file, and refuse two, per [contracts/http.md](contracts/http.md). Keep the order of all existing checks. Depends on T002.
- [X] T005 [US1] In `src/website/templates/blackboard/import.html`, add the "Take a photo" field (`name="camera"`, `capture="environment"`), rename the existing label to "Choose a photo", and remove `required`. Describe both by the accepted formats and size. Keep the advice to crop first for now. Depends on T003.
- [X] T006 [US1] In `src/website/static/css/site.css`, hide the camera field and its label by default and show them under `@media (pointer: coarse)` ([R3](research.md#r3-showing-the-camera-button-only-on-phones-and-tablets)). Depends on T005.
- [ ] T007 [US1] **Owner, on real phones**: deploy this story and do steps 1 to 3 of "On real phones" in [quickstart.md](quickstart.md). Record the devices, browsers and results in [research.md](research.md) R1. If a camera does not open, or HEIC arrives, revisit R1 or R2 before Phase 4. Depends on T004 to T006. **So far: Firefox on a phone works once it has the Camera permission (R1), which the owner accepts. Chrome on Android and Safari on an iPhone not reported.**

**Checkpoint**: Editors can go from camera to board. This can be released alone.

---

## Phase 4: User Story 2 - Crop the photo on the page (Priority: P2)

**Goal**: The editor marks a rectangle on the photo, and only that part becomes the drawing.

**Independent Test**: Import a sample photo with a frame and wall around the board, crop to the board, and find nothing in the
preview from outside the crop.

### Shared pointer code (no change in behaviour)

- [X] T008 [US2] Create `PEN/Position.java`: a record of `x` and `y` from 0 to 1, with a method that finds where a `PointerEvent` is within an element, kept inside it. Make `Board.locate` in `PEN/Board.java` use it and scale to 1200 × 900.
- [X] T009 [US2] Create `PEN/Drag.java` from the gesture handling in `PEN/Pen.java`: start only for the primary pointer's main button on an accepted target; capture the pointer; report press, move and release; ignore other pointers; end on `pointercancel`, and when a move arrives with no button pressed (Firefox); allow its owner to stop it early, as the pen does at 500 points. Make `Pen` use it. Depends on T008.
- [X] T010 [US2] Create `PEN/Main.java`, which starts the pen and then sets `data-pen="ready"`. Move `main` there from `PEN/Pen.java` and set `mainClass` in `blackboard-pen/pom.xml`. Depends on T009.
- [X] T011 [US2] Build, then run `tests/e2e/test_blackboard_drawing.py` and `tests/integration/test_pen_files.py` **unedited**, in Chromium and Firefox. All must pass. Commit this separately. Depends on T010.

### Tests for User Story 2

- [X] T012 [P] [US2] Extend `tests/unit/test_photo.py`:
  - crop area rules, quoted from [data-model.md](data-model.md#crop-area): `left` and `top` default to 0, `right` and `bottom` to 100; all 0–100; "`right` at least `left` + 5", "`bottom` at least `top` + 5"; "Finite numbers only. Anything else is refused, not corrected"
  - only the chosen part remains, for each stored orientation (FR-008)
  - a small crop of a large JPEG is as sharp as cropping it at full size first
  - whole-photo defaults give exactly the same picture as no crop (SC-004)
- [X] T013 [P] [US2] Extend `tests/integration/test_import.py`:
  - cropping a photo with marks inside and outside gives only those inside (SC-003); missing crop fields use the whole photo
  - text, `nan`, `inf`, out-of-range, reversed and too-small areas give `422` and "That crop area can't be used. Choose the photo again.", with the board unchanged
  - the four sliders are in the page, with `min="0"`, `max="100"`, `step="0.5"` and the right defaults
- [X] T014 [P] [US2] Extend `tests/integration/test_headers.py`: `img-src` is exactly `'self' blob:`, on every page, and `script-src` is still only `'self'`.
- [X] T015 [P] [US2] Extend `tests/e2e/test_import.py`, marked for Firefox too:
  - a chosen photo appears upright with the whole area selected; choosing another resets the area and clears the other field
  - dragging each corner moves its two edges and sliders, and the opposite corner stays still; it stops 5% before that corner and at the photo's edge
  - moving a slider by keyboard moves the corners
  - the preview has only marks from inside the crop; an untouched crop gives the same items as before
  - resizing the window keeps photo and area; reloading leaves no crop without a photo
  - a file that cannot be shown gives the message in [contracts/page-layout.md](contracts/page-layout.md#behaviour) and can still be sent
  - drawing works after going from the import page to the board by links, and cropping after the reverse
  - without JavaScript, the whole photo is imported and the page advises cropping first

### Implementation for User Story 2

- [X] T016 [US2] In `src/website/blackboard/photo.py`, add the validated crop area (Pydantic) and an optional crop argument to `read_photo`. Crop after turning upright and before scaling. Request a JPEG reduction that leaves enough detail for the cropped part, whichever way the photo is stored. Skip all of this for the whole photo ([R7](research.md#r7-cropping-on-the-server)). Depends on T012.
- [X] T017 [US2] In `src/website/blackboard/import_routes.py`, read `left`, `top`, `right` and `bottom` (`max_fields=4`), refuse an invalid area, and pass a valid one through `_convert` to `read_photo`. Update tests that replace `_convert`. Depends on T013 and T016.
- [X] T018 [P] [US2] In `src/website/app.py`, change `img-src 'self'` to `img-src 'self' blob:`, with a comment saying why it applies to every page ([R4](research.md#r4-where-the-photo-is-while-it-is-being-cropped)). Depends on T014.
- [X] T019 [US2] In `src/website/templates/blackboard/import.html`, per [contracts/page-layout.md](contracts/page-layout.md): add the hidden `#crop` group with the photo, SVG shade and corners (positions as percentages, `aria-hidden`) and four labelled sliders; the message for a photo that cannot be shown; `autocomplete="off"` on the form; the module's script, as in `blackboard.html`. Update the instructions, showing "crop it first" only while cropping is unavailable, and keep asking for a square-on photo (FR-014). Depends on T005 and T015.
- [X] T020 [US2] In `src/website/static/css/site.css`: make the two choices look like buttons under `html[data-pen="ready"]`, keeping a visible focus outline; fit the photo to the screen with a margin for the corners; style the shade, corners (44 px targets, visible on light and dark) and sliders; `touch-action: none` on corners only. Depends on T006 and T019.
- [X] T021 [P] [US2] Create `PEN/ObjectUrls.java`: a `@JSClass(name = "URL")` binding for `createObjectURL` and `revokeObjectURL`. Depends on T011.
- [X] T022 [US2] Create `PEN/CropView.java`: finds the import page's parts each time they are needed, shows or hides the crop, reads and sets sliders, and places the shade and corners by SVG attributes. Depends on T019 and T021.
- [X] T023 [US2] Create `PEN/Crop.java` and start it from `PEN/Main.java`. Listen on the document for file choices, slider changes and corner `Drag`s. Show the photo and release its address once loaded or failed; clear the other file field; reset the area for each new photo; keep edges 5% apart; handle a choice cleared, a photo that cannot be shown, and one chosen before the module was ready. Depends on T011 and T022.
- [X] T024 [US2] Build, run T012 to T015 and the drawing tests in both browsers, and fix any failure. Depends on T016 to T023.

**Checkpoint**: Both stories work.

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T025 [P] Extend `tests/e2e/test_accessibility.py`: the import page with a photo being cropped, in both themes; a whole import by keyboard alone; 320 px width without sideways scrolling; corner targets of at least 44 px.
- [X] T026 [P] Update `README.md`: the Java module also handles cropping, and what is lost without it.
- [X] T027 [P] Check that `BLACKBOARD_STATEMENT` in `src/website/content.py` is still accurate (FR-015). Change it only if it is not.
- [ ] T028 Run every gate in `README.md`: lock file, Ruff format and lint, ty, the Maven build, all tests in Chromium, the `firefox` tests, and the Docker build. Fix any failure. **Remaining: the Docker build, which CI runs on a pull request. All else passes.**
- [X] T029 Work through "On a computer" in [quickstart.md](quickstart.md) in a browser, with generated photos.
- [ ] T030 **Owner, on real phones and the Raspberry Pi**: deploy, then follow the rest of "On real phones" and "On the Raspberry Pi" in [quickstart.md](quickstart.md). Record the timings in [research.md](research.md) R7.

---

## Dependencies & Execution Order

```text
T001 → US1 (T002–T006) → T007 real phones → US2 (T008–T024) → Phase 5
```

- **US1** stands alone.
- **US2** is independently testable with "Choose a photo", but changes the same page and route as US1, so it follows it.
- **T007 is a deliberate stop.** Only T008 to T011, which do not depend on how phones behave, should go ahead before it.
- Within US2, the server (T012, T013, T016, T017) and the shared pointer code (T008 to T011) are independent of each other.

## Parallel Opportunities

- **US1**: T002 and T003 together; then T004 alongside T005.
- **US2**: T012 to T015 together, and alongside T008 to T011. T016, T018 and T021 are in different files.
- **Phase 5**: T025 to T027 together.

```text
# Example: the tests for User Story 1
T002 tests/integration/test_import.py
T003 tests/e2e/test_import.py

# Example: the tests for User Story 2
T012 tests/unit/test_photo.py
T013 tests/integration/test_import.py
T014 tests/integration/test_headers.py
T015 tests/e2e/test_import.py
```

## Implementation Strategy

**MVP**: Phase 3. The camera opens from the page, and editors fill the frame with the board. Releasing it early also answers the
one question that tests cannot: how real phones behave.

**Then**: US2, starting with the pointer code as a change of its own, so that any effect on drawing is easy to spot. Commit after
each task or small group, using Conventional Commits.
