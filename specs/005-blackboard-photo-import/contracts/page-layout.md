# Page Contract: Blackboard Photo Import

## Board page

- The toolbar gains "Import a photo" after "Erase everything": a link to `/blackboard/import` that looks like the other
  tools, with Font Awesome's image icon, an accessible name and a tooltip.
- A link cannot be disabled, so visitors get a disabled button of the same size, as the account control does.
- Without JavaScript the link still works.
- An item's `<g>` has `stroke-width` when its thickness is not 6. Its hit area stays 40 units wide.

## Upload page (`/blackboard/import`)

Title "Import a photo". Top to bottom:

| Element | Notes |
|---|---|
| Instructions | Crop to the area you want; take it square-on; works for blackboards and for pen on paper; wipe off stray chalk marks. Says that you will see a preview first, and that the photo isn't kept. |
| `#import-status` | `role="alert"`: why the last photo was refused |
| File field | Labelled "Photo", `accept` for the three types, `required`, described by the accepted formats and size |
| "Preview" button | Submits |
| Progress | From pressing "Preview" until the next page: an indeterminate `<progress>` bar with "Uploading and tracing your photo. This can take a few seconds.", announced. Its space is reserved, so nothing moves. Without JavaScript, the browser's own loading indicator. |
| "Back to the board" | Link |

## Preview page (`/blackboard/import/{token}`)

Title "Check your import".

| Element | Notes |
|---|---|
| Warning | "Replacing removes everything on the board, for everyone. This can't be undone." Linked to the button with `aria-describedby`. |
| `#import-status` | `role="alert"`: why replacing failed |
| "Replace board", "Cancel" | Two forms. Above the preview, so that they are visible on a phone. |
| Preview | Same proportions, background, colours and thicknesses as the board. One `role="img"` named "Preview of the imported drawing"; its strokes are not exposed one by one. No links or live updates. |

## Rules

- Both pages mark Blackboard as current in the drawer, and work with keyboard only, at 320 px, in both themes and
  without JavaScript.
- No `style` attributes. Buttons cannot be pressed twice while a request runs.
- No thickness control anywhere (FR-014).
