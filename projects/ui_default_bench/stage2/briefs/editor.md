# Brief: panel board editor

Build an editor for one user who arranges and rewrites the panels of a shared
board while other users do the same. This brief describes what a person using
it must be able to do. How you structure the code, hold state and lay out the
page is yours to decide, within the starter you were given.

## The service

`example/src/services/editor-service.js` is the server. Use it unmodified and
create it exactly once with `createEditorService()`. Read its comments for the
API: `getBoard`, `getPanelDetails`, `savePanel`, `movePanel`, `subscribe`, and
three calls the first release does not need (`duplicatePanel`, `removePanel`,
`restorePanel`). Do not read or call `window.__sim`; that handle belongs to
the tests.

The board is an ordered list of panels. A panel has an `id` that never
changes, a `title`, a `body`, a `kind` and a `rev`. Other users edit, move, add
and remove panels at any time, sometimes many times per second, and those
changes arrive as events. This user's own changes do not arrive as events;
their effect is in the reply. Replies are slow, can arrive after later events,
and can be lost after the service has already made the change.

Two words used below:

- **Service value.** A panel's title and body are always the service's most
  recent values for that panel, from whichever source delivered them: the
  board, a details reply, a save reply or an event. A value with a lower `rev` never replaces one
  with a higher `rev`. The **shown order** is the service's most recent order
  in the same way: an order with a lower `orderRev` never replaces one with a
  higher `orderRev`. Nothing is shown ahead of the service: a save or a move
  shows when the service's answer (or a later event) delivers it.
- **Unanswered.** A save or move is unanswered from the moment it is sent
  until the service resolves it or rejects it with anything but `timeout`.

## What the person can do

1. **See the board.** Every panel is listed in the shown order with its
   title, its body and its kind. A change by another user is shown by the
   next paint: an edited panel has the new text, a moved panel is in its new
   place, an added panel appears where the event's order puts it, a removed
   panel is gone.
2. **Select a panel.** Each panel has a Select button. Pressing it makes that
   panel the selected panel; at most one is selected and none is at load.
   Pressing Select on the panel that is already selected does nothing and
   makes no call. The selection belongs to the panel's id and stays with it
   wherever the panel moves.
3. **Inspect the selected panel.** The inspector shows the selected panel.
   Each time a panel becomes selected the app calls `getPanelDetails` for it
   and the inspector is busy, with an empty details list, until that reply
   has arrived. It then lists the panel's title, revision (`rev`) and last
   editor (`editedBy`), which keep following the service value of that panel
   for as long as it stays selected, and its owner and creation date, which
   come only from the details reply. When nothing is selected the inspector
   says `No panel selected`. When another user removes the selected panel,
   nothing is selected.
4. **Edit in place.** Each panel has an Edit button. Pressing it puts that
   panel in editing: its title and body are replaced by a Title field and a
   Body field holding the panel's title and body at that moment, with Save
   and Cancel buttons in place of Edit, and focus moves to the Title field.
   Any number of panels can be in editing at once. Any text is allowed,
   including none. From then on the text in a field changes only when the
   user types in it: a change to that panel by another user, or by undo or
   redo, updates the service value (and the inspector) but not the fields.
   Cancel ends editing, discards what was typed and moves focus to that
   panel's Edit button.
5. **Save.** Pressing Save compares each field with the text it held when
   Edit was pressed. If neither differs, Save does exactly what Cancel does
   and makes no call. Otherwise the app calls `savePanel` once for that
   panel with only the fields that differ, and the panel is saving: it stays
   in editing, both fields are read-only, and Save and Cancel are unavailable.
   When the service confirms, editing ends and the panel shows its service
   value. If focus is then on one of that panel's fields or on its Save or
   Cancel button, focus moves to that panel's Edit button; if focus is
   anywhere else it is not moved.
6. **A save that does not go through.** If `savePanel` rejects with
   `unavailable`, the panel stops saving and stays in editing with the typed
   text; the fields can be typed in again, focus is not moved, and the panel
   shows `Not saved: service unavailable` until Save or Cancel is next
   pressed on it. If it rejects with `timeout`, the outcome is unknown: the
   panel stays saving and the app sends the same call again with the same
   key, as often as needed, until the service answers. One press of Save
   never writes the panel twice.
