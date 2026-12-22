# Feature Specification: Take and Crop Blackboard Photos

**Feature Branch**: `claude/mobile-camera-photo-conversion-fbaf5e` (spec-kit feature id `006-mobile-camera-crop`)

**Created**: 2026-12-22

**Status**: Draft

**Input**: User description: "The new photo conversion to blackboard content feature is working very well.
However, when using the website on mobile, it asks to upload a photo that has already been taken. Would it be
possible to open the camera app directly and use that? We might have to handle the cropping too - is that
possible?"

This feature extends the photo import specified in
[005-blackboard-photo-import](../005-blackboard-photo-import/spec.md). "Editor", "photo" and "preview" have the
meanings given there. Its rules still apply except where this document says otherwise.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Take the photo from the import page (Priority: P1)

An editor standing at a physical blackboard opens the import page on their phone and chooses "Take a photo". The
phone's camera opens straight away. They take the picture, accept it, and carry on with the import without
visiting their photo gallery.

**Why this priority**: This is the request. It is useful even without cropping, because the editor can fill the
frame with the board.

**Independent Test**: On an iPhone and an Android phone, choose "Take a photo", photograph a board and import it
without opening another app by hand.

**Acceptance Scenarios**:

1. **Given** a signed-in editor on a phone, **When** they choose "Take a photo", **Then** the device's camera
   opens directly, using the rear camera where the device allows that to be requested.
2. **Given** the camera is open, **When** the editor takes and accepts a picture, **Then** they return to the
   import page with that picture ready to use.
3. **Given** the camera is open, **When** the editor backs out without taking a picture, **Then** they return to
   the import page, and can try again or choose an existing photo.
4. **Given** a signed-in editor on a phone, **When** they want to use a photo taken earlier, **Then** they can
   still choose one from the device.
5. **Given** an editor on a desktop computer, **When** they open the import page, **Then** choosing a file works
   as before and they are not offered a camera choice that would only open a file picker.

---

### User Story 2 - Crop the photo on the page (Priority: P2)

After taking or choosing a photo, the editor sees it on the page and marks the part they want. Only that part is
turned into a drawing, so the frame, wall and table around it do not appear on the board.

**Why this priority**: A picture straight from the camera has not been cropped, and everything left in it is
treated as part of the drawing. Without this step, editors must either frame the shot perfectly or go back to
their gallery to crop, which defeats Story 1.

**Independent Test**: Import a sample photo of a board with a visible frame and wall, crop to the board's
surface, and check that the preview contains the writing and nothing from outside the crop.

**Acceptance Scenarios**:

1. **Given** an editor has taken or chosen a photo, **When** it is ready, **Then** they see it the right way up,
   with a crop area that initially covers the whole photo.
2. **Given** the photo is shown, **When** the editor adjusts the crop area by touch, mouse or keyboard, **Then**
   the area to be used is clearly distinguished from the area to be left out.
3. **Given** a crop area, **When** the editor continues, **Then** the preview contains only marks from inside it,
   scaled to fit the board as a whole photo is today.
4. **Given** an editor is happy with the whole photo, **When** they continue without adjusting anything, **Then**
   the whole photo is used.
5. **Given** the photo is shown, **When** the editor moves the top-left corner, **Then** the top and left edges
   move with it, and the bottom-right corner stays where it is. The other corners behave likewise.
6. **Given** the photo is shown, **When** the editor decides against it, **Then** they can take or choose another
   one, or cancel, and the board is unchanged.

---

### Edge Cases

- **Camera permission refused, or no camera**: the editor can still choose an existing photo.
- **Phone's own photo format**: a picture taken through the page is accepted whichever format the phone normally
  saves in, or is refused with a message that says what to do instead.
- **Very large camera pictures**: a picture over the existing size limits is refused with the existing message.
- **Rotated pictures**: the crop applies to the photo as the editor saw it, whichever way the phone was held.
- **Phone rotated while cropping**: the photo and the chosen area are kept.
- **Tiny crop**: the area cannot be made so small that it is unusable or its controls overlap.
- **Crop area at the photo's edge**: its controls remain reachable and do not trigger scrolling or the
  device's own edge gestures more than can be avoided.
- **Altered crop values**: a crop area that is missing, malformed or outside the photo is never trusted. It is
  refused or limited to the photo.
- **Browser reloads after the camera closes**: some phones discard the page while the camera is open. The editor
  returns to a working import page, and the board is unchanged.
- **JavaScript disabled**: taking or choosing a photo and importing it still work. On-page cropping may be
  unavailable, in which case the whole photo is used and the page says so.

## Requirements *(mandatory)*

### Functional Requirements

#### Taking a photo

