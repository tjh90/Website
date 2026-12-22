# Quickstart: Validating Taking a Photo

Details are in the [contracts](contracts/). Set up the site and sign-in as in
[004-public-blackboard's quickstart](../004-public-blackboard/quickstart.md).

## Automated checks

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
| 2 | Import a photo | Works as before |
| 3 | Turn off JavaScript and repeat | The same |

## On real phones

Use the deployed site over HTTPS, on an iPhone (Safari) and an Android phone (Chrome and Firefox). Firefox needs Android's
Camera permission: Settings → Apps → Firefox → Permissions.

| # | Do this | Expect |
|---|---|---|
| 1 | Open "Import a photo" | "Take a photo" and "Choose a photo" |
| 2 | Tap the button under "Take a photo" | The rear camera opens, or in Firefox is offered in a list |
| 3 | Take a picture and preview it, upright and then sideways | Both are the right way up |
| 4 | Cancel the preview, then take another and replace the board | The board changes only then |
| 5 | Open the camera and back out | The page still works; "Choose a photo" opens the gallery |
| 6 | Time a whole import from opening the page | Under 90 seconds (SC-002) |
