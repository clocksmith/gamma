# Bramble & Bit sale facts

Each record describes one item from one purchase. The nine keys below use Python values. Any field may be `None` for unknown or unmentioned. An absent key means the same thing. A negative answer such as `False` is a known fact.

| Key | Values and meaning |
| --- | --- |
| `days` | Positive integer, the stated number of days since purchase. The sale date is the purchase date even for orders that arrive later. |
| `channel` | `"store"` for a purchase made in person at a shop, `"online"` for a purchase made through the website or app. |
| `receipt` | `True` if the customer can supply the sales receipt on paper or electronically, `False` if they cannot. |
| `member` | `True` for a current member of the shop club, `False` for anyone outside the club, including former members. |
| `handoff` | For online purchases, `"pickup"` means collected at a shop and `"delivery"` means sent to an address. This field does not apply to in-person sales and is then `None`. Records with unknown channel also leave it blank. |
| `used` | `True` if anyone has tried or used the item, `False` if it has never been used. |
| `box` | `True` if the original product box is available with the return, `False` if it is unavailable. This refers to the manufacturer's box, distinct from any shipping carton. |
| `kind` | `"tool"` for a manual hand tool, `"machine"` for a powered garden machine. All powered items here are garden machines. All manual items are hand tools. |
| `price` | Positive integer, the whole US dollar amount paid for this item. |

Names, contact preferences and incidental descriptions have no fields. Read each fact independently. For example, knowing the price does not establish possession of a receipt.
