# HTTP Contract: Public Blackboard

Site-wide behaviour (security headers, unchanged CSP, `Vary: HX-Request`, 404 page) still applies. Every
response that depends on the session also has `Cache-Control: no-store`.

## Routes

| Method and path | Who | Purpose |
|---|---|---|
| `GET`, `HEAD /blackboard` | anyone | Full page. `?item=ID` selects an item (editors only; ignored otherwise). |
| `GET /blackboard/board?version=N` | anyone | Live update. `&item=ID` also refreshes the selection outline. |
| `GET /blackboard/items/{id}` | editor | Edit panel for an item (htmx) |
| `POST /blackboard/items` | editor | Add text |
| `POST /blackboard/strokes` | editor | Add a stroke (drawing module only) |
| `POST /blackboard/items/{id}` | editor | Save or remove an item |
| `GET /blackboard/sign-in` | anyone | Redirect to Google |
| `GET /blackboard/sign-in/callback` | anyone | Finish sign-in, then redirect to `/blackboard` |
| `POST /blackboard/sign-out` | anyone | Clear the session, then redirect to `/blackboard` |

## Checks on every `POST`, in order

1. **Same site**: otherwise `403`.
2. **Editor**: otherwise `401`, "Sign in to change the board." (or "Your sign-in has expired. Sign in again.").
3. **Item exists**: otherwise `404`, "That item has already been removed."
4. **Valid input**: otherwise `422` with a message naming the problem.

A refused request never changes the board. Submitted text is always returned in the form, never lost.

## Responses

### Forms with `HX-Request: true`

Forms use `hx-swap="none"`. The body is only out-of-band fragments, each replacing the element with its `id`:

| Fragment `id` | Success | Refused |
|---|---|---|
| `board-items`, `board-poller` | yes | `404` only |
| `board-status` | yes (result) | yes (message) |
| `add-text` | yes, empty (adding) | not sent, so typed text stays |
| `edit-panel` | yes: refreshed (save) or empty (remove) | `404`: empty; otherwise not sent |
| `board-selection` | yes | `404`: empty |

### Forms without `HX-Request`

- Success: `303` to `/blackboard`, with `?item=ID` after a save.
- Refused: the full page with the status above, the message, and the submitted values still in the form.

### `GET /blackboard/board`

- `204` if `version` equals the current version.
- Otherwise `200` with `board-items`, `board-poller` (new version) and, if `item` was given,
  `board-selection`. It never includes forms, so it cannot disturb typing. A missing or invalid `version`
  counts as out of date.

### `GET /blackboard/items/{id}`

`200` with the edit panel and `board-selection`; `401` or `404` with `board-status` as above. Without
`HX-Request`, redirects to `/blackboard?item=ID`.

### `POST /blackboard/strokes`

`201`, `text/plain`, body is the new item's id. Refusals use the statuses above with the message as
`text/plain`.

## Sign-in

- `GET /blackboard/sign-in`: `302` to Google with `state`, `nonce` and PKCE, scopes `openid email`. `404` if
  sign-in is not configured. If Google cannot be reached: `303` to the board with a message.
- Callback results, all `303` to `/blackboard`:

| Result | Session | Message |
|---|---|---|
| Approved | `email`, `signed_in_at` | none |
| Verified but not on the list, or not verified | cleared | "That Google account isn't approved to edit this board." |
| Cancelled, forged `state`, or any provider error | cleared | "Sign-in didn't finish. Please try again." |

Messages travel as a fixed code (`?notice=not-approved`, `?notice=sign-in-failed`). Unknown codes are ignored,
and text from the URL is never displayed.

## Cookie

`blackboard`: signed, `Path=/blackboard; Secure; HttpOnly; SameSite=Lax; Max-Age=604800`. First set by
`GET /blackboard/sign-in` and by nothing earlier. No other cookie exists.
