---

description: "Task list for feature 006: Take a Photo for the Blackboard"
---

# Tasks: Take a Photo for the Blackboard

**Input**: Design documents from `specs/006-mobile-camera/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [contracts/](contracts/),
[quickstart.md](quickstart.md)

**Tests**: Included. Constitution principle IV requires every feature to ship with tests. Write the tests first and
confirm they fail before implementing.

**Organization**: One user story, US1: take the photo from the import page.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: The user story this task belongs to
- Paths are relative to the repository root.

**Applies to every task**:
- Follow constitution III: type hints everywhere, Google-style docstrings on everything public, Ruff and ty clean.
- Never log file names, photo contents or editors' addresses.
- **The owner's photos are private.** Never commit them, or anything derived from them.

---

## Phase 1: Setup

None.

## Phase 2: Foundational (Blocking Prerequisites)

None. The story needs nothing beyond the existing import.

---

## Phase 3: User Story 1 - Take the photo from the import page (Priority: P1) 🎯 MVP

**Goal**: On a phone, "Take a photo" opens the camera, and the picture is imported like any other.

**Independent Test**: On an iPhone and an Android phone, take a photo from the page, cancel the preview, take another and
import it. On a computer, see only "Choose a photo".

### Tests for User Story 1

- [X] T001 [P] [US1] Extend `tests/integration/test_import.py`:
  - a photo sent as `camera`, with an empty `photo`, gives a preview; so does the reverse
  - both filled gives `422` and "Choose one photo, not two."; both empty still gives "Choose a photo to import."
  - refusals and access rules apply to `camera` as to `photo` (FR-004)
  - the page's `camera` field has `capture="environment"`, both fields have `accept="image/jpeg,image/png,image/webp"`, and neither is `required`
- [X] T002 [P] [US1] Extend `tests/e2e/test_import.py`:
  - use the new label "Choose a photo"
  - "Take a photo" is visible with Playwright's iPhone 15 and Pixel 7 settings (Chromium only), and in Firefox when the main pointer is fine but cannot hover; it is hidden on desktop, even with the previous version's styles
  - a photo given to "Take a photo" can be imported, including one stored on its side
- [X] T003 [P] [US1] In `tests/integration/test_static.py`, check that static files are sent with `Cache-Control: no-cache` (FR-008).

### Implementation for User Story 1

- [X] T004 [US1] In `src/website/blackboard/import_routes.py`, accept the file fields `camera` and `photo`, use whichever has a file, and refuse two, per [contracts/http.md](contracts/http.md). Keep the order of all existing checks. Depends on T001.
- [X] T005 [US1] In `src/website/templates/blackboard/import.html`, add the "Take a photo" field, rename the existing label to "Choose a photo", remove `required`, and advise filling the picture with the area wanted, per [contracts/page-layout.md](contracts/page-layout.md). Depends on T002.
- [X] T006 [US1] In `src/website/static/css/site.css`, show the camera field under `@media (pointer: coarse), (hover: none)` ([R3](research.md#r3-showing-the-camera-button-only-on-phones-and-tablets)). Depends on T005.
- [X] T007 [US1] In `src/website/app.py`, send static files with `Cache-Control: no-cache`. Depends on T003.

**Checkpoint**: Taking a photo works in the automated tests.

---

## Phase 4: Polish & Cross-Cutting Concerns

- [X] T008 Update the labels in `tests/e2e/test_accessibility.py`, and check the page with axe in both themes, by keyboard alone and at 320 px.
- [ ] T009 Run every gate in `README.md`: lock file, Ruff format and lint, ty, the Maven build, all tests in Chromium and Firefox, and the Docker build. **Remaining: the Docker build, which CI runs on a pull request.**
- [ ] T010 **Owner, on real phones**: deploy, then follow "On real phones" in [quickstart.md](quickstart.md). Record the results in [research.md](research.md#r1-opening-the-camera). **Done: the camera opens in Firefox on Android once it has the Camera permission.**

---

## Dependencies & Execution Order

- Tests (T001 to T003) come before the code that they check, and can be written in parallel.
- T004 to T006 are in order. T007 is independent of them.
- T008 follows the story, and T009 follows everything else. T010 needs a deployment.

## Implementation Strategy

The story is the whole feature, and is released in one go.