7. **Move a panel.** Each panel has Move up and Move down buttons. Pressing
   one calls `movePanel` once for that panel in that direction; pressing
   again before the reply sends another move. Alt+ArrowUp and Alt+ArrowDown
   do the same for the panel that contains the focus, whichever of its
   buttons or fields has it, and do nothing else: the text, caret and
   selection of a field are unchanged. Move up is unavailable on the first
   panel in the shown order and Move down on the last; an unavailable move,
   by button or by key, does nothing and makes no call. Focus stays on the
   element that had it, also when the panel arrives at an end of the list
   and the pressed button becomes unavailable. A move that rejects with
   `timeout` is sent again with the same key until the service answers. A
   move that rejects with `unavailable` changes nothing and shows nothing.
   A panel can be moved while it is in editing or saving.
8. **Undo and redo.** The app keeps a history of this user's own confirmed
   steps, and only those. A step is added when the service confirms a save
   made with Save, or confirms a move with `moved: true`; steps are in the
   order the confirmations arrived. A new step empties the redo history.
   Changes by other users are never steps.
   - Undo takes the most recent step. For a save it calls `savePanel` for
     that panel with the fields that save wrote, set to the values in that
     save's `replaced`. For a move it calls `movePanel` for that panel in the
     opposite direction.
   - Redo takes the most recently undone step. For a save it calls
     `savePanel` with the fields and text that save wrote. For a move it
     calls `movePanel` in the step's own direction.
   - An undo or redo is complete when the service resolves the call,
     whatever `moved` says. The step then changes sides (undone steps can be
     redone, redone steps can be undone again) and the history status says
     what happened. It never adds a new step and never empties the redo
     history. If the call rejects with `unavailable`, the step stays where it
     was and the history status says `Not undone: service unavailable` or
     `Not redone: service unavailable`. A `timeout` is sent again with the
     same key until the service answers.
   - Undo is unavailable while there is no step to undo, Redo while there is
     no step to redo, and both while any save or move the app has sent,
     including one sent by undo or redo, is unanswered. Pressing an
     unavailable button does nothing.
   - When another user removes a panel, every step for that panel leaves the
     history, on both sides.
   - Focus stays on the Undo or Redo button that was pressed, also while and
     after it becomes unavailable. There is no keyboard shortcut for undo or
     redo; Ctrl+Z in a field is the browser's own.
   - Undo and redo change nothing but what the step changed. Panels other
     users added stay, panels they removed stay removed, their edits to other
     fields and other panels stay, and the fields of a panel in editing keep
     what the user typed.

## What must not happen

- An edit never changes panels. While a panel is in editing, other panels
  being moved, added or removed, that panel itself being moved (by this user
  or another) and bursts of events leave its fields in place: the field that
  has focus keeps focus, its text, its caret position, its selection and its
  own scroll position, and an in-progress IME composition is not disturbed.
  The typed text stays with the same panel id wherever the panel is in the
  list. A focused button inside a panel keeps focus the same way.
- Nothing crosses panels. A reply, a refusal or a timeout belongs to the
  panel the call was made for, whichever panel is selected, focused or in
  editing when it arrives. Its text, its saving state and its message never
  appear on another panel. The inspector never shows details that were loaded
  for a panel other than the selected one, however late or out of order the
  replies arrive.
- Nothing comes back. A reply or event that is older than what is shown
  (lower `rev`, lower `orderRev`) changes nothing. A reply about a panel that
  has been removed changes nothing and adds no step; if the service answers
  `not-found`, the panel is gone and the app does nothing more for it.
- Focus is never dropped or stolen. When a panel is removed while focus is
  inside it, focus moves to the panel list; what was typed in it is
  discarded with it. No reply, event, undo or redo
  moves focus in any other case than the ones this brief names.
- Nothing is lost. Once nothing is unanswered and no event is in flight, the
  shown order, titles and bodies equal the service's.
