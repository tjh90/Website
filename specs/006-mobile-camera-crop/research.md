# Research: Take and Crop Blackboard Photos

Tests marked "spike" used throwaway code on 2026-12-22, on the owner's PC (Windows, TeaVM 0.17.1, Playwright's Chromium and
Firefox). None of that code is in the repository. No real phone has been tried yet.

## R1. Opening the camera

- **Decision**: a second file field, "Take a photo", with `capture="environment"`. The existing field stays as "Choose a
  photo".
- **Rationale**: plain HTML that hands over to the phone's own camera app and works without JavaScript. One field cannot
  do both, because `capture` asks the browser to skip the gallery.
- **What sources say**: MDN describes `capture` as useful mainly on mobile, with desktops showing an ordinary file picker. The W3C
  specification says browsers *should* open the capture control, so it is a request, not a guarantee. The sources
  disagreed about iOS and Firefox for Android, so `quickstart.md` checks real phones **before the crop is built**.
- **Tried by the owner, 2026-12-22, Firefox on a phone**: both fields open the photo selector, and the camera never opens.
  Assuming Android, this is a fault in Firefox, not the page. Its
  [`FilePicker.kt`](https://github.com/mozilla-firefox/firefox/blob/release/mobile/android/android-components/components/feature/prompts/src/main/java/mozilla/components/feature/prompts/file/FilePicker.kt)
  recognises the request, but then calls `buildIntent`, which does nothing for images, instead of `buildCaptureIntent`. It is the
  same in the release (162.0.3), beta and development versions. Reading on, both fields should offer the camera in a list
  if Firefox has Android's Camera permission, and only the photo selector if it is refused. No change to the HTML can avoid this.
  The owner then allowed Firefox the Camera permission, which fixed it, and accepts this.
- **Not tried yet**: Chrome on Android, Safari on an iPhone.
- **Alternatives considered**: `getUserMedia`, a live view in the page. It needs a permission, much more script and our own
  shutter button, and loses the camera app's focus, zoom and flash.

## R2. Accepted types on both fields

- **Decision**: keep `accept="image/jpeg,image/png,image/webp"` on both.
- **Rationale**: WebKit's bug reports say that iOS converts its HEIC photos to JPEG when JPEG is listed and `image/*` and HEIC
  are not. `image/*` can let HEIC through, which the server refuses.
- **Alternatives considered**: `image/*`, common in examples; accepting HEIC, which needs another decoder.

Sources for R1 and R2: [MDN: capture](https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/capture),
[W3C: HTML Media Capture](https://w3c.github.io/html-media-capture/),
[WebKit 273444](https://bugs.webkit.org/show_bug.cgi?id=273444), [WebKit 303803](https://bugs.webkit.org/show_bug.cgi?id=303803),
[Mozilla 1553603](https://bugzilla.mozilla.org/show_bug.cgi?id=1553603).

## R3. Showing the camera button only on phones and tablets

- **Decision**: hidden by default, shown by CSS under `@media (pointer: coarse), (hover: none)`.
- **Rationale**: this asks whether the *main* pointing device is a finger, so a laptop with a trackpad does not match even if
  it also has a touchscreen, in the usual case. No script or guessing from the browser's name. Spike: true for Playwright's
  iPhone 15 and Pixel 7, false on desktop in both browsers.
- **Found by the owner, 2026-12-22**: the button appeared on a desktop. Reproduced in both browsers: static files had no
  `Cache-Control`, so browsers paired the new page with a stylesheet saved before the update. The field is now also `hidden` in the
  HTML, which that stylesheet cannot undo, and browsers check static files for updates each time (`no-cache`).
- **Found by the owner, 2026-12-22**: the button was missing in Firefox on an Android phone. Firefox's
  [`GeckoAppShell`](https://github.com/mozilla-firefox/firefox/blob/release/mobile/android/geckoview/src/main/java/org/mozilla/gecko/GeckoAppShell.java)
  calls a touchscreen that also takes a stylus `fine`, never `coarse`, but still unable to hover. That is probably the cause, though
  not confirmed on the phone. Either answer now shows the button.
- A wrong answer does no harm: the owner accepts both buttons on a laptop, and "Choose a photo" is always there.
- **Alternatives considered**: `any-pointer: coarse`, which matches touch laptops; requiring `hover: none` as well
  as `coarse`, which some phones are reported to get wrong; reading the user agent.

## R4. Where the photo is while it is being cropped

- **Decision**: it stays on the device. The page shows the chosen file from a `blob:` address, and the photo is uploaded
  once, with the crop area, when the editor presses "Preview".
- **Rationale**: the server never holds a photo while waiting for someone (FR-010, FR-011), cropping starts at once
  instead of after an upload, and there is still one upload and one progress bar.
- **Cost 1, security policy**: `img-src` becomes `'self' blob:`. Spike: without it both browsers block the photo; with it a
  12-megapixel photo appeared in 0.6–0.8 s. Only the site's own scripts can create `blob:` addresses, and this permits
  images only, so the added risk is very small. It must apply to **every page**, because in-place navigation keeps the policy of the
  page that was loaded first.
- **Cost 2, constitution**: Principle II lets the Java module handle pointer input, not files. See the amendment in
  [plan.md](plan.md#constitution-amendment).
- The address is released as soon as the picture has loaded.
- **Alternatives considered**: upload first and crop on a second page. It needs neither change, but the server must hold
  photos of up to 20 MB with a timer, and there are two waits. `data:` addresses need the same kind of policy change
  and more memory. Cropping in the browser and uploading only that part would recompress the photo and move work out of Python.

## R5. Crop controls

- **Decision**: four native sliders, "Left edge", "Top edge", "Right edge" and "Bottom edge", **are** the form fields. The
  corners are drawn over the photo as SVG, and dragging one sets its two sliders.
- **Rationale**: one source of truth, submitted by the form itself. Native sliders already work by keyboard, by tapping
  without dragging, and with screen readers (FR-012), so none of that has to be written. The corners are then an extra for
  pointers, hidden from assistive technology like the board's drawing layer.
- Values are percentages of the photo as seen, in steps of 0.5. The area is at least 5% each way, which also stops
  corners crossing.
- SVG accepts percentages for positions, so nothing needs an inline style, which the policy forbids. Spike: correct in both
  browsers, and corners stay round whatever the photo's shape.
- **Found while building**: the corners are HTML elements over the SVG, not part of it. Chromium ignored `touch-action` on shapes
  inside an SVG, so the page scrolled while a corner was dragged. Text selection and dragging of the photo also have to be turned
  off, because they ended a drag after its first step.
- **Alternatives considered**: focusable corners with our own key handling, which needs more code and has no standard
  two-dimensional role; a JavaScript cropping library, which would be another dependency and often relies on inline styles.

## R6. Sharing the pointer code

- **Decision**: take two parts out of `Pen` and `Board`:
  - `Drag`: follows one mouse, finger or stylus from press to release, including capture, ignoring other fingers, and Firefox's
    missing release outside the window
  - `Position`: where a pointer is, as a fraction of an element each way
- `Pen` keeps lines, colours and sending. `Board` scales a `Position` to 1200 × 900. `Crop` turns one into slider values.
- **One compiled module**, `pen.js`, started by a new `Main` class. It listens on the document, so it does not matter which
  page loaded it: a module runs only once, and in-place navigation between the board and the import page would otherwise leave
  the second page without its controls.
- The folder, `pen.js` and `data-pen` keep their names, so the Docker build and CI do not change.
- **Bindings**: TeaVM provides chosen files and images, but not `URL.createObjectURL`. Spike: a small `@JSClass` declaration
  supplies it, with no JavaScript, and the module grows from 18.9 KB to 20.6 KB with a basic crop.
  As built it is 26 KB (10 KB compressed). It counts in whole slider steps, because parsing decimals in TeaVM added 50 KB.
- **Alternatives considered**: two compiled modules, which duplicate TeaVM's runtime and the build.

## R7. Cropping on the server

- **Decision**: `read_photo` takes an optional crop area. It decodes, turns the photo upright, crops, then scales to the
  tracing size. The tracing code does not change.
- **Rationale**: browsers show photos upright, so percentages apply after turning (spike: a photo stored on its side was
  shown and measured upright). Scaling after cropping gives a small area more detail than before.
- JPEGs are decoded at reduced size when possible. The reduction must allow for the crop, or a small area would be blurred.
- The whole photo follows exactly today's path, so its drawing is identical (SC-004).
- **Time**: spike, 12-megapixel JPEG: 0.13 s whole, 0.09–0.11 s for crops of 75%, 50% and 25%. The Raspberry Pi has not been
  measured.

## R8. Two file fields in one form

- **Decision**: fields `camera` and `photo`. Choosing in one clears the other. The server takes whichever has a file, and
  refuses two.
- **Rationale**: an empty file field is still sent, so the server must allow two. Without JavaScript nothing clears the
  other field, and refusing is better than guessing which was meant.
- `required` goes from the existing field, since either will do. The server already explains when nothing was chosen.
- **Alternatives considered**: two forms, which would each need crop controls and progress.

## R9. Restored and unreadable photos

- **Decision**: `autocomplete="off"` on the form, so that reloading or going back does not restore sliders without
  their photo. When it starts, the module also checks for a photo chosen before it was ready.
- If the browser cannot show the file, the crop stays hidden and says so. The photo can still be sent, and the server
  gives the real reason.

## R10. Testing

- Playwright fills file fields directly, so everything after the camera is tested as usual in Chromium and Firefox.
  Chromium's phone emulation covers which buttons are shown.
- Opening the camera, HEIC conversion and pages discarded while the camera is open need real phones.
