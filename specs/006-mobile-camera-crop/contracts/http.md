# HTTP Contract: Take and Crop Blackboard Photos

Changes to [005-blackboard-photo-import's contract](../../005-blackboard-photo-import/contracts/http.md). No routes are added.

## `POST /blackboard/import`

`multipart/form-data`:

| Field | Kind | Notes |
|---|---|---|
| `camera` | file | From "Take a photo"; may be empty |
| `photo` | file | From "Choose a photo"; may be empty |
| `left`, `top`, `right`, `bottom` | text | [Crop area](../data-model.md#crop-area); each optional |

At most two files and four other fields. The size limit still covers the whole request. Additional refusals, after the
existing check that a file was chosen:

| Check | Status | Message |
|---|---|---|
| Only one file was chosen | `422` | "Choose one photo, not two." |
| Crop area is valid | `422` | "That crop area can't be used. Choose the photo again." |

All other checks, their order, and the results are unchanged.

## Static files

`Cache-Control: no-cache`: browsers keep a copy, but check that it is current each time. Unchanged files answer `304`.

## Every page

`Content-Security-Policy`: `img-src 'self'` becomes `img-src 'self' blob:`. Nothing else changes, and scripts remain limited to `'self'`.
