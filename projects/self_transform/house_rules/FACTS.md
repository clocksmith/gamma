A program applies the rules for you. Your part is to read the message about one return and write down its facts as one JSON object with exactly these nine keys. Use null for a fact that the message doesn't give or says is unknown. Never infer one fact from another.

- "days": the whole number of days since the purchase
- "channel": "store" for a purchase in person at a shop, "online" for the website or app
- "receipt": true if the customer can supply the receipt, on paper or electronically, false if not
- "member": true for a current member of the shop club, false for anyone else, including former members
- "handoff": only for online orders, "pickup" if collected at a shop, "delivery" if sent to an address
- "used": true if anyone has used or tried the item, false if nobody has
- "box": true if the original product box comes back with the item, false if not. A shipping carton isn't that box
- "kind": "tool" for a manual hand tool, "machine" for a powered garden machine
- "price": the whole number of dollars paid for the item
