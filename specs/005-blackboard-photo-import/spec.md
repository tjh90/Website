# Feature Specification: Blackboard Photo Import

**Feature Branch**: `claude/blackboard-photo-analysis-748a73` (spec-kit feature id `005-blackboard-photo-import`)

**Created**: 2026-12-22

**Status**: Draft

**Input**: User description: "Let approved Blackboard editors replace the whole virtual board with the
contents of a photo of a physical blackboard or a sheet of paper." The full description also set the rules
for uploading, conversion, stroke thickness, preview, replacement, limits and scope that are recorded below.

This feature extends the Blackboard specified in [004-public-blackboard](../004-public-blackboard/spec.md).
"Editor", "visitor", "item" and "palette colour" have the meanings given there.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Put a physical blackboard on the website (Priority: P1)

An editor photographs a physical blackboard, crops the photo to the part they want and uploads it. They see
a preview of the drawing made from it and, if they are happy, replace the board with it. Everyone then sees
the handwriting from the physical board on the virtual one.

**Why this priority**: This is the feature. The preview belongs to it because replacing the board cannot be
undone, so an unsatisfactory conversion must not destroy what is there.

**Independent Test**: With drawings on the board, import a sample blackboard photo, check the preview, replace
the board, and check in a second browser that only the imported drawing is shown and is readable.

**Acceptance Scenarios**:

1. **Given** a signed-in editor, **When** they choose to import a photo, **Then** they are asked to crop it to
   the area they want and to take it square-on, before they choose a file.
2. **Given** a photo of light writing on a blackboard, **When** the editor uploads it, **Then** they see a
   preview of the resulting drawing, and the board is unchanged for everyone.
3. **Given** a preview, **When** the editor looks at the choices, **Then** they see "Replace board" and
   "Cancel", and a warning that replacing removes everything on the board and cannot be undone.
4. **Given** a preview, **When** the editor chooses "Replace board", **Then** the board holds exactly what the
   preview showed and nothing from before.
5. **Given** a preview, **When** the editor chooses "Cancel", **Then** the board is unchanged and the preview
   is discarded.
6. **Given** a visitor has the board open, **When** an editor replaces it, **Then** the visitor's page changes
   from the old board to the complete new one without a reload, and never shows a mixture or part of either.
7. **Given** an imported drawing, **When** an editor erases one of its strokes or draws over it, **Then** it
   behaves like any other item.
8. **Given** anyone who is not a signed-in editor, **When** they try to upload a photo or replace the board by
   any means, **Then** it is refused and the board is unchanged.

---

### User Story 2 - Get a faithful, clean copy (Priority: P2)

The imported drawing looks like the original: the same handwriting in the same places, thick lines thick and
thin lines thin, in matching colours, without the smudges and glare of a real board.

**Why this priority**: Readable strokes are useful alone, but fidelity and cleanliness decide whether editors
are satisfied with the result or have to tidy it by hand.

**Independent Test**: Import sample photos with smudges, uneven lighting, several colours and different line
thicknesses, and compare each result with its photo.

**Acceptance Scenarios**:

1. **Given** a photo with thick and thin lines, **When** it is imported, **Then** the thick lines are visibly
   thicker than the thin ones, in proportion to the photo.
2. **Given** a photo with white and blue writing, **When** it is imported, **Then** the white writing is white
   and the blue writing is blue.
3. **Given** a blackboard with smudges, glare and chalk specks, **When** it is imported, **Then** smudges and
   glare do not appear, and few specks do.
4. **Given** a photo whose proportions differ from the board's, **When** it is imported, **Then** the whole
   photo is represented, unstretched, from the board's top-left corner, with any spare space on the right or at
   the bottom left empty.
5. **Given** drawings made before this feature was released, **When** anyone views the board afterwards,
   **Then** they are all present and look the same as before.
6. **Given** an editor draws by hand, **When** the stroke is finished, **Then** it has the same thickness as
   before this feature, and the toolbar offers no choice of thickness.

---

### User Story 3 - Put writing on paper on the website (Priority: P3)

An editor photographs pen on paper instead. The result has the board's usual dark background, with the
writing in light colours.

**Why this priority**: It widens what can be imported, but importing a blackboard is valuable without it.

**Independent Test**: Import a sample photo of black and coloured pen on white paper, without saying that it is
paper, and check the background and colours of the result.

**Acceptance Scenarios**:

1. **Given** a photo of dark pen on light paper, **When** the editor uploads it, **Then** it is recognised as
   such without their having to say so.
2. **Given** writing in black or grey pen, **When** it is imported, **Then** it is white on the black board.
3. **Given** writing in blue pen, **When** it is imported, **Then** it is the palette's blue on the black board.
4. **Given** a photo of paper with a soft shadow across it, **When** it is imported, **Then** the shadow does not
   appear as strokes.

---

