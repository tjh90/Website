# HTTP Contract: Blackboard Photo Import

Adds to [004-public-blackboard's contract](../../004-public-blackboard/contracts/http.md). The CSP, cookie, and
`Cache-Control: no-store` are unchanged.

| Method and path | Who | Purpose |
|---|---|---|
| `GET /blackboard/import` | editor | Page with instructions and the upload form |
| `POST /blackboard/import` | editor | Convert a photo. `multipart/form-data`, one file field `photo` |
| `GET /blackboard/import/{token}` | its editor | Preview page |
| `POST /blackboard/import/{token}/replace` | its editor | Replace the board |
| `POST /blackboard/import/{token}/cancel` | its editor | Discard the preview |

`GET`s by anyone else redirect (`303`) to `/blackboard`.

## Uploading

Checks, in order. The first three happen before the body is read
([R9](../research.md#r9-uploading)).

| Check | Status | Message |
|---|---|---|
| Same site | `403` | As today |
| Editor | `401` | As today |
| Declared length present, and at most 20 MB plus 64 KB for the form itself | `411`, `413` | "That photo is too large. Choose one of up to 20 MB and 50 megapixels." |
| A file was chosen | `422` | "Choose a photo to import." |
| File is at most 20 MB, and 50 megapixels | `413` | As above |
| JPEG, PNG or WebP | `415` | "That file isn't a photo this page can read. Choose a JPEG, PNG or WebP." |
| Readable | `422` | "That photo is damaged and can't be read. Try taking or saving it again." |
| Marks found | `422` | "No writing or drawing was found in that photo. Try a closer or better-lit one." |
| At most 2,000 strokes | `422` | "There's too much detail in that photo for the board. Crop it to a smaller area and try again." |

- **Success**: `303` to `/blackboard/import/{token}`.
- **Refusal**: the upload page with the status and message. The board is unchanged and nothing is kept.

## Previewing, replacing and cancelling

| Request | Result |
|---|---|
| Preview or replace, with a token that is unknown, used, expired or someone else's | `303` to `/blackboard/import?notice=preview-gone`: "That preview has expired or has already been used. Upload the photo again." |
| Replace | `303` to `/blackboard?notice=imported`: "Your photo is on the board." |
| Replace, when saving fails | `500`, the preview page with "The board couldn't be replaced. Nothing has changed. Please try again." |
| Replace or cancel, not signed in or no longer approved | `401`, the upload page with the usual message |
| Cancel, by an editor, whether or not the preview still exists | `303` to `/blackboard` |

The same response is given for someone else's token as for an unknown one. Visitors receive the new board through
`GET /blackboard/board`, unchanged.

## Changes to existing routes

- `POST /blackboard/strokes`: removes the oldest item above 2,000, not 500.
- `GET /blackboard`: knows the notice code `imported`.
