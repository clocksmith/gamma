# Brief: spreadsheet review tool

Build a spreadsheet for reviewing a purchase list while another reviewer edits
the same sheet. This brief describes what a person using it must be able to
do. How you structure the code, hold state and lay out the page is yours to
decide, within the starter you were given.

## The service

`example/src/sim/sheet-service.js` is the server. Use it unmodified and create
it exactly once with `createSheetService()`. Read its comments for the API:
`loadSheet`, `saveCell`, `subscribe`, and the exported `COLUMNS` and
`rowTotal`. Do not read or call `window.__sim`; that handle belongs to the
tests.

The other reviewer's edits arrive as `remote-edit` events at any time,
sometimes many per second.

## What the person can do

1. **See the sheet.** All rows from the service are shown, in order, with the
   six columns in `COLUMNS` order. Numbers in Unit price and Total show two
   decimals. Qty and Discount % show as plain numbers.
2. **Move with the keyboard.** One cell is the active cell. Arrow keys move it
   by one cell and stop at the edges. Home and End go to the first and last
   column of the row. Ctrl+Home or Cmd+Home goes to the first cell,
   Ctrl+End or Cmd+End to the last. Clicking a cell makes it active. The first
   Item cell is active at load.
3. **Edit.** Enter or F2 on an editable cell starts editing with the current
   value. Typing a character on an editable cell starts editing and replaces
   the value with that character. While editing: Enter commits and moves down
   one row; Tab commits and moves right, Shift+Tab commits and moves left;
   Escape cancels and restores the old value. Total is read-only and cannot be
   edited.
4. **Get numbers right.** Qty, Unit price and Discount % accept only finite
   numbers. Qty must be a whole number of at least 0, Unit price at least 0,
   Discount % from 0 to 100. Committing anything else is refused: the cell
   stays in editing, is marked invalid, and nothing is saved.
5. **See totals follow.** Each row's Total is `rowTotal(row)`. The grand total
   is the sum of all row totals. Both update as soon as an edit is committed
   or a remote edit arrives.
6. **Save.** Each committed change is sent with `saveCell`. A save indicator
   reads `Saving` while any save is in flight and `Saved` otherwise.
7. **Undo and redo.** Ctrl+Z or Cmd+Z undoes the last committed edit made
   here, restoring the earlier value, saving it, and making that cell active.
   Ctrl+Shift+Z or Cmd+Shift+Z redoes it. A new edit clears the redo history.
   Remote edits are not part of the undo history.
8. **See the other reviewer's edits.** A remote edit updates its cell, its
   row's Total and the grand total by the next paint.

## What must not happen

- A remote edit never interrupts editing. The cell being edited keeps focus,
  its typed text, its caret and its selection, and an in-progress IME
  composition is not disturbed. If a remote edit targets the cell being
  edited, the typed text stays; the remote value becomes the value Escape
  would restore.
- Pressing Enter to confirm an IME composition does not commit the cell.
- The active cell never moves unless the person moves it.
- Totals are never stale or wrong after any sequence of edits, undos, redos
  and remote edits.
- Nothing accumulates. Starting and cancelling an edit any number of times,
  and then returning to the same cell, leaves no extra elements, listeners or
  service subscriptions behind compared with the first time.

## Page contract

Tests find things by role and accessible name. These are fixed; everything
else about the markup is yours.

| What | Role | Accessible name | Notes |
| --- | --- | --- | --- |
| Sheet | `grid` | `Purchase review` | `aria-rowcount` and `aria-colcount` include the header row |
| Header row | `row` with six `columnheader`s | The column labels | |
| Data row | `row` | | `aria-rowindex` starts at 2 for the first data row |
| Cell | `gridcell` | | `aria-colindex` from 1 to 6; text content is the displayed value |
| Active cell | the `gridcell` | | Has `aria-selected="true"`; it or its editor holds focus; exactly one at a time |
| Read-only cell | the Total `gridcell` | | Has `aria-readonly="true"` |
| Editor | `textbox` inside the active `gridcell` | `Edit <column label>` | Present only while editing; `aria-invalid="true"` after a refused commit |
| Grand total | `status` | `Grand total` | Text content is the number alone with two decimals, for example `48213.07` |
| Save indicator | `status` | `Save state` | Text content is `Saving` or `Saved` |

**Benchmark constraint, not a product requirement:** every data row is in the
document at all times. Do not window or virtualize the grid. This keeps the
runtime measurements like for like between builds.

**Shortcuts** written as "Ctrl or Cmd" mean the platform's own modifier: Cmd on
macOS, Ctrl elsewhere. Honouring both is fine.

The page title is `Purchase review`. The grid is one Tab stop: Tab from
outside lands on the active cell, and Tab while not editing leaves the grid.

## Delivery

- Work only inside this repository. Put the app in the `example` workspace,
  replacing the starter's example app.
- From a fresh clone, `npm install && npm run build && npm run build --workspace example`
  must succeed and leave the built app in `example/dist/web`, with
  `index.html` at its root, servable as static files from any path.
- No network requests at run time other than the app's own files.
- Do not add a UI framework or state library beyond what the starter provides.
  Small utilities are fine.