### User Story 4 - Understand why a photo was refused (Priority: P3)

When a photo cannot be used, the editor is told why and what to try, and the board is untouched.

**Why this priority**: Bad photos are inevitable, but this matters only once good ones work.

**Independent Test**: Upload an unsupported file, a damaged one, an oversized one, a blank board and a photo
with too much detail; check each message and that the board is unchanged.

**Acceptance Scenarios**:

1. **Given** a file that is not a supported photo, is damaged or is too large, **When** the editor uploads it,
   **Then** it is refused with a message saying which of these is the problem and what is accepted.
2. **Given** a photo with no usable marks, **When** the editor uploads it, **Then** they are told that nothing
   was found, and no "Replace board" choice is offered.
3. **Given** a photo that would produce more items than the board can hold, **When** the editor uploads it,
   **Then** it is refused with an explanation and a suggestion to crop to a smaller area, and no partial result
   is offered.

---

### Edge Cases

- **Rotated photo**: a photo whose stored orientation says that it is rotated is imported the way up that the
  editor sees it on their device.
- **Misleading file**: a file whose name or declared type says it is a photo, but whose contents are not, is
  refused. So is a small file that unpacks to an enormous picture.
- **Board changes during a preview**: replacing still removes everything, including items added since the
  preview was made, as the warning says.
- **Two editors importing at once**: each sees only their own preview. If both replace the board, the later one
  stands, complete.
- **Sign-in expires or approval is withdrawn during a preview**: replacing is refused with the usual
  explanation and the board is unchanged.
- **Abandoned preview**: it expires. Trying to use it afterwards is refused with a request to upload again.
- **Replacing fails part-way**: the old board remains, complete, and the editor is told.
- **Submitting twice**: choosing "Replace board" twice does not duplicate items or remove later changes.
- **Editor is drawing when the board is replaced**: their stroke is not interrupted, and is added to the new
  board when finished.
- **Very long lines**: a traced line longer than one item can hold is divided into several, with no visible gap.
- **Dots**: a dot, such as that of an "i", is imported as a dot. Where it cannot be told from a speck it may be
  lost.
- **Lined or squared paper**: printed lines may be imported as strokes. Removing them is out of scope.
- **Surroundings left in the photo**: a frame, wall or table is treated as part of the drawing. The preview
  shows this, so the editor can cancel and crop again.
- **JavaScript disabled**: uploading, previewing, replacing and cancelling still work.

## Requirements *(mandatory)*

### Functional Requirements

#### Uploading

- **FR-001**: Editors MUST be able to import a photo from the Blackboard page. The server MUST check that the
  person is a signed-in editor, and that the request comes from the site itself, both when a photo is uploaded
  and when the board is replaced.
- **FR-002**: The toolbar MUST show the import control to everyone, disabled for people who are not signed-in
  editors, in keeping with FR-012 of 004-public-blackboard.
- **FR-003**: Before a file is chosen, the page MUST ask the editor to crop the photo to the area they want and
  to take it square-on, and MUST state the accepted formats and size.
- **FR-004**: JPEG, PNG and WebP photos of up to 20 MB and 50 megapixels MUST be accepted, judged by their
  contents. Anything else, and any damaged file, MUST be refused with a message saying why.
- **FR-005**: The orientation stored in a photo MUST be respected.
- **FR-006**: Photos MUST be used only to produce the drawing. They MUST NOT be published, sent to a third party
  or kept once they have been processed, whether or not processing succeeds.

#### Converting

- **FR-007**: Handwriting and drawings in the photo MUST be converted to ordinary board items that follow the
  shape and position of the original lines. Text MUST NOT be recognised or replaced with a font.
- **FR-008**: Light marks on a dark background and dark marks on a light background MUST both be supported, and
  MUST be told apart automatically.
- **FR-009**: The board's background MUST remain black whatever the photo's background.
- **FR-010**: Each item MUST have the palette colour nearest in hue to the original line. Black, grey and white
  lines MUST become white. Coloured lines MUST keep their hue, not take the opposite one.
- **FR-011**: Smudges, glare, uneven lighting, shadows, surface texture and small specks MUST be filtered out
  as far as possible, while deliberate small marks such as dots are kept where they can be told apart.
- **FR-012**: The whole photo MUST be scaled, without stretching or cropping, to the largest size that fits the
  board, and aligned to the board's top-left corner. Remaining space MUST be left empty.

#### Stroke thickness

- **FR-013**: Every item MUST have its own thickness, which scales with the board. An imported item's MUST be
  the typical thickness of the original line, scaled with the photo.
- **FR-014**: Strokes drawn by hand MUST keep the thickness they have today, and the page MUST NOT offer a
  choice of thickness.
- **FR-015**: Items already on the board when this feature is released MUST be kept and MUST look the same.

#### Previewing and replacing

