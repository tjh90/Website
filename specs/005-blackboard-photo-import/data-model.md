# Data Model: Blackboard Photo Import

Extends [004-public-blackboard's data model](../004-public-blackboard/data-model.md).

## `Item` (changed)

| Field | Type | Rules |
|---|---|---|
| `id`, `colour`, `points` | | Unchanged |
| `thickness` | int | Board units, 1–40. Default 6, which every hand-drawn stroke has. |

| Constant | Value | From |
|---|---|---|
| Maximum items | 2,000 (was 500) | FR-022 |
| Pen thickness | 6 | FR-014 |
| Maximum thickness | 40 | [R6](research.md#r6-thickness-on-the-page-without-inline-styles) |

`AddStrokeForm` does not gain a thickness: a submitted one is ignored.

## Storage

`stroke` gains `thickness INTEGER NOT NULL DEFAULT 6`, added on opening if missing
([R12](research.md#r12-changing-the-database)).

| Operation | Effect |
|---|---|
| Replace (new) | In one transaction: delete every item, insert the new ones in order, add 1 to `version`. On any error, nothing changes. Ids are not reused. More than 2,000 items is an error, never cut short. |

## `Photo` (not stored)

Exists only while a request is handled.

| Rule | Limit | Otherwise |
|---|---|---|
| Upload size | 20 MB (20,000,000 bytes) for the file | Too large |
| Contents | JPEG, PNG or WebP | Not supported |
| Pixels | 50 million, checked before decoding | Too large |
| Complete and readable | | Damaged |

## Conversion result

Either the strokes, longest first ([R7](research.md#r7-erasing-among-many-small-strokes)), or a refusal with a message:

| Refusal | When |
|---|---|
| Nothing found | No usable marks |
| Too much detail | More than 2,000 strokes |

Placement: scale = min(1200 / width, 900 / height) after orientation, offset (0, 0). A path of more than 500 points is
split into items that share an end point, so there is no gap.

## `Preview` (in memory)

| Field | Type | Rules |
|---|---|---|
| `token` | str | Random, unguessable; identifies the preview in addresses |
| `email` | str | The editor who uploaded it; nobody else can see or use it |
| `items` | tuple of `Item` | 1–2,000, not stored yet |

```text
upload --> waiting --replace--> used (gone)
              |  ^------ replacing failed
              +--cancel / newer upload / 1 hour / restart--> gone
```
