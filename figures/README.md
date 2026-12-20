# Current manuscript figures

The [SVG directory](svg/) follows the numbering in the revised manuscript. The first three diagrams have editable [Mermaid sources](mermaid/). The data guide lists the units and calculations for [Figures 4–6 and 8–12](../evidence/plotdata/README.md).

| Figure | Subject | Source or measurements |
| --- | --- | --- |
| [1](svg/Fig01_transcript_replay.svg) | Transaction matching and replay detection | [Mermaid](mermaid/Fig01_transcript_replay.md) |
| [2](svg/Fig02_repair_handshake.svg) | Repair handshake and token switch | [Mermaid](mermaid/Fig02_repair_handshake.md) |
| [3](svg/Fig03_repair_symbolic_model.svg) | Symbolic model | [Mermaid](mermaid/Fig03_repair_symbolic_model.md) |
| [4](svg/Fig04_end_to_end.svg) | End-to-end connection | [CSV](../evidence/plotdata/Fig04_05_connection.csv) |
| [5](svg/Fig05_channel_establishment.svg) | Channel establishment | [CSV](../evidence/plotdata/Fig04_05_connection.csv) |
| [6](svg/Fig06_microbenchmark.svg) | Operation timings | [CSV](../evidence/plotdata/Fig06_microbenchmark.csv) |
| [7](svg/Fig07_parameter_sweep.svg) | Four KEM configurations | [CSV](../evidence/parameter_sweep/samples.csv) |
| [8](svg/Fig08_payload_latency.svg) | Payload latency | [CSV](../evidence/plotdata/Fig08_09_payload.csv) |
| [9](svg/Fig09_payload_throughput.svg) | Payload throughput | [CSV](../evidence/plotdata/Fig08_09_payload.csv) |
| [10](svg/Fig10_concurrency.svg) | Concurrent reads | [CSV](../evidence/plotdata/Fig10_concurrency.csv) |
| [11](svg/Fig11_renewal_distribution.svg) | Explicit renewal | [CSV](../evidence/plotdata/Fig11_explicit_renewal.csv) |
| [12](svg/Fig12_automatic_renewal.svg) | Automatic renewal | [CSV](../evidence/plotdata/Fig12_automatic_renewal.csv) |
| [13](svg/Fig13_switch_contrast.svg) | Reads with and without a token switch | [CSV](../evidence/figures/data/onehour.csv) |

## Regenerate the plots with bundled scripts

From the repository root, use Python 3.11 or later with NumPy and Matplotlib installed. Choose a separate output directory.

```sh
python3 -B evidence/figures/plots.py build/plots
```

The script renders Figures 6, 7, 12 and 13. The other plots are distributed with their SVGs, numerical inputs and calculation rules. [Earlier plotting files](legacy/) retain the previous numbering for comparison. The older full-campaign scripts require external analysis directories.
