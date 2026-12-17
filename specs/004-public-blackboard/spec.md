# Feature Specification: Public Blackboard

**Feature Branch**: `claude/speckit-public-blackboard-c714e0` (spec-kit feature id `004-public-blackboard`)

**Created**: 2026-12-17

**Status**: Draft

**Input**: User description: "page on the website that functions as a public blackboard where anybody who goes to the site can add, remove, modify items on the blackboard. I'd like there to be the option to write with freehand tools and also to type in text with a keyboard. It would also be good to have different color options so the user can select different colors for different bits of text or for different things they've freehand drawn. The background should be black. The default color should be white. Is there any way to accomplish this without JavaScript? Could we use some kind of WebAssembly thing?"

## Clarifications

### Session 2026-12-17

- Q: How should freehand drawing be delivered, given that the constitution forbids hand-written
  JavaScript? → A: Written in Java and compiled to JavaScript with TeaVM, accepting the second
  language and toolchain. WebAssembly was the first choice, but TeaVM's WebAssembly runtime (0.17.0)
  only starts if the page allows `unsafe-eval`, which would weaken the site's security policy.
- Q: What controls should there be over unwanted content? → A: Only people approved in advance can
  edit. They sign in with Google (OpenID Connect, using Authlib), so the site stores no passwords.
  Everyone else can view the board.
- Q: Where is the Java compiled? → A: In a separate Maven step run on the owner's machine, not in a
  Docker build stage.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Type a message on the shared board (Priority: P1)

An editor opens the Blackboard page, sees what other people have left there, picks a spot, types a
short message and adds it. It appears in white on the black board, and everyone who opens the page
afterwards sees it too.

**Why this priority**: It is the smallest version that is a public blackboard: shared, lasting and
visible to all. It also works on every device and input method.

**Independent Test**: Add text in one browser, open the page in a second browser with no shared
state, and check the text appears in the same place and colour.

**Acceptance Scenarios**:

1. **Given** an empty board, **When** a signed-in editor opens the page, **Then** they see a black
   board, the tools, and white selected as the colour.
2. **Given** the text tool is selected, **When** the editor chooses a spot, types a message and
   confirms, **Then** the message appears at that spot in the selected colour.
3. **Given** an editor has added text, **When** any visitor opens the page, **Then** they see the
   same text at the same position on the board.
4. **Given** an editor and a visitor who is not signed in both have the board open, **When** the
   editor adds an item, **Then** it appears for the visitor without them reloading the page.
5. **Given** the editor has entered only spaces or nothing, **When** they confirm, **Then** nothing
   is added.
6. **Given** a message containing markup or code, **When** it is added, **Then** it is shown exactly
   as typed and has no other effect.

---

### User Story 2 - Sign in to edit (Priority: P1)

Anyone can look at the board, but only people the site owner has approved can change it. An approved
person chooses "Sign in", signs in with their Google account and returns to the board with the tools
available.

**Why this priority**: It is what keeps unwanted content off a site published under the owner's name,
so Story 1 MUST NOT be released without it.

**Independent Test**: Visit the board signed out, as an approved account and as an unapproved account,
and check what each can see and do, including sending changes directly to the server.

**Acceptance Scenarios**:

1. **Given** a visitor who is not signed in, **When** they open the page, **Then** they see the board
   and a "Sign in" control, but no editing tools.
2. **Given** an approved person, **When** they sign in with Google, **Then** they return to the board
   with the tools available.
3. **Given** a person who is not approved, **When** they sign in with Google, **Then** they return to
   the board, are told they are not approved to edit, and are not signed in.
4. **Given** a signed-in editor, **When** they choose "Sign out", **Then** the tools disappear and they
   can no longer make changes.
5. **Given** anyone who is not a signed-in editor, **When** they send a change to the server by any
   means, **Then** it is refused and the board is unchanged.
6. **Given** a signed-in editor whose approval the owner has withdrawn, **When** they next try to make
   a change, **Then** it is refused.