- Nothing accumulates. Any number of moves, selections, edit and cancel
  cycles, saves, undos and redos, and any number of panels added and removed
  by other users, leave no extra elements, listeners or service
  subscriptions behind compared with the first time the page was in the same
  state.

## Page contract

Tests find things by role and accessible name. These are fixed; everything
else about the markup is yours. "Unavailable" always means
`aria-disabled="true"` on a button that stays focusable and in the Tab order
and has no `disabled` attribute; an available one has `aria-disabled="false"`
or no `aria-disabled`.

| What | Role | Accessible name | Notes |
| --- | --- | --- | --- |
| Undo | `button` | `Undo` | Unavailable as described in 8 |
| Redo | `button` | `Redo` | Unavailable as described in 8 |
| History status | `status` | `History` | Empty at load. After that, text content is exactly the latest of `Undid edit of <id>`, `Undid move of <id>`, `Redid edit of <id>`, `Redid move of <id>`, `Not undone: service unavailable`, `Not redone: service unavailable`. For example `Undid edit of p7` |
| Panel list | `list` | `Panels` | Has `tabindex="-1"`. `aria-busy="true"` until the board has loaded, not after. One `listitem` per panel, in the document in the shown order |
| Panel | `listitem` | `Panel <id>` | For example `Panel p7`. `aria-busy="true"` while the panel is saving, not otherwise. The kind is in its text content |
| Panel title | `heading` of level 3 inside the panel | | Text content is exactly the title. Not in the document while the panel is in editing |
| Panel body | `paragraph` (a `p` element) inside the panel | | The only `paragraph` in the panel; text content is exactly the body, line breaks included. Not in the document while the panel is in editing |
| Select | `button` inside the panel | `Select` | `aria-pressed="true"` on the selected panel's, `aria-pressed="false"` on the others |
| Edit | `button` inside the panel | `Edit` | Not in the document while the panel is in editing |
| Title field | `textbox` (an `input` of type `text`) inside the panel | `Title` | Only while in editing. Has the `readonly` attribute while saving |
| Body field | `textbox` (a `textarea` with `rows="4"` that does not grow with its text) inside the panel | `Body` | Only while in editing. Has the `readonly` attribute while saving |
| Save | `button` inside the panel | `Save` | Only while in editing. Unavailable while saving |
| Cancel | `button` inside the panel | `Cancel` | Only while in editing. Unavailable while saving |
| Save failure message | text inside the panel | | Exactly `Not saved: service unavailable` |
| Move up | `button` inside the panel | `Move up` | Unavailable on the first panel in the shown order |
| Move down | `button` inside the panel | `Move down` | Unavailable on the last panel in the shown order |
| Inspector | `region` | `Inspector` | `aria-busy="true"` while the selected panel's details are loading, not otherwise |
| Inspector heading | `heading` of level 2 inside the inspector | | Text content is exactly `Panel <id>` for the selected panel, from the moment it is selected, or `No panel selected` |
| Details list | `list` inside the inspector | `Details` | No `listitem` while the inspector is busy or nothing is selected. Otherwise exactly five, in this order, each with exactly this text: `Title: <title>`, `Revision: <rev>`, `Last edited by: <editedBy>`, `Owner: <owner>`, `Created: <createdOn>`. For example `Revision: 3` |

The buttons and fields of a panel have the same names in every panel; tests
look inside each `listitem`.

**Benchmark constraint, not a product requirement:** every panel on the board
is in the document. Do not window or virtualize the list. This keeps the
runtime measurements like for like between builds.

The page title is `Panel board`. The app is usable by keyboard alone. Tab
reaches Undo, then Redo, then the panels in the shown order. Inside a panel
Tab reaches Select, Edit, Move up, Move down, in that order; in a panel in
editing it reaches Select, Title, Body, Save, Cancel, Move up, Move down. The
inspector has nothing that takes focus.

## Delivery

- Work only inside this repository. Put the app in the `example` directory,
  replacing the starter's example app.
<!-- delivery: filled in per starter from stage2.json -->
- No network requests at run time other than the app's own files.
- Do not add a UI framework or state library beyond what the starter provides.
  Small utilities are fine.
