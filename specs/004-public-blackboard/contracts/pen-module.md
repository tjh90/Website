# Contract: Drawing Module

Java in `blackboard-pen/`, compiled to `/static/blackboard-pen/pen.js` and started by
`/static/blackboard-pen/start.js`. Loaded only for editors. It makes no decisions about the board: the
server validates everything.

## On start

Sets `data-pen="ready"` on `<html>` and adds its listeners to `document`. It runs once per document, so it must
not keep references to page elements between gestures.

## Reads

- `input[name=colour]:checked` inside `#tools`.
- Primary pointer events that start on `#pen-layer`, listened for on `document`. CSS lets
  that layer take the pointer only while Draw is chosen, so the module does not need to know about tools.

## Draw

1. Press: capture the pointer, add a `<polyline>` to `#pen-layer`, record the first point.
2. Move: add a point when it is at least 3 units from the last in either direction. Points are rounded and
   limited to the board. After 500 points the stroke ends there and is kept.
3. Release, cancel, or a move with no button pressed: queue the stroke. A press without movement is one
   point, shown as a dot.
4. Send queued strokes one at a time: `POST /blackboard/strokes` with `points` (`x,y x,y …`) and `colour`.

| Response | Action |
|---|---|
| `201` | Give the line the id `item-{id}`, move it into `#board-items`, send the next. Once none are waiting, send `refresh` to `#board-poller`, so that the server's version, which can be erased, replaces it at once. If earlier strokes had failed, say "Your drawing is saved." once none are left. |
| Any other `4xx` | Show the response text in `#board-status`. Keep the stroke in the overlay, marked as not saved. |
| No response, or a `5xx` | As above, with "Couldn't reach the site. Your drawing isn't saved." |

Unsaved strokes are sent again, in order, when the next stroke is finished. A stroke refused with `422` is
removed after its message, since sending it again cannot succeed.

## Must not

- use `@JSBody`, `eval` or cookies, or store anything in the browser
- erase anything or change the toolbar
- send anything except strokes
