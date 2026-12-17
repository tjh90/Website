# Data Model: Public Blackboard

## Board geometry

Board units: 1200 wide × 900 high, origin top left. Every stored position is a whole number of units.

| Constant | Value | From |
|---|---|---|
| Maximum items | 500 | FR-016 |
| Points per stroke | 1–500 | research R4 |
| Session length | 7 days | FR-020 |

## `Colour` (enum)

`white` (default), `red`, `orange`, `yellow`, `green`, `blue`, `pink`, `purple`. Hex values are in
[research.md R11](research.md#r11-palette) and live only in `site.css`; the server stores names.

## `Item` (domain, frozen)

| Field | Type | Rules |
|---|---|---|
| `id` | int | Assigned by the store, increasing, never reused. Also the drawing order. |
| `colour` | `Colour` | |
| `points` | tuple of (int, int) | 1–500 points, absolute board units |

Nothing about who made an item is stored (FR-023).

Derived: accessible label, such as "Red drawing".

### Validation

- **Points**: `x,y` pairs separated by spaces, 1–500 pairs, each within 0–1200 × 0–900, otherwise refused.
- **Colour**: a palette name, otherwise refused.

## Storage (SQLite, `board.sqlite3` in the data directory)

**`stroke`**: `id INTEGER PRIMARY KEY AUTOINCREMENT`, `colour`, `points` (stored in the form submitted).

**`board`**: one row holding `version INTEGER`.

Every change runs in one immediate transaction that also adds 1 to `version`. Each version is rendered once,
in memory, and shared by everyone watching (`blackboard/view.py`); otherwise 20 people polling a full board
would delay each change past the limit in SC-004.

| Operation | Effect |
|---|---|
| Add | Insert. If there are now more than 500 items, delete the lowest `id`s. |
| Remove | Delete. If the item is already gone, report it. |
| Clear | Delete everything. Ids are not reused. |
| Read | Version and all items in `id` order, from one transaction. |

### Item states

```text
(none) --add--> on board --remove / 501st item / clear--> gone (final)
```

## `EditorSession` (signed cookie)

| Field | Type | Rules |
|---|---|---|
| `email` | str | Verified Google address, trimmed and case-folded |
| `signed_in_at` | int | Unix time. More than 7 days old counts as signed out. |

During sign-in the same cookie briefly holds Authlib's state, nonce and PKCE verifier. They are cleared when
sign-in finishes, whatever the result.

A request is from an **editor** only if the session is valid, not expired, **and** `email` is in the current
approved list.

## Settings (additions, `WEBSITE_` prefix)

| Variable | Type | Default | Rules |
|---|---|---|---|
| `WEBSITE_DATA_DIR` | path | `data` | Created if missing. `/data` in the image. |
| `WEBSITE_BLACKBOARD_EDITORS` | comma-separated emails | empty | Trimmed, case-folded, blanks ignored |
| `WEBSITE_GOOGLE_CLIENT_ID` | str | none | |
| `WEBSITE_GOOGLE_CLIENT_SECRET` | secret | none | Never logged |
| `WEBSITE_SESSION_SECRET` | secret | none | At least 32 characters |

The last three go together: with none set, the board is view-only and the account button is disabled; with only some
set, the app refuses to start and names the missing ones.

## Form models (Pydantic)

Fields are lenient strings, so the domain layer can refuse bad values with a message, not a framework error.

- **AddStrokeForm**: `points`, `colour`

Erasing has no form values: the item is in the address.