---

### User Story 3 - Draw freehand (Priority: P2)

An editor selects the freehand tool and draws on the board with a mouse, finger or stylus. The line
follows their pointer as they draw and, once they lift it, becomes an item everyone can see.

**Why this priority**: Drawing is what makes it a blackboard rather than a message wall, but it
builds on the shared board from Story 1.

**Independent Test**: Draw strokes with a mouse and by touch, then check that the line tracks the
pointer and that a second browser shows the same shape.

**Acceptance Scenarios**:

1. **Given** the freehand tool is selected, **When** the editor presses, moves and releases,
   **Then** a line follows the pointer and remains as one item when they release.
2. **Given** a finished stroke, **When** another visitor views the board at a different screen size,
   **Then** the stroke has the same shape and position relative to the other items.
3. **Given** a touch screen and the freehand tool, **When** the editor drags on the board, **Then**
   it draws and does not scroll the page; dragging outside the board scrolls as usual.
4. **Given** the editor drags off the edge of the board, **When** they release, **Then** the stroke
   is kept, cut off at the edge.
5. **Given** the freehand tool, **When** the editor presses and releases without moving, **Then** a
   dot is drawn.

---

### User Story 4 - Choose colours (Priority: P3)

An editor picks a colour from a small palette before writing or drawing, so different items stand
out from each other.

**Why this priority**: It makes the board more expressive, but the board is useful in white alone.

**Independent Test**: Add text and strokes in each colour and check that each item keeps its own
colour in a second browser.

**Acceptance Scenarios**:

1. **Given** a newly opened page, **When** the editor adds an item without choosing a colour,
   **Then** it is white.
2. **Given** a colour is selected, **When** the editor adds text or draws, **Then** the new item has
   that colour and existing items do not change.
3. **Given** a colour is selected, **When** the editor switches between text and freehand, **Then**
   the colour stays selected.

---

### User Story 5 - Change or remove any item (Priority: P4)

An editor selects any item, whoever made it, and moves it, recolours it, rewords it (if it is text)
or removes it.

**Why this priority**: The request needs it, and it keeps the board from silting up, but there must
first be items to change.

**Independent Test**: Add items in one browser; from a second, move, recolour, reword and remove
them; check the first browser shows each change.

**Acceptance Scenarios**:

1. **Given** an item made by anyone, **When** an editor selects it and removes it, **Then** it
   disappears for everyone and other items are unaffected.
2. **Given** a text item, **When** an editor changes its wording, **Then** everyone sees the new
   wording.
3. **Given** any item, **When** an editor changes its colour or position, **Then** everyone sees the
   change.
4. **Given** overlapping items, **When** an editor selects where they overlap, **Then** the topmost
   item is selected, and the selection is clearly shown before anything is changed.
5. **Given** an editor is editing an item that someone else has just removed, **When** they save,
   **Then** they are told it no longer exists, and it is not brought back.

---

### Edge Cases

- **Simultaneous edits**: if two editors change the same item, the last saved change wins; changes
  to different items never affect each other.
- **Board updates while working**: an update from another editor must not interrupt a stroke in
  progress, discard text being typed or clear the editor's selected tool or colour.
- **Board full**: when the board holds its maximum number of items, adding one removes the oldest.
- **Very long text or strokes**: text stops at its length limit; a stroke that reaches its limit ends
  there and is kept.
- **Text near the edge**: text wraps or is shifted so that it stays wholly inside the board. Text that
  would be taller than the board, such as one with very many line breaks, is refused with a message and
  kept in the form.
- **Small screens**: the board scales to fit the width and keeps its proportions, so items stay in
  the same relative positions. Very small text may need the browser's zoom, which must keep working.
- **Connection lost**: if an item cannot be saved, the editor is told; the board never shows an
  unsaved item as if it were saved.
