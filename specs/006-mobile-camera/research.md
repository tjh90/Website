# Research: Take a Photo for the Blackboard

Tests marked "spike" used throwaway code on 2026-12-22, in Playwright's Chromium and Firefox.

## R1. Opening the camera

- **Decision**: a second file field, "Take a photo", with `capture="environment"`. The existing field stays as "Choose a
  photo".
- **Rationale**: plain HTML that hands over to the phone's own camera app and works without JavaScript. One field cannot
  do both, because `capture` asks the browser to skip the gallery.
- **What sources say**: MDN describes `capture` as useful mainly on mobile, with desktops showing an ordinary file picker. The W3C
  specification says browsers *should* open the capture control, so it is a request, not a guarantee. The sources
  disagreed about iOS and Firefox for Android, so `quickstart.md` checks real phones.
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

## R4. Two file fields in one form

- **Decision**: fields `camera` and `photo`. The server takes whichever has a file, and refuses two.
- **Rationale**: an empty file field is still sent, so the server must allow two. Nothing clears
  one field when the other is used, and refusing is better than guessing which was meant.
- `required` goes from the existing field, since either will do. The server already explains when nothing was chosen.
- **Alternatives considered**: two forms, which would each need their own button and progress; a script to clear the other field.

## R5. Retaking instead of cropping

- **Decision**: no cropping on the page. Editors check the preview, and cancel and take another photo if they need to.
- **Rationale**: the owner's decision on 2026-12-22, after trying a version with cropping that did not work well enough. It is left
  for another feature.
- The page therefore asks editors to fill the picture with the area they want. Photos can still be cropped beforehand in the
  phone's own gallery and then chosen.

## R6. Testing

- Playwright fills file fields directly, so everything after the camera is tested as usual in Chromium and Firefox.
  Chromium's phone emulation, and a Firefox preference, cover which buttons are shown.
- Opening the camera, HEIC conversion and pages discarded while the camera is open need real phones.
