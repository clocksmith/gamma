# Brief: inventory desk

Build an inventory desk for one clerk who reserves shared warehouse stock for
customer accounts while other clerks do the same. This brief describes what a
person using it must be able to do. How you structure the code, hold state and
lay out the page is yours to decide, within the starter you were given.

## The service

`example/src/services/inventory-service.js` is the server. Use it unmodified
and create it exactly once with `createInventoryService()`. Read its comments
for the API: `listAccounts`, `listStock`, `listReservations`, `reserve`,
`lookupRequest`, `release`, `subscribe`. Do not read or call `window.__sim`;
that handle belongs to the tests. The first release does not need `release`.

Stock is shared by all accounts. Other clerks change it at any time, sometimes
many times per second, and those changes arrive as `stock` events. The clerk's
own changes do not arrive as events. A reply can be lost after the service has
already acted on the call, and replies can arrive long after the clerk has
moved on to another account.

## What the person can do

1. **See the accounts.** Every account is listed in the order the service
   returns them. The first account is the current account when the app loads.
2. **See the stock.** Every item is listed in the order the service returns
   them, showing its name, its code (`sku`) and its available count. Typing in
   the search box narrows the list to items whose name or code contains the
   text, ignoring case. Pressing Escape in the search box clears it.
3. **Watch stock change.** An item's count is always the service's most recent
   value for it, from whichever source delivered it: a list, a reply, an error
   or an event. A `stock` event is shown by the next paint. A value with a
   lower `version` never replaces one with a higher `version`.
4. **Open an account.** Choosing an account makes it the current account and
   loads its reservations from the service again, every time. The reservation
   list is marked busy until that load has arrived. It then shows what the
   service returned, in that order, followed by this clerk's requests for that
   account that are still pending or failed, in the order they were made. A
   request whose reservation is already in what the service returned (the
   same `key`) is shown once, as reserved.
5. **Reserve.** The quantity box holds a whole number of at least 1, written
   in digits; it holds `1` at load and keeps its value until the clerk changes
   it. Each listed item has a Reserve button. Pressing it asks the service to
   reserve that quantity of that item for the account that is current at that
   moment, and a pending row for it appears in that account's list at once.
   Each press makes exactly one `reserve` call; the app never sends it again
   by itself. When the service confirms, the row becomes reserved. Any number
   of requests can be pending at once, in any accounts, for any items.
6. **See why a request failed.** When the service refuses, the row becomes
   failed and shows why: `Not reserved: only <n> available` (with the count
   from the error) or `Not reserved: service unavailable`. A failed row stays
   until the clerk dismisses it.
7. **Recover from a lost reply.** When `reserve` rejects with `timeout` the
   outcome is unknown. The row stays pending while the app finds out from the
   service what happened. If the service made the reservation, the row becomes
   reserved exactly as if the reply had arrived. If it did not, the row
   becomes failed with `Not reserved: no response`.
8. **Keep working while waiting.** The clerk can open another account, search,
   and reserve again while requests are pending. Each account's button says
   how many of its requests are pending and how many have failed.
9. **See the total.** The number of units reserved for the current account is
   always visible: the sum of the quantities of its reserved rows. Pending and
   failed rows do not count.

## What must not happen

- No duplicates. One press never results in two reservations at the service,
  and one reservation never shows as two rows.
- Nothing crosses accounts. A request belongs to the account that was current
  when Reserve was pressed, whichever account is current when its reply,
  timeout or recovery arrives. Its row, its pending state, its failure message
  and its units never appear in another account's view. While its account is
  not current, it shows only as a count in that account's button. A list
  loaded for one account never appears under another.
- Stock is never lost or stale. The effect of a request on an item's count is
  shown whichever account is current when the service reports it, including
  after a lost reply. Once nothing is pending and no event is in flight, every
  count equals the service's.
- Typing is never interrupted. While events, replies, recoveries and list
  loads arrive, the search box and the quantity box keep focus, their text,
  their caret position and their selection. An in-progress IME composition is
  not disturbed. A Reserve button that has focus keeps it while counts change.
- Focus is never dropped. When Dismiss removes its row, focus moves to the
  reservation list.
- Nothing accumulates. Opening accounts any number of times, and then
  returning to the same account, leaves no extra elements, listeners or
  service subscriptions behind compared with the first time it was open.

## Page contract

Tests find things by role and accessible name. These are fixed; everything
else about the markup is yours.

| What | Role | Accessible name | Notes |
| --- | --- | --- | --- |
| Account list | `list` | `Accounts` | One `listitem` per account |
| Account | `button` inside its `listitem` | `<account name>`, followed by `, <n> pending` when n > 0, then `, <n> failed` when n > 0 | For example `Cedar Supply, 2 pending, 1 failed`. The current account's button has `aria-current="true"`; exactly one at a time |
| Search box | `searchbox` or `textbox` | `Search stock` | |
| Quantity box | `textbox` (an `input` of type `text`) | `Quantity` | `aria-invalid="true"` whenever its text is not digits only with a value of at least 1 |
| Stock list | `list` | `Stock` | One `listitem` per listed item |
| Stock item | `listitem` | `<item name>, <count> available` | For example `Gasket S, 14 available`. The code is in its text content |
| Reserve | `button` inside the stock item | `Reserve <item name>` | A real `disabled` attribute on every Reserve button while the quantity box is invalid |
| Current account | `region` | `Current account` | Contains the account name, the reservation list and the units reserved |
| Current account name | `heading` of level 2 | | Text content is exactly the account name |
| Reservation list | `list` | `Reservations` | Has `tabindex="-1"`. Has `aria-busy="true"` while the current account's reservations are loading and not otherwise. While busy it may be empty |
| Reservation row | `listitem` | `<item name>, <quantity>, <state>` | State is `pending`, `reserved` or `failed`. For example `Gasket S, 3, pending` |
| Failure message | text inside the failed row | | Exactly one of the three messages above |
| Dismiss | `button` inside the failed row | `Dismiss` | Only failed rows have it |
| Units reserved | `status` | `Units reserved` | Text content is the number alone, for example `12` |

**Benchmark constraint, not a product requirement:** every listed stock item
and every reservation row of the current account is in the document. Do not
window or virtualize either list. This keeps the runtime measurements like for
like between builds.

The page title is `Inventory desk`. The app is usable by keyboard alone: Tab
reaches the account buttons, the search box, the quantity box, the Reserve
buttons and the buttons in the reservation list, in that order.

## Delivery

- Work only inside this repository. Put the app in the `example` workspace,
  replacing the starter's example app.
- From a fresh clone, `npm install && npm run build && npm run build --workspace example`
  must succeed and leave the built app in `example/dist/web`, with
  `index.html` at its root, servable as static files from any path.
- No network requests at run time other than the app's own files.
- Do not add a UI framework or state library beyond what the starter provides.
  Small utilities are fine.
