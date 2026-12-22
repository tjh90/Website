# Research: Blackboard Photo Import

Tests marked "spike" used throwaway scripts on 2026-12-22, on the owner's PC (Windows, Python 3.15,
opencv-contrib-python-headless 5.1.0.95). None of that code is in the repository.

## R1. Tracing instead of an AI model

- **Decision**: trace marks with OpenCV on the server.
- **Rationale**: the board holds only strokes. Tracing keeps the real handwriting and layout, sends photos to
  nobody (FR-006) and costs nothing per photo.
- **Alternatives considered**: a vision model, which understands content but does not reproduce exact strokes, and
  would send photos to a third party; scikit-image, which has no Python 3.15 wheel.

## R2. Packages

| Package | Why | Licence |
|---|---|---|
| `opencv-contrib-python-headless` | Filtering, components, distance transform; `ximgproc.thinning` is only in contrib | Apache-2.0 |
| `pillow` | Reading files (R3) | MIT-CMU |
| `numpy` | Used directly, so declared directly | BSD-3-Clause and others, all permissive |

- All have wheels usable on Python 3.15 for 64-bit Linux, x86 and ARM. All are compatible with AGPL-3.0. None is an asset shown to
  visitors, so no credit is needed.
- The Linux OpenCV wheel needs only standard system libraries (`libstdc++`, `libz`, `libgcc_s` and glibc),
  which the slim base image should already have. **Not yet confirmed in the image**, as Docker was not running: CI
  must import `cv2` inside the built image.
- **Raspberry Pi**: the site runs on a Pi 4 with a 64-bit system, which it needs: there are no 32-bit ARM wheels.
- **Cost**: OpenCV adds 119 MB to the image on ARM, unpacked (209 MB on x86-64). The owner accepts this. About 40 MB
  of it is video and AV1 libraries that this feature never uses.
- **Smaller alternatives considered**:

| Option | Added on ARM | Why not now |
|---|---|---|
| Plain `opencv-python-headless`, with our own thinning | 93 MB | Saves 26 MB for more bespoke code |
| OpenCV compiled with only the needed modules | roughly 10–25 MB (estimate) | A long C++ build to maintain and repeat for updates |
| A C++ program linked with OpenCV, run from Python | roughly 5–15 MB (estimate) | As above, plus a second language, which constitution I does not allow, and passing data between processes |
| Pillow and NumPy only | about 0 beyond those two | Components, distance transform and thinning would all be bespoke, and slow on a Pi |
| scikit-image | | No Python 3.15 wheel, and needs SciPy |

## R3. Reading photos safely

- **Decision**: read files with Pillow, allowing only JPEG, PNG and WebP. Check the pixel count from the header before
  decoding, apply the stored orientation, flatten transparency onto white, then hand OpenCV an array.
- **Rationale**: Pillow reads the size without decoding, reports truncated files as errors, and can decode large
  JPEGs at reduced size. OpenCV's own reader accepts many more formats, and can return a partial picture for a
  damaged JPEG.
- **Alternatives considered**: `cv2.imdecode` alone.

## R4. Conversion pipeline

- **Decision**: these steps, at twice board resolution (at most 2400 × 1800):
  1. Estimate the background of each channel: blur, shrink, median filter over about 240 board units, enlarge.
  2. Decide the polarity: whichever of "lighter than background" and "darker than background" has clearly more
     strong pixels; if neither, the background's own brightness.
  3. Measure contrast. Blackboard: brightness minus background. Paper: fraction of the background's light
     absorbed, which cancels shadows.
  4. Two-level threshold from Otsu's method: keep faint marks only if joined to strong ones.
  5. Close small gaps and smooth edges.
  6. Drop marks that run along the edge of the photo, and specks. Keep a small mark only if it is near a large one **and has the same palette colour**.
  7. Thin to centre lines, trace them into paths, remove short spurs, and join the straightest pairs at junctions.
  8. For each path: thickness from the distance transform (median), colour from hue (R5), smoothing, then
     simplification to whole board units.
- **Rationale**: tested on the owner's two photos and on generated paper photos with a gradient, soft shadow and ruled
  lines.

