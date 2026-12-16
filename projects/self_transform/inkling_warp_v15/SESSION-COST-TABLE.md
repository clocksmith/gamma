# What is paid once, and what repeats?

| Method | Prepare and save s | One snapshot B | 16 CPU updates s | With named search s | Warm 16 s | Per request s |
|---|---:|---:|---:|---:|---:|---:|
| timed | 1.26 | 7,372,904 | 335.62 | 2676.81 | 185.76 | 11.610 |
| fresh | 1.17 | 7,372,904 | 319.21 | 3258.79 | 189.34 | 11.834 |
| shots | 16.37 | 91,916,064 | 0.00 | 0.00 | 185.83 | 11.614 |

Number of full batches with at least 5% lower modeled time than **each** alternative. Descriptive arithmetic only.

| One-time components charged | Timed | Fresh | Examples |
|---|---:|---:|---:|
| Already warm | none | none | none |
| Build cache | none | none | none |
| Build cache and pay updates | none | none | 1 to 32 |
| Build cache and pay named search | none | none | 1 to 270 |

One batch repeats all 16 requests. This projection assumes equal prices for serial CPU and GPU seconds. It omits some development costs. Search charges are different historical experiments.
