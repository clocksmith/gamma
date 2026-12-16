# Serving a full prompt with half the experts on each side

Calibration base. Active expert bytes per side 7,835,222,016. Staging 125,411,328 B.
Peak tracked GPU buffers 13,512,629,600 B. Largest sampled process RSS 8,735,031,296 B.
Load through pipeline creation 51.920 s including the first expert audit. Both audits together 13.776 s.

All 64 factual traces and the three restored prefix histories matched their respective references.

| Method | Native /16 | Changed texts vs full | Output tokens | Upload GB | GB at six | Saving % | Saving per tail input % | Route IDs MB | Post-first upload B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| timed | 16 | 1 | 676 | 84.749 | 279.995 | 69.73 | 69.96 | 3.118 | 0 |
| fresh | 16 | 3 | 680 | 85.006 | 285.274 | 70.20 | 70.02 | 3.118 | 0 |
| shots | 16 | 0 | 656 | 112.558 | 286.881 | 60.76 | 60.76 | 3.118 | 0 |

| Method | Wall s per 16 | Six s per 16 | Median / p90 / worst ms | First ms | Tail ms | Peer ms |
|---|---:|---:|---:|---:|---:|---:|
| timed | 127.816 | 169.862 | 7890.37 / 9613.43 / 9858.56 | 1962.75 | 6025.20 | 0.000 |
| fresh | 128.999 | 172.238 | 8068.56 / 9698.14 / 9974.23 | 2005.88 | 6056.18 | 0.000 |
| shots | 129.767 | 170.214 | 8181.54 / 9543.17 / 10130.87 | 2216.62 | 5893.30 | 0.000 |

Different sessions. Totals count 16 requests averaged across two orders. No inference on speed.
Shared bank passes the quality and 20% traffic screen.
