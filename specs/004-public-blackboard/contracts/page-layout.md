# Page Contract: Blackboard

Header and tab title "Blackboard". In the drawer directly after Anascramble. Top to bottom:

| Element | Shown to | Notes |
|---|---|---|
| Introduction | all | One sentence. Editors also see: "Everyone can see this board, and other editors can change or remove what you add." |
| `#sign-in` | all, if configured | Signed out: link "Sign in with Google to edit", `hx-boost="false"`. Signed in: the person's own address and a "Sign out" button. |
| `#board-status` | all | `role="status"`: results, refusals, notices |
| `#tools` | editors | Fieldset "Tool": radios Select (default), Text, Draw, plus Move while an item is selected. Fieldset "Colour": eight radios with a visible name and swatch, White checked. |
| `#add-text` | editors | Form: textarea "Text" (`maxlength="200"`, required), number fields "Across" and "Down", "Add" button. Shown with the Text tool, and always while `data-pen` is not set. |
| `#edit-panel` | editors | Empty until an item is selected. Then a form: text (text items only), colour, Across, Down, "Save" and "Remove". |
| "Skip past the board" link | editors | First focusable element before the board |
| `#board` | all | Holds the three layers below |
| `<noscript>` note | all | Drawing and live updates need JavaScript |

Neither the tools nor any form is replaced by a live update.

## Board layers

`#board` is black in both themes, 4:3, full width up to the content width. All layers are SVGs with
`viewBox="0 0 1200 900"`:

1. **`#board-items`**: `role="group"`, label "Blackboard". One child per item in `id` order, `id="item-{id}"`.
   - Editors: `<a href="/blackboard?item={id}" hx-get="/blackboard/items/{id}">`. Visitors: `<g>`.
   - Text: `<text>` with one `<tspan>` per line and a transparent `<rect>` hit area. Its words are its
     accessible name.
   - Strokes: `<polyline>` and a wide transparent `<use>` hit area; label such as "Red drawing".
   - Always replaced as a whole `<svg>`, never in part (research R3).
2. **`#board-selection`**: outline round the selected item, `aria-hidden`, ignores the pointer.
3. **`#pen-layer`**: editors only, `aria-hidden`, `touch-action: none`. Displayed only while Draw, Text or Move
   is selected, so that Select reaches the items underneath.

`#board-poller` polls every 2 seconds.

## Rules

- Colours are CSS classes named after the palette. No `style` attributes anywhere.
- Each form has a "Not saved yet" line, shown by `form:has(:user-valid)` (research R8).
- Colour is never the only signal: names are visible, and the selection has an outline.
- Every control meets the site's touch-target size, works by keyboard and shows focus, including SVG links.
- No page-level horizontal scrolling at 320 px.
- If the module cannot run, `#pen-note` says "Drawing isn't available in this browser." CSS hides it
  while `<html>` has `data-pen="ready"`, which the module sets when it starts. `<html>` survives in-place
  navigation, so this still holds after leaving the page and coming back.
