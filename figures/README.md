# Paper figures

`svg/` contains the vector artwork for Figures 1–13. Figures 1–3 show the conventional OPC UA handshake, the Repair handshake, and the symbolic model. Figures 1 and 2 use the notation in the final manuscript.

To regenerate Figures 1–3, run from this directory with Python 3. No third-party packages are needed.

```sh
python3 draw_protocol_figures.py generated
```

`data/` contains the plot inputs for Figures 4–13. Each CSV has the same filename stem as its SVG.

| Figures | Plot inputs |
| --- | --- |
| 4–5 | Full connection time and time to open the secure channel in the four-policy experiment |
| 6 | Timing summary for 22 cryptographic and supporting operations in the initial microbenchmark |
| 7–8 | Read latency and useful Read throughput by ByteString payload size |
| 9 | Aggregate Read throughput by concurrent client count |
| 10–11 | Individual explicit-renewal measurements and Read timings during automatic renewal |
| 12–13 | Application-layer OPN message sizes, client CPU time, and sampled peak resident memory |

The four-policy data use `Basic`, `Aes128`, `Aes256`, and `V2` or `Hybrid` for Basic256Sha256, Aes128_Sha256_RsaOaep, Aes256_Sha256_RsaPss, and Repair, respectively. The `source` column in the renewal tables records relative experiment-log identifiers.
