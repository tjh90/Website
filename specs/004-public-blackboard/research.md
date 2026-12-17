# Research: Public Blackboard

All Technical Context unknowns are resolved below. "Spike" means a throwaway copy of the site, run on
2026-12-17 with the real `SecurityHeadersMiddleware`, htmx 4.0.1 and boosted navigation, in Playwright
Chromium and Firefox. The spike code is not kept; its findings are recorded here.

## R1. Drawing module: TeaVM under the Content Security Policy

- **Decision**: A Java 25 module, `blackboard-pen/`, compiled by TeaVM 0.17.1 to an ES2015 JavaScript module. It is
  loaded by a two-line hand-written loader (`import { main } from "./pen.js"; main([]);`).
- **Rationale** (spike): it runs under the unchanged CSP in both browsers. Output was 19 KB, 7 KB
  gzipped, with no `eval` or `new Function`. No `@JSBody` was needed: members missing from TeaVM's
  bindings (`PointerEvent`, `setPointerCapture`) were declared as small JSO interfaces.
- **Loader**: TeaVM exports `main` but does not call it, and the CSP forbids inline scripts, so the
  module cannot start without a loader. This is the case principle II allows.
- **Lint**: `-Xlint:all -Werror` fails unless `org.jetbrains:annotations` is a `provided` dependency,
  because TeaVM's bindings refer to it. With it, the build is clean.
- **Alternatives considered**: TeaVM's WebAssembly output (its runtime calls `new Function` at startup,
  so it needs `unsafe-eval`; now banned by the constitution); C++ with Emscripten (the user prefers
  Java); hand-written JavaScript (constitution).

## R2. How the module behaves in the page

- **Decision**:
  - The module is loaded with `<script type="module">`, only on the Blackboard page and only for
    editors. It listens on `document`, not on page elements.
  - Strokes are previewed in a separate `#pen-layer` SVG laid over the board, never in the board itself.
  - Finished strokes are queued and sent one at a time by `XMLHttpRequest`. A stroke leaves the overlay
    only when the server has accepted it.
- **Rationale**:
  - htmx boosted navigation replaces the page body. A module script runs once per document, so
    document-level listeners keep working after leaving and returning, with no double handling (spike:
    one gesture after returning made exactly one stroke).
  - A separate overlay means board refreshes cannot touch a stroke in progress (spike: another
    editor's item arrived mid-stroke and the line survived).
  - Handwriting makes strokes quicker than round trips. A queue keeps their order, and a failed stroke
    stays visible and is reported as not saved.
- **Ending a stroke**: use pointer capture, and also end the stroke on a `pointermove` with no buttons
  pressed. Without the second check, Firefox under Playwright joined two strokes when the button was
  released outside the window.
- **Touch**: `touch-action: none` on the overlay only. Spike: a vertical drag drew and did not scroll.
- **Coordinates**: `Math.round`, not truncation, when converting to board units.
- **Alternatives considered**: filling a hidden htmx form for each stroke (a second stroke started
  during the first request could be lost or cleared).

## R3. Rendering the board

- **Decision**: One server-rendered SVG, `viewBox="0 0 1200 900"` (4:3). Strokes are `<polyline>`. For
  editors, each item also has an SVG `<a>` that erases it, which CSS shows only with the Erase tool.
- **Rationale**: SVG scales with the page while keeping every position (FR-004), needs no inline styles,
  and gives native links: keyboard focus, and the topmost item wins.
- **Swap the whole `<svg>`**: an out-of-band `<g>` is parsed as an unknown HTML element, so refreshed
  items are invisible and cannot be clicked (spike). Replacing the whole `<svg id="board-items">`, as
  Anascramble does, works and keeps keyboard focus, as long as items have stable ids.
- **Hit areas**: thin lines are hard to hit (spike), so each link holds a transparent, wide `<use>` copy of
  the stroke.
- **Alternatives considered**: `<canvas>` (needs scripts to show anything, and is opaque to assistive
  technology).

## R4. Live updates

- **Decision**: htmx polling. A `#poller` element requests `/blackboard/board?version=N` every 2 seconds.
  The server answers `204` when nothing has changed, otherwise the new board and a new poller.
  The drawing module also triggers a poll once its strokes are saved, so that they can be erased at once.
- **Rationale**: meets SC-003 (3 seconds) with one ordinary endpoint and no long-lived connections. 20
  visitors make about 10 tiny requests a second. Spike: `every Ns` and `204` work under the CSP.
- **Measured** (spike, 500 strokes of 80 points): 397 KB, 138 KB gzipped (Caddy already compresses), about
  50 ms to serve and 100 ms to load. This is within SC-004, so no caching or partial updates are planned.
  Revisit if the SC-004 test fails.
- **Alternatives considered**: Server-Sent Events or WebSockets (connection handling and broadcasting
  for a gain of about a second); sending only changed items (change log and removal records).

## R5. Storage

- **Decision**: SQLite through Python's standard `sqlite3`, one file, in a Docker named volume mounted at
  `/data`. A board version number is increased in the same transaction as every change.
- **Rationale**: FR-015 needs storage that survives restarts. SQLite adds no service and no dependency,
  and its transactions make the 500-item limit and the version reliable.
- **Operation**: one connection per operation, WAL mode, 5-second busy timeout. The table is created when
  the app starts. The image creates `/data` owned by the `website` user, which a new named volume
  inherits.
- **Alternatives considered**: a JSON file (hand-written locking and crash safety); PostgreSQL (another
  service to run); SQLAlchemy (one table does not need it).

## R6. Sign-in

- **Decision**: Authlib's Starlette client, authorisation code flow with PKCE, scopes `openid email`, and
  Google's discovery URL. The session is Starlette's `SessionMiddleware` (signed cookie).
- **Cookie**: name `blackboard`, `Path=/blackboard`, `Secure`, `HttpOnly`, `SameSite=Lax`, 7 days. The
  callback is therefore `/blackboard/sign-in/callback`.
- **Rationale** (spike, against a fake OpenID provider, in both browsers): no cookie before "Sign in"; the
  cookie was not sent to `/about`; PKCE was used; a cancelled sign-in and a forged `state` were refused;
  clearing the session removed the cookie. Both browsers accept `Secure` cookies on
  `http://127.0.0.1`, so development needs no weaker setting.
- **Approval**: after sign-in the server requires `email_verified` and the address (trimmed, case-folded)
  in the approved list. It repeats the list check, and checks the sign-in time, on **every** change. The
  middleware renews the cookie on each response, so the stored sign-in time is what enforces 7 days.
- **Not approved**: the session is cleared, so nothing is kept.
- **Links, not forms**: "Sign in" is a plain link with `hx-boost="false"`. htmx cannot follow a redirect to
  another site, and `form-action 'self'` can block form redirects to Google.
- **New dependencies**: `authlib`, `httpx2` (Authlib's Starlette client needs it or `httpx`, and prefers
  `httpx2`, which the tests already use) and `itsdangerous`
  (required by `SessionMiddleware`). All BSD-3-Clause, compatible with AGPL-3.0.
- **Limits accepted**: a signed cookie cannot be revoked one by one. Removing the person from the list or
  changing the session secret stops it.
- **Alternatives considered**: Google's sign-in button (loads Google's script, breaks the CSP, sets its
  cookies); an OAuth2 proxy container (another service); Cloudflare Access (moves DNS to them).

