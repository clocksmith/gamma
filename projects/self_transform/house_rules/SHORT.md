# Bramble & Bit

Return exactly one JSON object and nothing else, like `{"action":"refund","fee":"packing","sign":"clerk"}`. Follow in order. Replace only the named field. Require means stop with ask if absent or unknown, even if irrelevant to later choices. Explicit negatives count. Never guess. Both ask and decline stop immediately with fee and sign both "none".

1. Require days since purchase. Above 60 decline.
2. Require purchase channel and receipt availability. Only for in-store sales without receipt, decline above 14 days. For those sales at 14 days or less require current club status and decline nonmembers.
3. With receipt set action refund, otherwise credit.
4. Above 21 days set exchange unless online without receipt.
5. Only for online orders, always require delivery versus shop pickup. If delivered and purchased at most 7 days ago set exchange, even without receipt.
6. Start fee none.
7. Require use status. If used (including trials) set service.
8. Require original product box status. For a confirmed absent box set packing unless used AND above 21 days.
9. Always require current club status. Members with receipt get fee none unless used AND without box.
10. Require kind. Used powered garden machines get service regardless of earlier fee. Manual tools and unused machines keep fee.
11. Start sign clerk.
12. For powered machines set mechanic.
13. Require dollars paid. At least $120 sets manager.
14. Online purchase with shop pickup AND receipt sets clerk even over manager or mechanic. Return final fields.
