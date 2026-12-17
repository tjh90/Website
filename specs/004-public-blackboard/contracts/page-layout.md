# Page Contract: Blackboard

Header and tab title "Blackboard". In the drawer directly after Anascramble. There is no introduction, so
that the space goes to the board. Top to bottom:

| Element | Shown to | Notes |
|---|---|---|
| `#tools` | all | The toolbar, below |
| "Skip past the board" link | editors | Only with Erase, when the items are focusable. Laid over the board when focused. |
| `#board` | all | Holds the layers below |

## Toolbar

Icons are Font Awesome's, without visible labels. Every control has an accessible name and a tooltip.

| Control | Icon | Notes |
|---|---|---|
| Draw, Erase | pen, eraser | Radios `name="tool"`, Draw checked |
| Erase everything | trash | Button with `hx-confirm` |
| Colour | none | Eight radios `name="colour"`, each a block of its colour, White checked |
| `#board-status` | none | `role="status"`: results, refusals, notices. Beside it, shown only while it is empty: the notes that drawing or JavaScript is unavailable. |
| Account | user | Signed out: link "Sign in with Google to edit", `hx-boost="false"`. Signed in: "Sign out (signed in as …)" button, filled green. Sign-in not configured: disabled button. |

- Visitors get the same markup inside `<fieldset disabled>`, so the toolbar is the same size for everyone.
- Messages have their own fixed space, so they never move anything. One row from 64rem; controls and messages
  on separate rows from 42rem; below that, colours have their own row too.
- Live updates never replace the toolbar.

## Board layers

`#board` is black in both themes, 4:3, full width up to the content width. All layers are SVGs with
`viewBox="0 0 1200 900"`:

1. **`#board-items`**: `role="group"`, label "Blackboard". One `<g id="item-{id}">` per item in `id` order.
   - A `<polyline role="img">` with a label such as "Red drawing".
   - Editors also get `<a id="erase-{id}" hx-post="/blackboard/items/{id}/erase">`, named "Erase red drawing",
     holding a wide transparent `<use>` of the line. CSS shows it only with Erase chosen, so that nothing can
     be erased, or reached by keyboard, while drawing. It is highlighted on hover and focus.
   - Always replaced as a whole `<svg>`, never in part (research R3).
2. **`#pen-layer`**: editors only, `aria-hidden`, `touch-action: none`. Always visible, because it holds lines that
   are not saved yet, but takes the pointer only while Draw is chosen.

`#board-poller` polls every 2 seconds, and when it receives a `refresh` event from the drawing module.

## Rules

- Colours are CSS classes named after the palette. No `style` attributes anywhere.
- Colour is never the only signal: choices have a ring or fill and a name, and signing in also enables the
  tools and changes the account button from outlined to filled.
- Every control works by keyboard and shows focus, including SVG links. Controls are 44 px, except that on
  narrow phones the colours shrink in width, to no less than 24 px.
- No page-level horizontal scrolling at 320 px.
- If the module cannot run, `.pen-note` says "Drawing isn't available in this browser." CSS hides it
  while `<html>` has `data-pen="ready"`, which the module sets when it starts. `<html>` survives in-place
  navigation, so this still holds after leaving the page and coming back.
