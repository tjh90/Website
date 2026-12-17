# HTTP Contract: Public Blackboard

Site-wide behaviour (security headers, unchanged CSP, `Vary: HX-Request`, 404 page) still applies. Every
response that depends on the session also has `Cache-Control: no-store`.

## Routes

| Method and path | Who | Purpose |
|---|---|---|
| `GET`, `HEAD /blackboard` | anyone | Full page |
| `GET /blackboard/board?version=N` | anyone | Live update |
| `POST /blackboard/strokes` | editor | Add a stroke (drawing module only) |
| `POST /blackboard/items/{id}/erase` | editor | Erase an item (htmx) |
| `POST /blackboard/erase-all` | editor | Erase everything (htmx) |
| `GET /blackboard/sign-in` | anyone | Redirect to Google |
| `GET /blackboard/sign-in/callback` | anyone | Finish sign-in, then redirect to `/blackboard` |
| `POST /blackboard/sign-out` | anyone | Clear the session, then redirect to `/blackboard` |

## Checks on every `POST`, in order

1. **Same site**: otherwise `403`.
2. **Editor**: otherwise `401`, "Sign in to change the board." (or "Your sign-in has expired. Reload the page to sign in again.").
3. **Item exists**: otherwise `404`, "That drawing has already been erased."
4. **Valid input**: otherwise `422` with a message naming the problem.

A refused request never changes the board.

## Responses

### Erasing

Success and refusal (`401`, `404`) both return only out-of-band fragments, each replacing the element with its
`id`: `board-items`, `board-poller` and `board-status` (the result or the reason). The controls use
`hx-swap="none"`. They are not forms and do nothing without JavaScript, when nothing can be drawn either.

### `GET /blackboard/board`

- `204` if `version` equals the current version.
- Otherwise `200` with `board-items` and `board-poller` (new version). It never includes the toolbar or the
  status line, so it cannot disturb them. A missing or invalid `version` counts as out of date.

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