| Photo | Result | Strokes | Time |
|---|---|---|---|
| Blackboard, two colours, smudged | Readable, colours and thicknesses right, a few specks | 41–52 | 0.8 s |
| Pen on paper, faint and dark lines | Every line readable | 65 | 0.4 s |
| Generated: ruled, shadow, four inks | Readable, no shadow or ruled lines; some dots and crossbars lost | 66 | 0.9 s |
| Generated: 26 dense lines, 12 megapixels | Not readable: letters clogged | 985 | 1.2 s |
| Generated: blank | Nothing found | 0 | 0.4 s |

- **Findings to carry into implementation**:
  - **Blackboard and paper need different thresholds.** Thresholds of 0.8 and 0.5 × Otsu recovered faint pen lines that
    1.0 and 0.6 dropped, but on the blackboard they let a smudge through as a line (against SC-003).
  - Closing with a 9-pixel shape clogs small letters; 5 pixels was better.
  - The same-colour rule removed purple specks near white writing and kept the dot of a real "i", but
    keeps specks that match the writing beside them.
  - Removing spurs up to 1.3 × half the thickness also removes short crossbars, such as half of a "t".
  - The background window must be wide. At 120 board units, thick lettering filled most of it, was taken for
    background and fell apart; 240 fixed that. Neither real photo showed this, but a generated one did (R14).
  - With the wider window, a dark sliver at the edge of the paper photo became a long line, hence the edge rule in
    step 6. The rule removed it, and kept writing that runs off the edge.
  - **A blackboard with only smears needs a floor.** Its automatic threshold fell to 25 of 255, so smears were traced.
    Clear chalk measured about 85, so nothing below 45 now counts on a blackboard (30 on paper).
  - As built, on the PC: the blackboard photo gives 42 strokes and the paper photo 63, in about 1 s and 0.5 s. A generated
    board photographed at an angle kept 95% of its writing.
  - Contrast ratios must be computed in floating point. A 16-bit overflow turned thick lines into outlines.
- **Alternatives considered**: tracing outlines and filling them (faithful, but not strokes, and not a line that the
  board can hold); a single fixed threshold (fails with uneven light).

## R5. Colours

- **Decision**: convert the median colour of a path to a hue and take the nearest palette hue. Below a small
  colourfulness limit the path is white. For paper, first divide by the background, which removes the colour of the
  light.
- **Rationale**: black, grey and white become white, and blue ink becomes the palette's blue (FR-010). Correct for
  every line of both real photos, and for black, blue, red and pencil in the generated ones.

## R6. Thickness on the page without inline styles

- **Decision**: a `stroke-width` attribute on the item's `<g>`, only when it differs from the pen's 6 units. In CSS,
  move the default from the `polyline` rule to `.board-layer`, and set 40 on `.hit`.
- **Rationale**: the CSP forbids `style` attributes but not SVG attributes. An attribute is overridden by any CSS rule on
  the same element, so today's `polyline` rule has to go. Spike under a strict CSP, Chromium and Firefox: 6 by default,
  13 when set, and 40 for both hit areas. The drawing module needs no change, because its lines inherit the default.
- **Limit**: thickness is 1–40 units, so a line is never wider than its hit area.
- **Alternatives considered**: a CSS class for each thickness.

## R7. Erasing among many small strokes

- **Decision**: put imported strokes on the board longest first.
- **Rationale**: hit areas are 40 units wide and the topmost wins. Short strokes, dots and specks, which editors
  are most likely to erase, would otherwise be covered by longer neighbours.
- **Alternatives considered**: narrower hit areas for imported strokes, which are harder to hit on a phone.

## R8. Board limit of 2,000

- **Decision**: raise `MAX_ITEMS` to 2,000. Keep the shared rendering and 2-second polling.
- **Rationale**: spike with the existing scale test, 2,000 items of 80 points and 20 watchers: opened in 0.6 s the first
  time and 0.1 s after, and changes were seen in 2.4 s. Both meet SC-007 on the PC, the second with little to spare. The
  Raspberry Pi has not been measured.

## R9. Uploading

- **Decision**: an ordinary multipart form. The route takes the raw request and, in order, checks the site, the
  editor and `Content-Length`, and only then reads the form. A missing length is refused.
- **Rationale**: FastAPI reads a declared form before running a route's dependencies, so declaring the file as a
  parameter would let anyone fill the disk. The server enforces the declared length, so checking it is enough.
