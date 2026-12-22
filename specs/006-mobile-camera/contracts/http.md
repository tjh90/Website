# HTTP Contract: Take a Photo for the Blackboard

Changes to [005-blackboard-photo-import's contract](../../005-blackboard-photo-import/contracts/http.md). No routes are added.

## `POST /blackboard/import`

`multipart/form-data`:

| Field | Kind | Notes |
|---|---|---|
| `camera` | file | From "Take a photo"; may be empty |
| `photo` | file | From "Choose a photo"; may be empty |

The size limit still covers the whole request. One refusal is added, after the existing check that a file was chosen:

| Check | Status | Message |
|---|---|---|
| Only one file was chosen | `422` | "Choose one photo, not two." |

All other checks, their order, and the results are unchanged.

## Static files

`Cache-Control: no-cache`: browsers keep a copy, but check that it is current each time. Unchanged files answer `304`.
