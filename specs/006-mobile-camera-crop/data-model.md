# Data Model: Take and Crop Blackboard Photos

No stored data changes: the database, items and previews stay as in
[005-blackboard-photo-import](../005-blackboard-photo-import/data-model.md).

## Crop area

The part of a photo to use. It exists only during one upload.

| Field | Type | Default | Rules |
|---|---|---|---|
| `left` | number | 0 | Percentage of the upright photo's width, 0–100 |
| `top` | number | 0 | Percentage of its height, 0–100 |
| `right` | number | 100 | At least `left` + 5 |
| `bottom` | number | 100 | At least `top` + 5 |

- Finite numbers only. Anything else is refused, not corrected.
- A missing field takes its default, so a form without crop fields uses the whole photo.
- Defaults on all four mean "whole photo", which skips cropping entirely.
- In pixels, edges are rounded to the nearest pixel, and at least one pixel remains each way.
- The page offers steps of 0.5. The server accepts any value in range.

## Photo (extended)

| State | Where it is |
|---|---|
| Chosen or taken | On the device only |
| Being cropped | On the device only |
| Uploaded and converted | Server memory, or an unnamed temporary file, until the request ends |
| Refused, cancelled or abandoned | Not on the server |

It comes from `camera` or `photo`, never both. The server treats the two alike and does not record which.