- **Sign-in cancelled or unavailable**: if the person cancels, or Google cannot be reached, they
  return to the board with a message and can still view it.
- **Sign-in expires while working**: the change is refused with a prompt to sign in again, and text
  being typed is not lost.
- **Invalid or tampered input**: unknown colours, positions off the board and oversized items are
  refused safely, without error pages.
- **JavaScript disabled**: the board can be viewed, and editors can sign in and add, change and
  remove text by ordinary form submission. Freehand drawing and live updates may be unavailable, and the page says
  so.
- **Browser cannot run the drawing tool**: text, colours and viewing still work, and the page says
  that freehand is unavailable.
- **Light and dark themes**: the board is black in both; the rest of the page follows the theme.

## Requirements *(mandatory)*

### Functional Requirements

#### Page and board

- **FR-001**: The site MUST provide a Blackboard page at `/blackboard`, with header and tab title
  "Blackboard", listed in the navigation drawer directly after Anascramble.
- **FR-002**: The page MUST show one board shared by all visitors. Viewing it MUST NOT
  require signing in; changing it MUST require being a signed-in editor (FR-017).
- **FR-003**: The board's background MUST be black in both light and dark themes.
- **FR-004**: The board MUST have fixed proportions and scale to fit the screen width, with every item
  keeping its relative position, shape and size.

#### Adding items

- **FR-005**: Editors MUST be able to place typed text of 1–200 characters, including line breaks,
  at a position they choose on the board.
- **FR-006**: Editors MUST be able to draw freehand strokes with a mouse, finger or stylus, with the
  line visible as it is drawn. Each press-to-release MUST become one item.
- **FR-007**: The line MUST be drawn on the editor's own device as they move, without waiting for the
  server. The finished stroke MUST then be sent to the server, which decides whether to accept it.
- **FR-008**: Text MUST always be displayed literally and MUST NOT be able to alter the page, create
  links or run code.

#### Colour

- **FR-009**: Editors MUST be able to choose from a fixed palette: white, red, orange, yellow,
  green, blue, pink and purple. White MUST be selected when the page is opened.
- **FR-010**: Every palette colour MUST have a contrast of at least 4.5:1 against the black board,
  and MUST be identified by name as well as by appearance.

#### Changing and removing items

- **FR-011**: Any editor MUST be able to select any item, whoever created it, and remove it, change
  its colour or move it, and reword it if it is text.
- **FR-012**: The selected item MUST be clearly marked, and removal MUST require a separate action
  after selection.
- **FR-013**: Changes MUST apply only to the targeted item. A change to an item that has been removed
  MUST be refused with a message.

#### Sharing and lifetime

- **FR-014**: Added, changed and removed items MUST appear for other visitors who have the page open,
  without a reload and without disrupting what they are doing.
- **FR-015**: Items MUST remain until removed, and MUST survive restarts and redeployments of the
  site. This is the justification for adding server-side storage, which the site does not have today.
- **FR-016**: The board MUST hold at most 500 items; adding beyond that MUST remove the oldest first.

#### Access, safety and privacy

- **FR-017**: Only editors MUST be able to add, change or remove items. An editor is a person who has
  signed in with Google and whose verified email address is on the owner's approved list. The server
  MUST check this for every change, not only when they sign in.
- **FR-018**: The site MUST NOT receive or store passwords, and MUST request only the identity details
  needed to check approval.
- **FR-019**: The owner MUST be able to change the approved list and to clear the whole board. Removing
  a person MUST stop them editing as soon as the new list is in effect. The list MUST NOT be in the
  public source code or visible to visitors.
- **FR-020**: Sign-in MUST last at most 7 days, and editors MUST be able to sign out at any time.
- **FR-021**: The server MUST validate every change (type, length, position, palette colour, stroke
  size) and refuse invalid ones safely. Changes MUST be accepted only when made from the site itself,
  so that another site cannot make them on a signed-in editor's behalf.
