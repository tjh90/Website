# Quickstart: Validating Blackboard Photo Import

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

## The image can load OpenCV

```powershell
docker build -f build/Dockerfile --target website-run -t website:latest .
```

```powershell
docker run --rm website:latest python -c "import cv2; print(cv2.__version__, cv2.ximgproc.thinning)"
```

Expect a version and a function, not a missing-library error. CI runs the same check.

## Scenarios

Run `uv run website`, sign in at <http://127.0.0.1:8000/blackboard>, and keep a signed-out window open beside it.

| # | Do this | Expect |
|---|---|---|
| 1 | Look at the toolbar signed out | "Import a photo" is there, disabled |
| 2 | Import a real blackboard photo | Preview within 5 seconds; writing readable; blue is blue; smudges gone; both boards unchanged |
| 3 | Choose "Cancel" | Back at the board, unchanged |
| 4 | Import it again and choose "Replace board" | Signed-out window changes to the whole new drawing within 3 seconds |
| 5 | Erase one stroke, then draw over the import | Only that stroke goes; the new line has the usual thickness |
| 6 | Import a real photo of pen on paper | Every line readable, white on black |
| 7 | Import a photo taken with the phone on its side | Preview is the right way up |
| 8 | Import a text file renamed to `.jpg`, a cut-off JPEG, a blank wall, and a page of small print | Four different explanations; board unchanged |
| 9 | Preview in two tabs, then replace from the first | Told that the preview has expired; board unchanged |
| 10 | Turn off JavaScript and repeat 2 to 4 | Works, except that the signed-out window needs reloading |

## On the Raspberry Pi

With the Compose stack running on the Pi 4:

1. Import a 12-megapixel phone photo. Expect the preview within 5 seconds of the upload finishing (SC-004), and a moving progress bar until then.
2. Import a very detailed photo, then draw. Expect the change in another window within 3 seconds (SC-007).

## Behind Caddy

With the Compose stack running, import a file larger than 20 MB. Expect the "too large" message, not a connection
error ([R9](research.md#r9-uploading)).
