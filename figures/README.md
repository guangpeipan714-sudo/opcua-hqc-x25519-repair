# Current manuscript figures

The [SVG directory](svg/) follows the revised manuscript. The first three diagrams have editable [Mermaid sources](mermaid/). The [data guide](../evidence/plotdata/README.md) lists units and calculations for Figures 4–5 and 7–11. The CSV filenames retain the original numbering. Figures 4 and 5 in the earlier version now share Figure 4, and Figures 6–13 became Figures 5–12.

| Figure | Subject | Source or measurements |
| --- | --- | --- |
| [1](svg/Fig01_transcript_replay.svg) | Transaction matching and replay detection | [Mermaid](mermaid/Fig01_transcript_replay.md) |
| [2](svg/Fig02_repair_handshake.svg) | Repair handshake and token switch | [Mermaid](mermaid/Fig02_repair_handshake.md) |
| [3](svg/Fig03_repair_symbolic_model.svg) | Symbolic model | [Mermaid](mermaid/Fig03_repair_symbolic_model.md) |
| [4](svg/Fig04_connection.svg) | Time to channel opening and return from the connect call | [CSV](../evidence/plotdata/Fig04_05_connection.csv) |
| [5](svg/Fig05_microbenchmark.svg) | Operation timings | [CSV](../evidence/plotdata/Fig06_microbenchmark.csv) |
| [6](svg/Fig06_parameter_sweep.svg) | Four KEM configurations | [CSV](../evidence/parameter_sweep/samples.csv) |
| [7](svg/Fig07_payload_latency.svg) | Payload latency | [CSV](../evidence/plotdata/Fig08_09_payload.csv) |
| [8](svg/Fig08_payload_throughput.svg) | Payload throughput | [CSV](../evidence/plotdata/Fig08_09_payload.csv) |
| [9](svg/Fig09_concurrency.svg) | Concurrent reads | [CSV](../evidence/plotdata/Fig10_concurrency.csv) |
| [10](svg/Fig10_renewal_distribution.svg) | Explicit renewal | [CSV](../evidence/plotdata/Fig11_explicit_renewal.csv) |
| [11](svg/Fig11_automatic_renewal.svg) | Automatic renewal | [CSV](../evidence/plotdata/Fig12_automatic_renewal.csv) |
| [12](svg/Fig12_switch_contrast.svg) | Reads with and without a token switch | [CSV](../evidence/figures/data/onehour.csv) |

## Regenerate the plots with bundled scripts

Run these commands from the repository root with Python 3.11 or later, NumPy and Matplotlib 3.7 or later.

```sh
python3 -B evidence/plot_opening.py evidence/plotdata build/plots
python3 -B evidence/figures/plots.py build/plots
python3 -B evidence/plot_read_contrasts.py build/plots
```

The first command renders Figures 4 and 5. The second renders Figures 6, 11 and 12. The third renders the graphical abstract and checks the counts above 10 and 15 ms. For Figures 7–10, use the supplied SVGs, numerical inputs and calculation rules. [Earlier plotting files](legacy/) retain the previous numbering for comparison. The older full-campaign scripts require external analysis directories.