- **FR-016**: The editor MUST be shown a preview that looks as the board would, with "Replace board" and
  "Cancel", and a warning that replacing removes everything on the board and cannot be undone. Nothing on the
  board may change before they choose "Replace board".
- **FR-017**: A preview MUST be available only to the editor who made it. It MUST be discarded when it is used,
  cancelled or replaced by another upload, and otherwise within 1 hour.
- **FR-018**: Replacing MUST remove every existing item and add every previewed one as a single change, which
  either succeeds completely or leaves the board as it was.
- **FR-019**: Visitors with the page open MUST see the replacement through the board's normal live updates.
- **FR-020**: Imported items MUST be erasable one by one, and MUST NOT record or show that they were imported or
  who imported them.
- **FR-021**: If no usable marks are found, the editor MUST be told so, and replacing MUST NOT be offered.

#### Limits

- **FR-022**: The board MUST hold at most 2,000 items. This supersedes the limit of 500 in FR-016 of
  004-public-blackboard; drawing by hand on a full board still removes the oldest item.
- **FR-023**: A photo that would produce more than 2,000 items MUST be refused with an explanation. Part of a
  drawing MUST NOT be left out silently.

#### Accessibility, privacy and robustness

- **FR-024**: Importing, previewing, replacing and cancelling MUST meet WCAG 2.2 AA in both themes, be possible
  by keyboard, and announce progress and results to assistive technology.
- **FR-025**: Importing MUST work without JavaScript.
- **FR-026**: The editor MUST be shown, from the moment they submit a photo until the
  result appears, that it is being processed. Viewing and drawing on the board MUST
  keep working for everyone meanwhile.
- **FR-027**: The About page's Blackboard statement MUST be updated to say how photos are used and that they are
  not kept.

### Key Entities

- **Item** (extended): as in 004-public-blackboard, now also with a thickness.
- **Photo**: a picture supplied by an editor. It exists only while it is being converted.
- **Preview**: the items produced from one photo, belonging to the editor who uploaded it, waiting to be used
  or discarded. It is not part of the board and visitors cannot see it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Across an agreed set of sample photos of large, clear handwriting, covering both blackboard and
  paper, a person who has not seen the photos can read at least 95% of the words in the imported drawings.
- **SC-002**: Across the same set, at least 95% of lines have the palette colour a person would choose as the
  nearest.
- **SC-003**: Across the same set, no smudge, glare or shadow is imported as a stroke, and stray specks make up
  no more than 10% of the items in any drawing.
- **SC-004**: For a typical phone photo (about 12 megapixels), the preview appears within 5 seconds of the
  upload finishing.
- **SC-005**: 100% of refused, failed, cancelled and abandoned imports leave the board unchanged.
- **SC-006**: 100% of attempts to upload or replace by people who are not signed-in editors are refused.
- **SC-007**: With 2,000 items and 20 simultaneous visitors, the page opens within 2 seconds, and a change made
  by one editor is seen by others within 3 seconds, on a typical connection.
- **SC-008**: 100% of items on the board before release are present and look the same afterwards.
- **SC-009**: No photo remains on the server once its preview has been shown or refused.
- **SC-010**: An editor importing for the first time can go from a cropped photo to a replaced board within
  1 minute, without instructions beyond those on the page.

## Assumptions

- Editors crop with their own device. Its document scanner, where it has one, also straightens the photo.
- Each item has a single thickness. A line that varies in thickness along its length is imported at its typical
  thickness. Very thick lines are limited to the width of an item's erasing target, and a solid filled area becomes
  lines, not a filled shape.
- The 50-megapixel limit and the 1-hour life of an unused preview are defaults chosen here, not requested.
- Limits are set for large, clear handwriting. Very small or dense writing may be hard to read or exceed the item
  limit.
- A whiteboard with dark pens should behave like paper, but is not a target of this feature.
- Some leftover specks are acceptable, because editors can erase them.
- Editors are trusted, as in 004-public-blackboard, so imported content is not moderated.

### Out of scope

Automatic cropping, perspective correction, text recognition, removing printed lines from paper, editing the
preview, undo, keeping or showing the original photo, and importing onto part of the board or alongside
existing items.

### Constraints agreed for planning

- **Hosting**: a Raspberry Pi 4 with a 64-bit system. SC-004 and SC-007 apply there.
- **Conversion**: OpenCV, through its Python bindings, on the site's own server. No AI model or external service.
- **Feasibility**: throwaway tests on 2026-12-22 converted a real blackboard photo and a real pen-on-paper photo to
  readable strokes in under a second each. The blackboard left a few specks. Dense small writing was not readable,
  and angled photos have not been tested.

### Dependencies

- The Blackboard, sign-in and live updates delivered by 004-public-blackboard.
- Sample photos for SC-001 to SC-003, generated by the tests. The owner's own photos are private, and are used only
  for checks by hand.
