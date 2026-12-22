# Feature Specification: Take a Photo for the Blackboard

**Feature Branch**: `blackboard-direct-camera` (spec-kit feature id `006-mobile-camera`)

**Created**: 2026-12-22

**Status**: Draft

**Input**: User description: "The new photo conversion to blackboard content feature is working very well.
However, when using the website on mobile, it asks to upload a photo that has already been taken. Would it be
possible to open the camera app directly and use that?" Cropping on the page was also asked for, then left for
another feature: "I'm happy for users to take a picture, check the preview, and retake if they need to - with no
cropping at this stage."

This feature extends the photo import specified in
[005-blackboard-photo-import](../005-blackboard-photo-import/spec.md). "Editor", "photo" and "preview" have the
meanings given there, and all its rules still apply.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Take the photo from the import page (Priority: P1)

An editor standing at a physical blackboard opens the import page on their phone and chooses "Take a photo". The
phone's camera opens. They take the picture, accept it, and check the preview. If they are happy, they replace the
board. If not, they cancel and take another.

**Why this priority**: This is the whole feature. It saves leaving the website to take a photo and then finding it in
the gallery.

**Independent Test**: On an iPhone and an Android phone, choose "Take a photo", photograph a board, check the
preview, cancel, take a better one and replace the board with it, without opening another app by hand.

**Acceptance Scenarios**:

1. **Given** a signed-in editor on a phone whose browser may use the camera, **When** they choose "Take a photo",
   **Then** the camera is opened or offered, using the rear camera where the device allows that to be requested.
2. **Given** the camera is open, **When** the editor takes and accepts a picture, **Then** they return to the
   import page with that picture ready to preview.
3. **Given** a preview of a picture they took, **When** the editor is not satisfied, **Then** they can cancel,
   return to the import page and take another, and the board is unchanged.
4. **Given** the camera is open, **When** the editor backs out without taking a picture, **Then** they return to
   the import page, and can try again or choose an existing photo.
5. **Given** a signed-in editor on a phone, **When** they want to use a photo taken earlier, **Then** they can
   still choose one from the device.
6. **Given** an editor on a desktop computer, **When** they open the import page, **Then** choosing a file works
   as before and they are not offered a camera choice that would only open a file picker.

---

### Edge Cases

- **Camera permission refused, or no camera**: the editor can still choose an existing photo.
- **Phone's own photo format**: a picture taken through the page is accepted whichever format the phone normally
  saves in, or is refused with a message that says what to do instead.
- **Very large camera pictures**: a picture over the existing size limits is refused with the existing message.
- **Phone held sideways**: the picture is imported the way up that the editor saw it.
- **Both choices used**: if a picture is taken and another is chosen, the import is refused with a request to choose
  one, rather than guessing.
- **Website updated since the last visit**: a page is never shown with an older version's styles, which could reveal
  the camera choice on a computer.
- **Browser reloads after the camera closes**: some phones discard the page while the camera is open. The editor
  returns to a working import page, and the board is unchanged.
- **JavaScript disabled**: taking or choosing a photo and importing it still work.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: On phones and tablets, the import page MUST offer "Take a photo", which asks the device for its camera,
  and separately a way to choose an existing photo.
- **FR-002**: "Take a photo" MUST request the rear camera.
- **FR-003**: On devices that are not phones or tablets, the page MUST offer only the choice of an existing file.
- **FR-004**: A photo taken this way MUST be subject to the same checks, limits, privacy and access rules as an
  uploaded one.
- **FR-005**: An import with two photos MUST be refused with an explanation.
- **FR-006**: The page MUST say that the whole photo is used, so that editors fill the picture with the area they want
  or crop it beforehand.
- **FR-007**: Taking a photo MUST meet WCAG 2.2 AA in both themes, and MUST work without JavaScript.
- **FR-008**: After the website is updated, browsers MUST use the new version's styles and scripts with its pages.

### Key Entities

- **Photo** (extended): as in 005-blackboard-photo-import, now either taken from the page or chosen from the
  device. The two are treated alike, and which it was is not recorded.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On current phones, in a browser with permission to use the camera, the camera is open within two taps of
  the import page.
- **SC-002**: An editor importing for the first time can go from opening the import page on a phone, in front of a
  board, to a replaced board within 90 seconds, without leaving the website except for the camera itself.
- **SC-003**: 100% of photos taken with the phone upright or sideways appear the right way up in the preview.
- **SC-004**: 100% of cancelled and refused imports leave the board unchanged and no photo on the server.

## Assumptions

- The device's own camera app is used, as requested, not a live camera view built into the page. The editor
  therefore keeps the zoom, flash and focus that they are used to.
- A phone may not save a picture taken from the page, so trying again can mean taking it again.
- Whether the camera opens at once or is offered in a list is decided by the phone's browser. Some browsers first need
  the phone's permission to use the camera. The owner accepts this.
- "Phones and tablets" means devices used mainly by touch. A touch laptop may be classed either way,
  and showing both choices there is acceptable.
- Phones are represented by the current versions of Safari on iOS and of Chrome and Firefox on Android.

### Out of scope

Cropping or straightening on the page, which is left for another feature, a live viewfinder in the page, rotating the
photo by hand, adjusting brightness or colour, combining several photos, and changes to how marks are traced.

### Dependencies

- The upload, conversion, preview and replacement delivered by 005-blackboard-photo-import.
- Real iPhone and Android devices for checks by hand, because automated browser tests cannot operate a phone's
  camera app.