## R7. Requests from other sites

- **Decision**: every `POST` under `/blackboard` goes through one dependency: if `Sec-Fetch-Site` is present
  it must be `same-origin`; otherwise `Origin` must match the request's own origin; otherwise refuse (403).
- **Rationale**: FR-021. With `SameSite=Lax` this is two independent defences without tokens in every form.
- **Alternatives considered**: CSRF tokens (more state, and the drawing module would need to carry them).

## R8. Telling people something was not saved

- **Decision**: the drawing module keeps a failed stroke on the page, marked, and writes the reason to the
  `#board-status` live region. It sends the stroke again with the next one.
- **Rationale**: htmx shows nothing when the network fails, and hand-written scripts are banned. Spike: with
  the network blocked, a failed stroke stayed pending. A failed erase needs no message, as the item stays.

## R9. Erasing everything

- **Decision**: a button with `hx-confirm`, which asks through the browser's own dialog.
- **Rationale**: it can't be undone and affects everyone, so it must ask. The browser's dialog handles focus
  and needs no markup, styles or scripts.
- **Alternatives considered**: a `<dialog>` opened by an invoker command (it would have to be replaced after
  each submission to close it, losing keyboard focus).

## R10. Building and delivering the compiled files

- **Decision**:
  - `mvn package` in `blackboard-pen/` writes `pen.js`, the loader, and a copy of the Java sources and
    `pom.xml` to `src/website/static/blackboard-pen/`, which is git-ignored.
  - The Docker build copies `blackboard-pen/` into the builder stage and runs `diff -r` between it and the copied
    sources. Missing or out-of-date files fail the build. A pytest test makes the same comparison.
  - CI has one `blackboard-pen` job that runs Maven and uploads the folder; `test` and `docker` depend on it and
    download it.
- **Rationale**: follows the user's choice of a separate Maven step. Comparing a copy of the sources needs no
  hashing code or extra plugin. `uv_build` packages git-ignored files (checked), so the image includes
  them.
- **Toolchain**: the installed Maven, with no wrapper: plugin versions are pinned in `pom.xml`, and GitHub's
  hosted runners include Maven. Spotless checks the formatting in CI. `package`, not
  `compile`: TeaVM runs after the `compile` phase.
- **Antivirus HTTPS inspection**: on the owner's machine Java rejects Maven Central's certificate. Setting
  `MAVEN_OPTS=-Djavax.net.ssl.trustStoreType=Windows-ROOT` uses the Windows certificate store with checking
  still on. It is a per-machine setting, so it is documented rather than committed (it would break Linux).
  uv needs `--system-certs` for the same reason.
- **Alternatives considered**: committing the compiled files (can fall out of step with the source, and
  noisy diffs); a Docker JDK stage (the user declined, and the constitution now forbids it).

## R11. Palette

Contrast against black, all above the 4.5:1 required by FR-010:

| Name | Hex | Contrast | Name | Hex | Contrast |
|---|---|---|---|---|---|
| white | `#ffffff` | 21.0 | green | `#69db7c` | 12.0 |
| red | `#ff6b6b` | 7.6 | blue | `#74c0fc` | 10.7 |
| orange | `#ffa94d` | 11.0 | pink | `#faa2c1` | 11.0 |
| yellow | `#ffe066` | 16.1 | purple | `#b197fc` | 8.7 |

## R12. Testing

- **Unit**: stroke parsing and limits, store (limit,
  version, restart), approval rules and expiry, settings.
- **Integration**: every route as visitor, editor, expired editor and withdrawn editor; fragments and full
  pages; cross-site refusal; sign-in against a fake provider started by the tests.
- **End to end**: Chromium and Firefox with the compiled module and real CSP. Tests sign in by creating a
  session cookie with the test server's own secret, so there is no development back door in the app.
- **Scale** (SC-004): 500 strokes and 20 polling clients.