- **FR-001**: On phones and tablets, the import page MUST offer "Take a photo", which opens the device's camera
  directly, and separately a way to choose an existing photo.
- **FR-002**: "Take a photo" MUST request the rear camera.
- **FR-003**: On devices that are not phones or tablets, the page MUST offer only the choice of an existing file.
- **FR-004**: A photo taken this way MUST be subject to the same checks, limits and access rules as an uploaded
  one.

#### Cropping

- **FR-005**: After a photo is taken or chosen, on any device, the editor MUST be able to see it and set the area
  to use before it is converted.
- **FR-006**: The crop area MUST be an upright rectangle with four movable corners. Moving a corner MUST move the
  two edges that meet there, so that the area stays a rectangle, while the opposite corner stays where it is. A
  corner MUST NOT be movable past the opposite one or outside the photo.
- **FR-007**: The crop area MUST start as the whole photo, and using the whole photo MUST need no adjustment.
- **FR-008**: Nothing outside the crop area may appear in the drawing. The cropped area MUST then be treated as
  the whole photo is in FR-012 of 005-blackboard-photo-import.
- **FR-009**: The server MUST check the crop area and MUST NOT rely on the page to have done so.
- **FR-010**: If the result is unsatisfactory or is refused for having too much detail, the editor MUST be able to
  start again by taking or choosing a photo. The site MUST NOT keep the earlier photo for this purpose.

#### Privacy, accessibility and robustness

- **FR-011**: Photos MUST still be used only to produce the drawing. A photo, including any part cropped away,
  MUST NOT remain on the server once an import is cancelled or abandoned.
- **FR-012**: Taking and cropping MUST meet WCAG 2.2 AA in both themes. The crop MUST be adjustable by keyboard
  and without dragging, and its state MUST be available to assistive technology.
- **FR-013**: Importing MUST still work without JavaScript, although cropping on the page may then be
  unavailable.
- **FR-014**: The page's instructions MUST be updated to describe taking and cropping on the page, and MUST no
  longer tell editors to crop beforehand unless on-page cropping is unavailable. They MUST still ask for a photo
  taken square-on, because cropping does not straighten it. This supersedes FR-003 of
  005-blackboard-photo-import; accepted formats and sizes MUST still be stated.
- **FR-015**: The About page's statement on photos MUST remain accurate.

### Key Entities

- **Photo** (extended): as in 005-blackboard-photo-import, now either taken from the page or chosen from the
  device.
- **Crop area**: the part of a photo that the editor wants, relative to the photo as they see it. It exists only
  until the photo is converted.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On current iPhones and Android phones, the camera is open after one tap on "Take a photo".
- **SC-002**: An editor importing for the first time can go from opening the import page on a phone, in front of a
  board, to a replaced board within 90 seconds, without leaving the website except for the camera itself.
- **SC-003**: Across the sample photos with surroundings, no mark from outside the crop area appears in the
  imported drawing.
- **SC-004**: Importing an uncropped photo gives the same drawing as it did before this feature.
- **SC-005**: Cropping adds no more than 1 second to the time from the end of the upload to the preview, for a
  typical phone photo.
- **SC-006**: 100% of cancelled, refused and abandoned imports leave the board unchanged and no photo on the
  server.
- **SC-007**: Every step can be completed by keyboard alone, and by touch without dragging.

## Assumptions

- The device's own camera app is used, as requested, not a live camera view built into the page. The editor
  therefore keeps the zoom, flash and focus that they are used to.
- Whether a picture taken this way is also saved to the gallery is decided by the phone, not the website.
- Cropping is offered for chosen photos and on desktop too, not only for camera pictures, as this is one
  consistent flow.
- "Phones and tablets" means devices used mainly by touch. A touch laptop may be classed either way,
  and showing both choices there is acceptable.
- A phone may not save a picture taken from the page, so starting again can mean taking it again. The owner accepts
  this in return for not keeping photos.
- Phones are represented by the current versions of Safari on iOS and of Chrome and Firefox on Android.

### Out of scope

Straightening a photo taken at an angle, crop shapes other than an upright rectangle, returning to an earlier
photo to crop it differently, a live viewfinder in the page, finding the board's edges automatically, rotating
the photo by hand, adjusting brightness or colour, combining several photos, and changes to how marks are traced.

### Constraints agreed for planning

- **Shared pointer handling**: the Blackboard's drawing module already follows a mouse, finger or stylus and finds its
  position within an element. That part should be made general and used for both drawing and cropping, rather than
  written twice. Drawing on the board must behave as it does now.

### Dependencies

- The upload, conversion, preview and replacement delivered by 005-blackboard-photo-import.
- Real iPhone and Android devices for checks by hand, because automated browser tests cannot operate a phone's
  camera app.
