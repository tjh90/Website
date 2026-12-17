# Contract: Drawing Module

Java in `pen/`, compiled to `/static/pen/pen.js` and started by `/static/pen/start.js`. Loaded only for
editors. It makes no decisions about the board: the server validates everything.

## On start

Sets `data-pen="ready"` on `<html>` and adds its listeners to `document`. It runs once per document, so it must
not keep references to page elements between gestures.

## Reads

- `input[name=tool]:checked` inside `#tools`: `draw`, `text` or `move`. Anything else is ignored.
- `input[name=colour]:checked` inside `#tools`.
- Primary pointer events that start on `#pen-layer`, listened for on `document`.

## Draw

1. Press: capture the pointer, add a `<polyline>` to `#pen-layer`, record the first point.
2. Move: add a point when it is at least 3 units from the last in either direction. Points are rounded and
   limited to the board. After 500 points the stroke ends there and is kept.
3. Release, cancel, or a move with no button pressed: queue the stroke. A press without movement is one
   point, shown as a dot.
4. Send queued strokes one at a time: `POST /blackboard/strokes` with `points` (`x,y x,y …`) and `colour`.

| Response | Action |
|---|---|
| `201` | Give the line the id `item-{id}`, move it into `#board-items`, send the next. The next poll replaces it with the server's version. |
| Any other status | Show the response text in `#board-status`. Keep the stroke in the overlay, marked as not saved. |
| No response | As above, with "Couldn't reach the site. Your drawing isn't saved." |

Unsaved strokes are sent again, in order, when the next stroke is finished. A stroke refused with `422` is
removed after its message, since sending it again cannot succeed.

## Text and Move

A tap places a marker on `#pen-layer` and fills in "Across" and "Down" in `#add-text` (Text) or the form in
`#edit-panel` (Move). It never submits the form.

## Must not

- use `@JSBody`, `eval` or cookies, or store anything in the browser
- change forms other than the two position fields
- send anything except strokes
