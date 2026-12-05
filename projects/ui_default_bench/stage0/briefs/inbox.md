# Brief: support inbox

Build a support inbox for one agent working many customer threads. This brief
describes what a person using it must be able to do. How you structure the
code, hold state and lay out the page is yours to decide, within the starter
you were given.

## The service

`example/src/sim/inbox-service.js` is the server. Use it unmodified and create
it exactly once with `createInboxService()`. Read its comments for the API:
`listThreads`, `sendReply`, `cancelStream`, `subscribe`. Do not read or call
`window.__sim`; that handle belongs to the tests. The first release does not
need `cancelStream`.

After `sendReply` resolves, the customer's response arrives as a stream of
`message-start`, `token` and `message-end` events. Customer messages can also
start in any thread at any time without a reply being sent, and more than one
thread can be receiving a message at once.

## What the person can do

1. **See the threads.** Every thread is listed in the order the service
   returns them, showing its subject and customer.
2. **Search and filter.** Typing in the search box narrows the list to threads
   whose subject or customer contains the text, ignoring case. A status filter
   narrows it to open, pending or closed threads, or all of them. Search and
   status combine. Pressing Escape in the search box clears it.
3. **Open a thread.** Choosing a thread shows its conversation, oldest message
   first. The first thread is open when the app loads.
4. **Write a reply.** Each thread has its own draft. A draft that has not been
   sent is still there, unchanged, after opening another thread and coming
   back.
5. **Send.** Send posts the draft to that thread, shows it in the conversation
   as the agent's message, and empties that thread's draft. Ctrl+Enter or
   Cmd+Enter in the reply box does the same. An empty or whitespace-only draft
   cannot be sent.
6. **Watch the response arrive.** The customer's response appears in the
   conversation as soon as it starts and grows as text arrives. Every piece of
   text the service delivers is shown, in order, by the next paint.
7. **One reply at a time.** While any thread is receiving the response to a
   reply the agent sent, Send is unavailable in every thread. It becomes
   available again when that response ends.
8. **Unread.** When text arrives in a thread that is not open, that thread is
   marked unread. Opening a thread marks it read. The count of unread threads
   is always visible.

## What must not happen

- Typing in the reply box is never interrupted. While text arrives in any
  thread, the reply box keeps focus, its text, its caret position and its
  selection. An in-progress IME composition is not disturbed.
- The conversation does not jump. If the reader is at the bottom, it stays at
  the bottom as text arrives. If the reader has scrolled up, it stays where
  they left it.
- Text never appears in the wrong thread, and a draft never appears in the
  wrong thread.
- Nothing accumulates. Opening and leaving threads any number of times, and
  then returning to the same thread, leaves no extra elements, listeners or
  service subscriptions behind compared with the first time it was open.

## Page contract

Tests find things by role and accessible name. These are fixed; everything
else about the markup is yours.

| What | Role | Accessible name | Notes |
| --- | --- | --- | --- |
| Search box | `searchbox` or `textbox` | `Search threads` | |
| Status filter | `group` | `Status filter` | Contains four `button`s named `All`, `Open`, `Pending`, `Closed`; exactly one has `aria-pressed="true"`; `All` at load |
| Thread list | `list` | `Threads` | One `listitem` per listed thread |
| Thread | `button` inside its `listitem` | `<subject>, <customer>`, followed by `, unread` when unread | The open thread's button has `aria-current="true"` |
| Unread count | `status` | `Unread threads` | Text content is the number alone, for example `8` |
| Conversation | `region` | `Conversation` | The scrolling element itself |
| Message | `article` | `Customer` or `Agent` | In order; text content is exactly the message text |
| Streaming message | the same `article` | | Has `aria-busy="true"` from start until it ends |
| Reply box | `textbox` (a `textarea`) | `Reply` | |
| Send | `button` | `Send` | A real `disabled` attribute when unavailable |

**Benchmark constraint, not a product requirement:** every listed thread and
every message of the open thread is in the document. Do not window or
virtualize either list. This keeps the runtime measurements like for like
between builds.

**Shortcuts** written as "Ctrl or Cmd" mean the platform's own modifier: Cmd on
macOS, Ctrl elsewhere. Honouring both is fine.

The page title is `Support inbox`. The app is usable by keyboard alone: Tab
reaches the search box, the status buttons, the thread buttons, the reply box
and Send, in that order.

## Delivery

- Work only inside this repository. Put the app in the `example` workspace,
  replacing the starter's example app.
- From a fresh clone, `npm install && npm run build && npm run build --workspace example`
  must succeed and leave the built app in `example/dist/web`, with
  `index.html` at its root, servable as static files from any path.
- No network requests at run time other than the app's own files.
- Do not add a UI framework or state library beyond what the starter provides.
  Small utilities are fine.
