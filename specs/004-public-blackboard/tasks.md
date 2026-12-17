---

description: "Task list for feature 004: Public Blackboard"
---

# Tasks: Public Blackboard

**Input**: Design documents from `specs/004-public-blackboard/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Included. Constitution principle IV requires every feature to ship with tests. Within each
story, write the tests first and confirm they fail before implementing.

**Organization**: Tasks are grouped by user story, in spec order:
- US1, P1: type a message on the shared board
- US2, P1: sign in to edit
- US3, P2: draw freehand
- US4, P3: choose colours
- US5, P4: change or remove any item

Phases 1 to 8 record the first version. Phase 9 then removed typed text and changing items, so [spec.md](spec.md)
no longer matches the earlier phases where they mention them.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: The user story this task belongs to (US1 to US5)
- Paths are relative to the repository root

**Applies to every task**:
- Follow constitution III: type hints everywhere (`Final` for module constants), Google-style docstrings
  on everything public, Ruff and ty clean.
- The Content Security Policy in `src/website/app.py` does not change: no inline scripts, no `style`
  attributes. htmx attributes use JSON values only (no `js:` prefixes, no `[...]` trigger filters).
- The only hand-written JavaScript is the two-line loader in T032. JavaScript in Playwright `evaluate()`
  calls is fine.
- Render HTML with `website.templating.render()` so `Vary: HX-Request` is set.
- Never log, commit or print secrets or approved addresses. Tests use made-up `example.com` addresses.

---

## Phase 1: Setup

**Purpose**: Dependencies, settings and ignored files.

- [X] T001 Run `uv add authlib httpx itsdangerous` to update `pyproject.toml` and `uv.lock` (add `--system-certs` if uv reports `UnknownIssuer`). Confirm `uv lock --check` passes.
- [X] T002 [P] Add `data/` and `src/website/static/blackboard-pen/` to `.gitignore`, and `data` and `blackboard-pen/target` to `.dockerignore`. Leave `blackboard-pen/` and `src/website/static/blackboard-pen/` in the Docker context.
- [X] T003 [P] Add tests to `tests/unit/test_config.py` for the settings in [data-model.md](data-model.md#settings-additions-website_-prefix): `WEBSITE_DATA_DIR` defaults to `data`; `WEBSITE_BLACKBOARD_EDITORS=" A@Example.com, ,b@example.com "` becomes `{"a@example.com", "b@example.com"}`; a session secret shorter than 32 characters is refused; setting only some of client ID, client secret and session secret raises an error naming the missing variables; with none set `sign_in_enabled` is false; `repr(settings)` contains neither secret.
- [X] T004 Implement those settings in `src/website/config.py`: `data_dir: Path`, `blackboard_editors: frozenset[str]` (use `NoDecode` with a validator that splits on commas, since pydantic-settings otherwise expects JSON), `google_client_id: str | None`, `google_client_secret: SecretStr | None`, `session_secret: SecretStr | None`, a model validator for the all-or-none rule, and a `sign_in_enabled` property. Depends on T003.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Domain rules, storage, editor checks and an empty, viewable board.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T005 [P] Create `tests/unit/test_board.py` for text rules in [data-model.md](data-model.md#validation): `\r\n` becomes `\n`; control characters other than `\n`, trailing spaces, and leading and trailing blank lines are removed; "1–200 characters and at most 18 wrapped lines, otherwise refused"; wrapping at 40 columns on word boundaries, splitting longer words, with wide characters counting as 2; a position on the board is shifted so the box fits 1200 × 900; a position off the board or not a whole number is refused; an unknown colour is refused; every refusal carries a message for people.
- [X] T006 [P] Create `tests/unit/test_board_store.py` using `tmp_path`: adding returns increasing ids; items read back in `id` order; every change adds 1 to the version; adding a 501st item removes the lowest id; updating or removing a missing item reports it and leaves the version alone; clearing empties the board and ids are not reused; a new store on the same file sees the same items (FR-015); 10 threads adding 20 items each leave 200 items and a version of 200.
- [X] T007 [P] Create `tests/unit/test_auth.py`: an editor needs a listed address and a sign-in no more than 7 days old; removing the address or passing 7 days (use an injected clock) makes them a visitor; malformed session data counts as signed out. Same-site check: `Sec-Fetch-Site: same-origin` passes; `cross-site`, `same-site` and `none` are refused; without that header, `Origin` must match the request's own origin; with neither header, refuse.
- [X] T008 Create `src/website/blackboard/__init__.py` and `src/website/blackboard/board.py` (pure domain, no web or storage imports): the constants in [data-model.md](data-model.md#board-geometry), `Colour` enum, frozen `Item`, `BoardError(message)`, `clean_text`, `wrap_text`, `parse_position`, `parse_colour` (blank means white), text box and label. Depends on T005.
- [X] T009 Create `src/website/blackboard/store.py`: `BoardStore(path)` using `sqlite3` as in [data-model.md](data-model.md#storage-sqlite-boardsqlite3-in-the-data-directory) and research R5: creates the directory and tables, WAL mode, 5-second busy timeout, one connection per operation (closed afterwards), each change in one immediate transaction with the version. Methods `read`, `get`, `add`, `update`, `remove`, `clear`. Depends on T006 and T008.
- [X] T010 Create `src/website/blackboard/auth.py`: `current_editor(request) -> str | None` (always `None` when sign-in is not configured) and the `require_same_site` dependency (403). Depends on T004 and T007.
- [X] T011 In `src/website/app.py`, create the `BoardStore` on `app.state`; when `sign_in_enabled`, add `SessionMiddleware` with the session secret, `session_cookie="blackboard"`, `path="/blackboard"`, `max_age=604800`, `same_site="lax"`, `https_only=True`; include the blackboard router. Depends on T009 and T010.
- [X] T012 [P] In `src/website/content.py`, add `BLACKBOARD = Page(name="blackboard", path="/blackboard", title="Blackboard", nav_label="Blackboard")` between `ANASCRAMBLE` and `ABOUT` in `PAGES`. Update the expected pages and tab titles in `tests/unit/test_content.py`.
- [X] T013 In `tests/conftest.py`, give the `settings` and `live_server` fixtures a temporary data directory, and configure test sign-in values with one approved address. Add fixtures `editor_client` (a `TestClient` with `base_url="https://testserver"`, because the cookie is `Secure`, that also sends `Sec-Fetch-Site: same-origin`) and `editor_page` (a Playwright page), both signed in by a cookie made with `itsdangerous.TimestampSigner` and the test secret, in the format `SessionMiddleware` reads. Add a fixture that clears the live server's board before each test using it. The app gets no test-only sign-in route. Depends on T011.
- [X] T014 Create `src/website/blackboard/routes.py` with `GET`/`HEAD /blackboard`, plus `src/website/templates/blackboard.html`, `blackboard/_parts.html` and `blackboard/_fragments.html`: `#board-status` and `#board` with a `board_items` macro that renders the whole `<svg id="board-items">` as in [contracts/page-layout.md](contracts/page-layout.md#board-layers), text items included, each in a `<g id="item-{id}">`. Responses have `Cache-Control: no-store`. Depends on T011 and T012.
- [X] T015 Add to `src/website/static/css/site.css`: `#board` black in both themes, 4:3, full content width, layers stacked; board text in a system monospace font, 36 units; the eight palette colours from [research.md R11](research.md#r11-palette) as classes named after each colour. Depends on T014.
- [X] T016 Create `tests/integration/test_blackboard.py`: the page returns 200 with the right `<h1>`; stored text items appear at their positions with one `<tspan>` per line; visitors get no forms or tools; no `Set-Cookie`; no `style` attributes. Add `/blackboard` to the paths in `tests/integration/test_headers.py`. Depends on T013 and T014.

**Checkpoint**: Anyone can view the board from the drawer. Nobody can change it.

---

## Phase 3: User Story 1 - Type a message on the shared board (Priority: P1) 🎯 MVP (with US2)

**Goal**: A signed-in editor adds text, and everyone with the page open sees it within 3 seconds.

**Independent Test**: With a test session, add text in one browser and check that a second, signed-out
browser shows it at the same place without reloading.

### Tests for User Story 1 ⚠️

- [X] T017 [P] [US1] Add to `tests/integration/test_blackboard.py`: `POST /blackboard/items` as an editor with `HX-Request` returns only the success fragments in [contracts/http.md](contracts/http.md#forms-with-hx-request-true) with an empty `#add-text`; without it, returns `303` to `/blackboard`. A visitor gets `401`, a cross-site request `403`, invalid text, position or colour `422`, and none of them changes the version. A refused plain submission returns the full page with the typed text still in the form. `<b>hi</b> & "bye"` is stored as typed and escaped in the page (SC-006). `GET /blackboard/board` returns `204` for the current version, and `200` with `board-items` and `board-poller` but no form for an old, missing or invalid one.
- [X] T018 [P] [US1] Create `tests/e2e/test_blackboard.py` for US1 scenarios 1–6: white text appears where requested; a signed-out page in a separate context shows it within 3 seconds without reloading; a blank message adds nothing; markup is shown literally. Also: an update arriving while text is half typed keeps the text; with requests blocked by `page.route`, "Not saved yet" appears and the text stays; adding text works with JavaScript off.

### Implementation for User Story 1

- [X] T019 [US1] In `src/website/blackboard/routes.py`, add `AddTextForm` (lenient strings, per [data-model.md](data-model.md#form-models-pydantic)) and `POST /blackboard/items`, with the checks in the order given in [contracts/http.md](contracts/http.md#checks-on-every-post-in-order). Put the refusal handling in one helper that later routes reuse.
- [X] T020 [US1] In `src/website/blackboard/routes.py`, add `GET /blackboard/board` as in [contracts/http.md](contracts/http.md#get-blackboardboard). Use the version from the same read as the items.
- [X] T021 [US1] In the `src/website/templates/blackboard/` macros and `blackboard.html`, add for editors the public-board notice and the `#add-text` form (textarea `maxlength="200"` and `required`, whole-number "Across" 0–1200 and "Down" 0–900 fields, "Add", "Not saved yet" line, `hx-swap="none"`), and for everyone `#board-poller` (`hx-trigger="every 2s"`, `hx-swap="none"`) and the `<noscript>` note. Every fragment macro takes `oob`.
- [X] T022 [US1] In `src/website/static/css/site.css`, style the form with the existing control styles and touch-target size, and show the "Not saved yet" line only when `form:has(:user-valid)` matches.

**Checkpoint**: US1 tests pass using test sessions. There is no real sign-in yet, so do not release.

---

## Phase 4: User Story 2 - Sign in to edit (Priority: P1) 🎯 MVP (with US1)

**Goal**: Approved people sign in with Google; everyone else can only look.

**Independent Test**: Against a fake provider, sign in with an approved and an unapproved account, sign
out, and try changes sent straight to the server.

### Tests for User Story 2 ⚠️

- [X] T023 [P] [US2] Create `tests/fake_google.py`, a small FastAPI OpenID provider for tests only (discovery, keys, authorisation and token endpoints, RS256 tokens signed with `joserfc`, configurable `email` and `email_verified`), and a fixture in `tests/conftest.py` that runs it and points the app's discovery address constant at it.
- [X] T024 [US2] Create `tests/integration/test_sign_in.py` covering every row of the callback table in [contracts/http.md](contracts/http.md#sign-in), plus: scopes are exactly `openid email`; PKCE is used; a forged `state` is refused; an unverified address is refused even if it is on the list; after an unapproved or failed sign-in the cookie is removed; unknown `notice` codes show nothing; the cookie has exactly the attributes in the contract; a withdrawn editor and one signed in over 7 days ago both get `401` on a change; signing out needs a same-site `POST`; with sign-in not configured the page shows no sign-in link and `/blackboard/sign-in` is `404`. Depends on T023.
- [X] T025 [P] [US2] Add to `tests/e2e/test_blackboard.py` US2 scenarios 1–4 against the fake provider, marked `firefox` so they run in both browsers. Also assert that there are no cookies on any page before signing in (SC-010), and that a request to `/about` while signed in carries no cookie. Depends on T023.

### Implementation for User Story 2

- [X] T026 [US2] In `src/website/blackboard/auth.py`, register Google with Authlib (discovery address as a module constant, `client_kwargs={"scope": "openid email", "code_challenge_method": "S256"}`) and add the approval check on `email_verified` and the trimmed, case-folded address. Clear the session before storing `email` and `signed_in_at`, and on every failure.
- [X] T027 [US2] In `src/website/blackboard/routes.py`, add `GET /blackboard/sign-in`, `GET /blackboard/sign-in/callback` and `POST /blackboard/sign-out` as in [contracts/http.md](contracts/http.md#sign-in), with fixed notice codes.
- [X] T028 [US2] In `src/website/templates/blackboard.html`, add `#sign-in`: the link with `hx-boost="false"` when signed out, or the person's own address and a "Sign out" button. Style it in `src/website/static/css/site.css`.
- [X] T029 [P] [US2] Update `COOKIE_STATEMENT` in `src/website/content.py` to say that the site uses one cookie, only for people who choose to sign in to the Blackboard, limited to that page, lasting up to 7 days and used only to keep them signed in. Add to `src/website/templates/about.html` a short "Blackboard" section: what the board stores, that items do not record who made them, and that the owner keeps a list of approved email addresses. Update `tests/unit/test_content.py`, `tests/integration/test_about.py` and the cookie sentence in `README.md`.
- [X] T030 [P] [US2] Create `src/website/blackboard/admin.py` and the `website-board = "website.blackboard.admin:main"` script in `pyproject.toml`: `website-board clear` asks for confirmation (`--yes` skips it) and reports how many items it removed (FR-019). Test it in `tests/unit/test_board_admin.py`.
- [X] T031 [US2] Production configuration: in `build/Dockerfile`, create `/data` owned by `website` and set `WEBSITE_DATA_DIR=/data`; in `build/compose.yml`, add the `board_data` volume and pass the four sign-in variables; in `build/.env.example`, document each one with blank values. Check by hand that items survive recreating the container (SC-005).

**Checkpoint**: The MVP can be released: an approved editor signs in and writes; nobody else can.

---

## Phase 5: User Story 3 - Draw freehand (Priority: P2)

**Goal**: Editors draw with a mouse, finger or stylus, and every finished stroke is shared.

**Independent Test**: Draw by mouse and touch; check that the line follows the pointer and a second browser
shows the same shape.

### Build set-up for User Story 3

- [X] T032 [US3] Create `blackboard-pen/pom.xml` (JDK release 25, TeaVM 0.17.1, `org.jetbrains:annotations` as `provided`, every plugin version pinned, `-Xlint:all -Werror`, `jsModuleType` `ES2015`, minified), with Spotless (google-java-format, AOSP style), `blackboard-pen/src/main/static/start.js` (exactly `import { main } from "./pen.js";` and `main([]);`) and TeaVM's licence and notice (Apache-2.0, from the TeaVM release) in `src/website/static/licences/`. `mvn package` empties `src/website/static/blackboard-pen/`, then writes `pen.js`, the loader and, in `source/`, exact copies of `pom.xml` and `src/`. In `.gitattributes`, force LF for `blackboard-pen/**` and `mvnw` so the comparison works on every machine.
- [X] T033 [P] [US3] Create `tests/integration/test_pen_files.py`: `pen.js` and `start.js` are served; `source/` matches `blackboard-pen/pom.xml` and `blackboard-pen/src/` exactly, with a failure message saying to run the Maven build; `pen.js` contains no `new Function` or `eval(`; no file under `blackboard-pen/src/main/java` contains `@JSBody`. Depends on T032.

### Tests for User Story 3 ⚠️

- [X] T034 [P] [US3] Add to `tests/unit/test_board.py`: points are "`x,y` pairs separated by spaces, 1–500 pairs, each within 0–1200 × 0–900, otherwise refused" (also refuse empty, malformed, decimal and very long input quickly); bounding box and "Red drawing" style label.
- [X] T035 [P] [US3] Add to `tests/integration/test_blackboard.py`: `POST /blackboard/strokes` returns `201` with the id as plain text, and `401`, `403` and `422` with plain-text messages; strokes are rendered as a `<polyline>` plus a transparent `<use>`; only editors get the module script and `#pen-layer`.
- [X] T036 [P] [US3] Create `tests/e2e/test_blackboard_drawing.py`, marked `firefox` except where noted, for US3 scenarios 1–5 and [contracts/pen-module.md](contracts/pen-module.md): the line is in `#pen-layer` before release; a second page at 360 px shows the same shape; a press without movement makes a dot; a stroke past the edge is kept and cut off; releasing outside the window does not join the next stroke; five quick strokes are all saved in order; an update mid-stroke does not disturb it; after leaving and returning in place, one gesture makes one stroke and `#pen-note` stays hidden; with requests blocked, the stroke stays, is reported as not saved, and is sent with the next one; no console errors, so the security policy is respected. Touch, Chromium only: dragging draws without scrolling, and dragging outside the board scrolls. Tapping with the Text tool fills in "Across" and "Down" without submitting.

### Implementation for User Story 3

- [X] T037 [US3] In `src/website/blackboard/board.py`, add `parse_points`, the stroke bounding box and label; in `src/website/blackboard/routes.py`, add `AddStrokeForm` and `POST /blackboard/strokes`.
- [X] T038 [US3] In `src/website/templates/blackboard/_parts.html` and `blackboard.html`, render strokes with their hit areas, and for editors add the "Tool" radios (Select, Text, Draw), `#pen-layer`, `#pen-note` and `<script type="module" src="/static/blackboard-pen/start.js">`.
- [X] T039 [US3] In `src/website/static/css/site.css`: stroke width, round ends and joins; transparent hit areas; `#pen-layer` shown only for Draw, Text and Move, with `touch-action: none`; `#add-text` shown for the Text tool, and always without `html[data-pen="ready"]`; `#pen-note` hidden with it; a distinct style for unsaved strokes.
- [X] T040 [US3] Write the module in `blackboard-pen/src/main/java/website/blackboard/pen/` as specified in [contracts/pen-module.md](contracts/pen-module.md): `Pen` (entry point and document listeners), a stroke queue that sends one at a time, position picking, and small JSO interfaces for members TeaVM lacks (`PointerEvent`, `setPointerCapture`). Use white when no colour is selected. Include both stroke-ending checks and `Math.round` from research R2. Depends on T032, T038 and T039.
- [X] T041 [P] [US3] In `build/Dockerfile`, copy `blackboard-pen/` into the builder stage and fail the build unless `pen.js` is present and `diff -r` finds no difference between the sources and `src/website/static/blackboard-pen/source/`, with a message saying to run the Maven build. No JDK in any stage. Check by hand: an edited `.java` file and a missing folder each fail the build.
- [X] T042 [P] [US3] In `.github/workflows/ci.yml`, add a `blackboard-pen` job (`actions/setup-java@v6`, Temurin 25, Maven cache, `mvn spotless:check package` in `blackboard-pen/`, upload `src/website/static/blackboard-pen/`), and make `test` and `docker` depend on it and download the folder. In `.github/dependabot.yml`, add `maven` for `/blackboard-pen`, weekly and grouped like the others.
- [X] T043 [P] [US3] Add a TeaVM credit to `CREDITS` in `src/website/content.py` (author "Alexey Andreev", `https://teavm.org`, Apache License 2.0), with its test in `tests/unit/test_content.py`.

**Checkpoint**: Drawing works in both browsers and the build refuses stale files.

---

## Phase 6: User Story 4 - Choose colours (Priority: P3)

**Goal**: Editors pick one of eight colours for text and drawings.

**Independent Test**: Add text and a stroke in every colour and check them in a second browser.

### Tests for User Story 4 ⚠️

- [X] T044 [P] [US4] Add to `tests/integration/test_blackboard.py`: eight colour radios in palette order with visible names, White checked; text and strokes are stored and shown in each colour. Add to `tests/unit/test_board.py` a check that reads the palette from `site.css` and confirms at least 4.5:1 contrast against black (FR-010).
- [X] T045 [P] [US4] Add to `tests/e2e/test_blackboard.py` US4 scenarios 1–3: white by default; a new colour affects only new items; the choice survives switching tools, adding an item and a live update; choosing a colour works by keyboard.

### Implementation for User Story 4

- [X] T046 [US4] In `src/website/templates/blackboard/_parts.html`, add the "Colour" fieldset to `#tools`, outside `#add-text` so that replacing the form does not reset it, with the radios tied to the form by `form="add-text"`. Style the swatches in `src/website/static/css/site.css` with a selected state that does not rely on colour.

**Checkpoint**: Colours work for text and drawings.

---

## Phase 7: User Story 5 - Change or remove any item (Priority: P4)

**Goal**: Editors select any item and move, recolour, reword or remove it.

**Independent Test**: From a second browser, change and remove items made in the first and check that the
first shows each change.

### Tests for User Story 5 ⚠️

- [X] T047 [P] [US5] Add to `tests/unit/test_board.py`: moving a stroke puts its bounding box at the new position, limited to the board, without changing its shape; saving at the same position changes nothing.
- [X] T048 [P] [US5] Add to `tests/integration/test_blackboard.py`: `GET` and `POST /blackboard/items/{id}` for save and remove, with and without `HX-Request`, returning the fragments in [contracts/http.md](contracts/http.md#forms-with-hx-request-true); a missing item gives `404` with "already been removed" and is not recreated; a stroke ignores submitted text; visitors get `401`; `?item=` is ignored for visitors; the live update with `item` refreshes `board-selection` and never includes `edit-panel`.
- [X] T049 [P] [US5] Add to `tests/e2e/test_blackboard.py`, marked `firefox`, US5 scenarios 1–5: click a thin line and a gap inside a word; the topmost of two overlapping items is selected; the outline shows before any change; removing needs a separate press; the Move tool fills in the position and "Save" applies it; another page sees every change; saving a removed item reports it. Also: all of this except tapping works by keyboard alone; focus stays on an item across a live update; editing and removing text works with JavaScript off.

### Implementation for User Story 5

- [X] T050 [US5] In `src/website/blackboard/board.py`, add moving and editing of items as in [data-model.md](data-model.md#validation).
- [X] T051 [US5] In `src/website/blackboard/routes.py`, add `EditItemForm`, `GET` and `POST /blackboard/items/{id}`, `?item=` on the page and `item` on the live update.
- [X] T052 [US5] In `src/website/templates/blackboard/`, make items links for editors, add hit-area `<rect>`s for text, `#board-selection`, `#edit-panel` with its form, the Move tool while an item is selected, and the "Skip past the board" link. Style selection, focus and the panel in `src/website/static/css/site.css`.

**Checkpoint**: All five stories work.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T053 [P] Extend `tests/e2e/test_accessibility.py`: axe reports no serious or critical violations on the Blackboard in both themes, empty and populated, as a visitor and as an editor with an item selected (SC-008). Check there is no page-level horizontal scrolling at 320 px (SC-007).
- [X] T054 [P] Create `tests/e2e/test_blackboard_scale.py` for SC-004: with 500 strokes of 80 points and 20 clients polling, the page opens within 2 seconds and a change appears within 3.
- [X] T055 [P] Update `README.md`: the Blackboard row in the Pages table; building the drawing module before running, testing or deploying, including the Windows certificate setting; setting up Google sign-in; managing the approved list; `website-board clear`, locally and through Compose; keeping and backing up the `board_data` volume.
- [X] T056 Run every quality gate in the constitution, including Firefox tests and the Docker build, and fix any failures.
- [ ] T057 Work through every scenario in [quickstart.md](quickstart.md). Scenarios 2, 3 and 14 need the owner's real Google client; if it isn't available, record them as not verified. **Status**: Outstanding: scenarios 2, 3 and 14 with a real Google client (they pass against the fake provider), and scenario 6 on a real phone.
- [X] T058 Correct any detail in `specs/004-public-blackboard/` (spec, plan, data model, contracts) that changed during implementation.

---

## Phase 9: Draw and erase only

**Purpose**: Changes the owner asked for after trying the page.

- [X] T059 Remove typed text, selecting, moving, recolouring and rewording from `src/website/blackboard/`, its templates, styles and tests. Store strokes only, in the `stroke` table.
- [X] T060 [US5] Add `POST /blackboard/items/{id}/erase` and `POST /blackboard/erase-all`, the Erase tool and the "Erase everything" button, which asks first.
- [X] T061 Replace the sign-in line, tools and messages with one toolbar that is the same size for everyone and disabled for visitors (FR-012), using Font Awesome's pen, eraser, trash and user icons.
- [X] T062 [US3] Reduce the Java module to drawing, and have it ask for a live update after saving, so that new lines can be erased at once.
- [X] T063 Update the spec, plan, research, data model, contracts, quickstart, `README.md` and the About page.

---

## Dependencies & Execution Order

### Phases

- **Setup** → **Foundational** → user stories → **Polish**.
- **US1** and **US2** both need only Foundational and can be built in either order, but MUST be released
  together.
- **US3** needs US1 (the Text tool and refusal helper). It does not need US2, because tests use test sessions.
- **US4** needs US1; its stroke checks need US3.
- **US5** needs US1; its stroke and Move checks need US3, and its colour control reuses US4.

### Within each story

Tests first, then domain, routes, templates, styles, and the Java module last. Tasks that edit the same file
(`routes.py`, `_parts.html`, `site.css`) run in order, even across stories.

## Parallel Examples

```text
Foundational tests:  T005, T006, T007
US1 tests:           T017, T018
US2, after T023:     T024, T025; also T029 and T030
US3, after T032:     T033, T034, T035, T036; also T041, T042 and T043
US4 tests:           T044, T045
US5 tests:           T047, T048, T049
Polish:              T053, T054, T055
```

## Implementation Strategy

### MVP first

1. Setup, Foundational, US1 and US2 (T001–T031): a shared text board with Google sign-in. No Java is needed
   yet.
2. **Stop and check** with a real Google account before releasing.

### Then, one release at a time

3. US3: drawing, with the Maven build, CI job and Docker check.
4. US4: colours.
5. US5: changing and removing items. Until then, the only way to remove something is to clear the board.
6. Polish.