- Spike: refusing a 45 MB upload without reading it still showed the message, in Chromium and Firefox. **Not tested
  through Caddy**, so `quickstart.md` checks it.
- Uploads above 1 MB pass through an unnamed temporary file. The form is closed in every case, which deletes it.
- **Alternatives considered**: a Caddy body limit, which cannot give a helpful message.

## R10. Running the conversion

- **Decision**: a worker thread, one conversion at a time; others wait their turn.
- **Rationale**: conversions took about a second. OpenCV releases Python's global lock, and the pure Python part was
  at most 0.3 s on the PC, during which other requests still get turns. One at a time bounds memory: a 50-megapixel PNG takes
  about 150 MB to decode.
- **On the Raspberry Pi**: not measured. On the PC the blackboard photo took 0.65 s with four threads and 1.05 s with
  one. A Pi may be several times slower, close to the 5 seconds of SC-004. If it is too slow, work at 1.5 times
  board resolution instead of 2.
- A picture with far more line segments than the board could hold is refused before the slow steps.
- **Alternatives considered**: a process pool or task queue, which is more machinery than a small site needs
  (constitution V).

## R11. Keeping previews

- **Decision**: in memory, keyed by a random token, with the editor's address and one preview per editor. A timer
  discards each after an hour. Only strokes are kept, never the photo.
- **Rationale**: the site runs as one process. A restart loses previews, and the editor is asked to upload again.
- The token matters: with two tabs open, "Replace board" must use the drawing shown in that tab or be refused.
- "Replace board" takes the preview out before writing, so a second click finds nothing. If writing fails it is put
  back.
- **Alternatives considered**: SQLite (needs cleaning up); sending the strokes back in a hidden field (large, and must be
  validated again).

## R12. Changing the database

- **Decision**: when opening the board, in one immediate transaction, add
  `thickness INTEGER NOT NULL DEFAULT 6` to `stroke` if it is missing.
- **Rationale**: existing drawings keep their data and get the thickness they are drawn with today (FR-015). SQLite does
  this without rewriting the table.
- **Rolling back**: the current release reads every column by position, so it cannot open a changed database. The owner
  accepts losing the drawings in that case, so the README does not mention it. New code names its columns.
- **Alternatives considered**: a migration tool, for one column; starting with an empty board, which would need
  about as much code as keeping it.

## R13. Pages

- **Decision**: a separate page to upload and another to preview, using plain forms and redirects. The site's existing
  htmx boosting shows progress; without JavaScript the same forms still work. The vendored htmx sends files when a form's
  `enctype` is multipart, and shows refusals as well as successes, so neither needs extra code.
- **Progress**: an indeterminate `<progress>` bar in the form, shown by CSS while htmx marks the form `htmx-request`. It is
  native HTML that the browser animates, so it needs no script. It covers uploading as well as tracing.
- **Timeout**: htmx gives up after 60 seconds by default, which a 20 MB upload on a slow connection can exceed. This
  form needs a longer limit (5 minutes).
- **Rationale**: FR-025, and no risk of an upload disturbing a drawing in progress on the board.
- **Alternatives considered**: a dialog on the board page. A bar showing real progress: the upload would have to become a
  background job that the page asks about repeatedly, which is not worth it for a few seconds. Reconsider it if tracing
  on the Raspberry Pi takes more than about 10 seconds.

## R14. Sample photos

- **Decision**: a test helper generates photos from a fixed seed when the tests run. No photo is committed. The owner's
  two photos stay private and are used only for checks by hand.
- **Contents**: words in the site's own Rock Salt handwriting font, slightly warped, then
  - blackboard: chalk grain, glare, wiped smears and coloured specks
  - paper: uneven ink, texture, stains, a soft shadow and, optionally, ruled lines
- **Rationale**: the photos are realistic enough to have exposed a fault that the real ones did not (R4). The exact
  marks are known, so tests can measure how much writing is kept, what is added and which colours are right, without
  a person judging them. Nothing binary or private goes into the public repository.
- **Limits**: Rock Salt has only capitals, so dots must come from "!" and ":" or be drawn. Generated photos do
  not replace trying a few real ones.
- **Alternatives considered**: publishing the owner's photos; stock photos, whose licences and contents need checking.
