# Page Contract: Take a Photo for the Blackboard

Changes to the upload page (`/blackboard/import`) in
[005-blackboard-photo-import](../../005-blackboard-photo-import/contracts/page-layout.md). The board and preview pages do
not change.

| Element | Notes |
|---|---|
| Instructions | Now ask editors to fill the picture with the area they want, or to crop it first, as the whole photo is used. |
| "Take a photo" | File field that asks for the rear camera. Only on devices whose main pointer is a finger or cannot hover. |
| "Choose a photo" | The existing file field, renamed. Always shown. |

## Rules

- Both are ordinary labelled file fields, described by the accepted formats and size. Neither is `required`, because either
  will do.
- "Take a photo" is `hidden` in the HTML and revealed by CSS, so that it stays hidden without the current styles.
- To retake a photo: "Cancel" on the preview, then "Import a photo" on the board.
- After a refusal the page starts afresh, without a photo.
- Works without JavaScript.
