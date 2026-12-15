# Where did rank four and rank 32 disagree?

Rank 32 alone was correct on 11 requests. Rank four alone was correct on 2. Both completed 35, and both failed on 80. The difference on the 128 development calls is +9. Only a full call including stop counts. No reserved request is used.

|Error on the losing side|Rank 32 alone right|Rank four alone right|Net|
|---|---:|---:|---:|
|limit|0|0|+0|
|invalid|0|0|+0|
|action|3|1|+2|
|fields|5|0|+5|
|values|0|0|+0|
|action + fields|1|0|+1|
|action + values|0|0|+0|
|fields + values|2|1|+1|
|action + fields + values|0|0|+0|

An unfinished or invalid call is charged once. The seven remaining rows separate action, ordered field names and ordered values. A different argument count changes both lists. The values-only row requires agreement on the correct action and every field name and position.

|Procedure|All|New values|Seen values|One field|Several fields|Outside action|Outside arguments|
|---|---:|---:|---:|---:|---:|---:|---:|
|Requests|128|101|27|73|55|128|128|
|base|0|0|0|0|0|0|0|
|examples|42|35|7|26|16|42|38|
|r1|26|22|4|17|9|32|27|
|r2|30|24|6|22|8|33|29|
|r4|37|30|7|23|14|38|33|
|r8|37|30|7|24|13|38|34|
|r16|45|38|7|28|17|46|36|
|r32|46|35|11|29|17|47|36|
|features-features-one|38|28|10|30|8|38|38|

New means at least one value string absent from the 256 fitting calls. The two final columns pair each arm’s success on one part with the previously best outside method’s success on the other. They are intersections of outcomes on existing calls. They do not test forcing a prefix, recomputing the remaining tokens or satisfying the generation limit after a splice.

## Distribution of changes

Leaving out any one scenario gives a net difference between +7 and +10 calls. The omitted panels have different sizes. This sensitivity check supplies no confidence interval.

|Scenario|Requests|Both|Neither|Rank 32 alone|Rank four alone|Net|
|---|---:|---:|---:|---:|---:|---:|
|alarm|4|2|2|0|0|+0|
|calendar|12|3|7|2|0|+2|
|cooking|4|0|2|2|0|+2|
|datetime|8|3|5|0|0|+0|
|email|12|2|8|2|0|+2|
|iot|4|0|2|2|0|+2|
|lists|8|5|3|0|0|+0|
|news|4|1|3|0|0|+0|
|play|20|4|16|0|0|+0|
|qa|16|6|8|1|1|+0|
|recommendation|8|1|6|0|1|-1|
|takeaway|8|0|7|1|0|+1|
|transport|16|8|8|0|0|+0|
|weather|4|0|3|1|0|+1|

|Action|Requests|Both|Neither|Rank 32 alone|Rank four alone|Net|
|---|---:|---:|---:|---:|---:|---:|
|alarm_set|4|2|2|0|0|+0|
|calendar_query|4|0|3|1|0|+1|
|calendar_remove|4|3|1|0|0|+0|
|calendar_set|4|0|3|1|0|+1|
|cooking_recipe|4|0|2|2|0|+2|
|datetime_convert|4|1|3|0|0|+0|
|datetime_query|4|2|2|0|0|+0|
|email_query|4|1|3|0|0|+0|
|email_querycontact|4|0|3|1|0|+1|
|email_sendemail|4|1|2|1|0|+1|
|iot_hue_lightchange|4|0|2|2|0|+2|
|lists_createoradd|4|3|1|0|0|+0|
|lists_remove|4|2|2|0|0|+0|
|news_query|4|1|3|0|0|+0|
|play_audiobook|4|0|4|0|0|+0|
|play_game|4|3|1|0|0|+0|
|play_music|4|0|4|0|0|+0|
|play_podcasts|4|0|4|0|0|+0|
|play_radio|4|1|3|0|0|+0|
|qa_currency|4|3|1|0|0|+0|
|qa_definition|4|3|1|0|0|+0|
|qa_factoid|4|0|3|1|0|+1|
|qa_stock|4|0|3|0|1|-1|
|recommendation_events|4|0|3|0|1|-1|
|recommendation_locations|4|1|3|0|0|+0|
|takeaway_order|4|0|3|1|0|+1|
|takeaway_query|4|0|4|0|0|+0|
|transport_query|4|2|2|0|0|+0|
|transport_taxi|4|1|3|0|0|+0|
|transport_ticket|4|3|1|0|0|+0|
|transport_traffic|4|2|2|0|0|+0|
|weather_query|4|0|3|1|0|+1|

See the [analysis rule](PLAN.md), [rank test](../slot_calls/RANKS.md) and [input credits](../slot_calls/PLAN.md). The gate is unchanged.
