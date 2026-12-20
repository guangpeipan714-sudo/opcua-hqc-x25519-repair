# Repair verification records

## Current concurrent model

[The current manifest](../evidence/replicated/manifest.json) pairs each of the 17 direct queries with a baseline input, the model used for Table 4 and its solver log. Each revised model adds `set preciseActions = trueWithoutArgsInNames.` to the corresponding input under [models](models/). The runs used ProVerif 2.05, a 125 s limit per query and a 2,800 MiB working-set limit.

| Query | Recorded result |
| --- | --- |
| [Q07](../evidence/replicated/Q07.log) | Response origin proved in 50.969 s |
| [Q08](../evidence/replicated/Q08.log) | Direct injective correspondence inconclusive in 9.297 s |
| [Q09](../evidence/replicated/Q09.log) | Agreement on identities, request, response and master secret proved in 52.282 s |
| [Q16](../evidence/replicated/Q16.log) and [Q17](../evidence/replicated/Q17.log) | Both renewal events reachable. The solver returns false for the unreachability claims. |

Each model contains one query. To repeat a query from the repository root, supply your [ProVerif 2.05](https://bblanche.gitlabpages.inria.fr/proverif/) executable.

```sh
proverif evidence/replicated/Q08.pv
```

The direct run could establish request origin but could neither prove injectivity nor reconstruct a counterexample. The [separate one-connection control](../evidence/single_connection/) restricts concurrency. Its Q08 result does not establish the concurrent claim.

## Conditional Q08 result

The [composition check](../evidence/composition/verify.py) uses ProVerif 2.05 and Python bindings for Z3 (measured version 5.5.0). Set `PROVERIF` to the path of the executable. Choose an output directory that does not yet exist.

```sh
python3 -B evidence/composition/verify.py --proverif "$PROVERIF" --out new-proof
```

The [recorded run](../evidence/composition/results/verification.json) reproduced an inconclusive direct result in 9.257 s. Z3 checked an invariant for a locked, append-only store. ProVerif then proved Q08 in 10.575 s with the uniqueness property supplied as an axiom. The correspondence between lock operations and model transitions was checked manually. [Storage tests](../evidence/indexed/) cover selected implementation behaviors separately.

## Original campaign from 19 November 2026

The following instructions apply to the original model and preserve the earlier solver limits and results for comparison.

`models/repair_normal.pv` contains the complete normal-scenario model and all 17 queries. Each `repair_normal_Qxx.pv` retains one query and the same protocol process. [The model manifest](model_manifest.json) records all input hashes.

### Verify the original inputs

From the repository root, run the model integrity check with Python 3.10 or newer. The check reads and hashes the model files without starting the solver.

```text
python -B formal/run_queries.py --check-models
```

### Reproduce the original solver runs

Use native Windows Python 3.10 or newer and the Windows ProVerif 2.05 executable from the [official distribution](https://bblanche.gitlabpages.inria.fr/proverif/). The runner checks the executable against this SHA-256 digest.

```text
702273912616a46919d5a2ecd0c5465cffdea9ff66296171d44d01d1700b8894
```

From the repository root, supply the path to the installed executable.

```powershell
python -B formal/run_queries.py --proverif 'C:/tools/proverif-2.05/proverif.exe'
```

Append `--only Q16 Q17` to select a subset. By default, the runner executes queries one at a time with a wall-clock limit of 180 s and a peak working set limit of 5500 MiB. It requires at least 6000 MiB of available physical memory at launch and records the run configuration, solver streams and per-query results under `formal/runs/`.

### Original recorded outcome

[Measured results](measured_results.json) records the 17 outcomes from the original campaign. Twelve security queries and the two renewal reachability checks passed. Q07 and Q09 reached the 180 s wall limit on their latest runs after earlier working-set stops. ProVerif completed Q08 with an inconclusive response. Q16 and Q17 returned raw `false` for the corresponding unreachability queries and reconstructed ISSUE-to-RENEW traces for the client and server.

The evidence paths in the JSON are relative to the sealed `campaign_20261119` archive, which holds the original results and solver streams. The JSON gives the SHA-256 digests of the runner, model inputs and both solver streams, along with measured timings and resource diagnostics. [The source-model mapping](SOURCE_MODEL_REVIEW.md) describes the abstractions behind these outcomes.