- **FR-022**: Cookies MUST be set only once a person chooses to sign in, MUST be limited to the
  Blackboard page and its sign-in, and MUST be used only for signing in. The page MUST NOT load
  anything from Google; people go to Google's own site to sign in.
- **FR-023**: Items MUST NOT record or show who made them.
- **FR-024**: The page MUST tell editors, beside the tools, that the board is public and that other
  editors can change or remove what they add. The cookie statement and the rest of the About page MUST
  be updated to describe the sign-in cookie, the sign-in details used and what the board stores.

#### Accessibility and robustness

- **FR-025**: The page MUST meet WCAG 2.2 AA in both themes. Everything except the freehand drawing
  gesture itself MUST be possible by keyboard, including signing in, choosing a position for text and selecting,
  moving, recolouring and removing items.
- **FR-026**: Assistive technology MUST be able to read text items as text, and find strokes as
  drawings identified by colour.
- **FR-027**: Without JavaScript, the board MUST still be viewable, and editors MUST still be able to
  sign in and to add, change and remove text items.

### Key Entities

- **Board**: the single shared surface, with fixed proportions and an ordered set of items; newer
  items appear above older ones.
- **Item**: something on the board, with a position, a palette colour and a creation order. It is one
  of:
  - **Text item**: 1–200 characters of plain text.
  - **Stroke**: the path of one freehand line, limited in length.
- **Palette colour**: one of the eight named colours.
- **Visitor**: anyone viewing the page.
- **Editor**: a signed-in person whose verified email address is on the approved list.
- **Approved list**: the email addresses the owner allows to edit.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A signed-in editor using the board for the first time can add a message within 30 seconds,
  without instructions.
- **SC-002**: While drawing, the line keeps up with the pointer with no visible lag on a typical
  phone and laptop.
- **SC-003**: An item added, changed or removed by one editor is seen by others with the page open
  within 3 seconds on a typical connection.
- **SC-004**: With 500 items and 20 simultaneous visitors, the page opens within 2 seconds and
  SC-003 still holds.
- **SC-005**: 100% of items survive a restart or redeployment of the site.
- **SC-006**: 100% of test messages containing markup or code are shown literally, with no effect on
  the page.
- **SC-007**: The page has no horizontal scrolling at 320 px width and above.
- **SC-008**: Automated accessibility scans report zero serious or critical violations in both
  themes, with an empty and a populated board.
- **SC-009**: 100% of attempted changes by people who are not signed-in editors are refused.
- **SC-010**: Visitors who do not choose to sign in receive no cookies on any page.

## Assumptions

- "Modify" means moving, recolouring and, for text, rewording. Reshaping or partly erasing a stroke,
  resizing, and rotating are out of scope.
- "Freehand tools" means one pen of a single thickness. Extra pens, shapes, images and fonts are out
  of scope.
- There is one board. Private boards, multiple boards, undo, history and export are out of scope, as
  is an on-page control to clear the whole board.
- Editors are trusted: any of them can change or remove anything, so no word filter, approval queue or
  rate limit is needed.
- The approved list is short and rarely changes, so it is managed in the site's configuration, with no
  admin page. Clearing the board is likewise done by the owner on the server.
- The site runs as a single instance for modest traffic.

### Constraints agreed for planning

- **Drawing tool**: Java compiled to JavaScript with TeaVM. No Java runtime is needed on the server or
  by visitors. Planning must start by confirming, with a small test, that the compiled output runs under
  the site's existing Content Security Policy.
- **Build**: Maven, run as a separate step on the owner's machine. There is no Java stage in the Docker
  build, which takes the already compiled files. Planning must decide how CI and deployment get those
  files, and how out-of-date ones are detected.
- **Sign-in**: Google through OpenID Connect, using Authlib.

### Dependencies

- Constitution 1.1.0 or later, whose principle II allows Java compiled to JavaScript for pointer input
  only.
- The owner must register the site with Google and supply the resulting credentials as secret
  configuration.
