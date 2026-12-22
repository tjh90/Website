# Page Contract: Take and Crop Blackboard Photos

Changes to the upload page (`/blackboard/import`) in
[005-blackboard-photo-import](../../005-blackboard-photo-import/contracts/page-layout.md). The board and preview pages do
not change.

| Element | Notes |
|---|---|
| Instructions | Take it square-on, in good light; wipe off stray chalk marks; you'll see a preview; the photo isn't kept. "Crop it first" appears only while on-page cropping is unavailable. |
| "Take a photo" | Shown when the main pointer is a finger. Opens the rear camera. |
| "Choose a photo" | Always shown. Described by the accepted formats and size. |
| Crop group, `#crop` | Labelled "Crop". Hidden until a photo is showing. |
| – photo | The right way up, whole, fitting the screen without sideways scrolling, with `alt` text |
| – shade and corners | Outside the crop is darkened. Four round corners, visible on light and dark photos, with 44 px touch targets that lie mostly outside the area so that they stay apart when it is small. `aria-hidden`. |
| – four sliders | "Left edge", "Top edge", "Right edge", "Bottom edge" |
| "Preview", progress, "Back to the board" | As before |

## Behaviour

- Both choices look like buttons once the module is ready. Until then, or without JavaScript, they are ordinary labelled file
  fields, which show the chosen file's name.
- Choosing a photo shows it with the whole of it selected, and clears the other field. Backing out so that no photo is
  chosen hides the crop.
- Dragging a corner moves its two edges. The opposite corner stays still. Moving a slider moves one edge.
- An edge stops 5% before the opposite one, and at the photo's edge.
- Dragging a corner does not scroll the page. Touching the rest of the photo does.
- Rotating the phone keeps the photo and the area.
- If the photo cannot be shown: "This photo can't be shown here, so it can't be cropped. You can still try to import it."
- After a refusal the page starts afresh, without a photo.
- Reloading does the same.

## Rules

- WCAG 2.2 AA in both themes, at 320 px, by keyboard alone and by touch without dragging.
- No `style` attributes in the HTML. The module positions the corners through the browser's style interface, which the policy allows.

## Drawing module

One compiled module serves the board and import pages, and sets `data-pen="ready"` on `<html>` as today. Drawing behaves
exactly as in [004-public-blackboard](../../004-public-blackboard/contracts/pen-module.md).
