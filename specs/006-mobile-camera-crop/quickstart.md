# Quickstart: Validating Photo Taking and Cropping

Details are in the [contracts](contracts/) and [data model](data-model.md). Set up the site and sign-in as in
[004-public-blackboard's quickstart](../004-public-blackboard/quickstart.md).

## Automated checks

```powershell
mvn -f blackboard-pen/pom.xml package
```

```powershell
uv run pytest
```

```powershell
uv run pytest -m firefox --browser firefox
```

The other checks in `README.md` (lock file, Ruff, ty) must pass too.

## On a computer

Run `uv run website` and sign in at <http://127.0.0.1:8000/blackboard>.

| # | Do this | Expect |
|---|---|---|
| 1 | Open "Import a photo" | Only "Choose a photo" (both are acceptable on a touch laptop) |
| 2 | Choose a photo of a board with its frame showing | The whole photo, upright, with four corners |
| 3 | Drag each corner | Its two edges move, the opposite corner does not, and the sliders follow |
| 4 | Drag a corner past the opposite one, and off the photo | It stops |
| 5 | Set the crop with the keyboard only | The corners follow |
| 6 | Preview it | Only what was inside the crop |
| 7 | Import without touching the crop | The same drawing as before this feature |
| 8 | Draw on the board, going to and from the import page by its links | Drawing and cropping both still work |
| 9 | Turn off JavaScript and import | Works with the whole photo; the page says to crop first |

## On real phones

Use the deployed site over HTTPS, on an iPhone (Safari) and an Android phone (Chrome, and Firefox if possible). Do 1 to 3 as
soon as the button exists, **before building the crop**.

| # | Do this | Expect |
|---|---|---|
| 1 | Tap "Take a photo" | The rear camera opens at once |
| 2 | Take a picture and accept it, upright and then sideways | Back on the page; it is accepted, the right way up |
| 3 | Open the camera and back out | The page still works; "Choose a photo" opens the gallery |
| 4 | Crop with a finger, including corners at the photo's edges | The page does not scroll, and the phone does not go back |
| 5 | Turn the phone while cropping | Photo and area are kept |
| 6 | Time a whole import from opening the page | Under 90 seconds (SC-002) |

## On the Raspberry Pi

Import the same 12-megapixel photo whole and cropped to about half. Expect the second to take at most 1 second longer (SC-005).
