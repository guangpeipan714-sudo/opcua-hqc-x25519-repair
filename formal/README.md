# Repair ProVerif models

`models/repair_normal.pv` contains the complete normal-scenario model and all 17 queries. Each `repair_normal_Qxx.pv` retains one of those queries and the same complete protocol process. The models are the exact archived inputs used for the reported checks. `model_manifest.json` lists the query definitions and SHA-256 digests.

## Verify the inputs

Run this from the repository root with Python 3.10 or newer. This check can run on any platform and does not start ProVerif.

```text
python formal/run_queries.py --check-models
```

## Reproduce the solver runs

The runner uses native Windows Python 3.10 or newer and the official Windows ProVerif 2.05 executable. Obtain it from the [official ProVerif distribution](https://bblanche.gitlabpages.inria.fr/proverif/) and check the executable SHA-256 against the pin below.

```text
702273912616a46919d5a2ecd0c5465cffdea9ff66296171d44d01d1700b8894
```

From the repository root, supply the path to the independently installed executable.

```powershell
python formal/run_queries.py --proverif 'C:/tools/proverif-2.05/proverif.exe'
```

Append `--only Q16 Q17` to run a subset. All queries run one at a time with a wall-clock limit of 180 s, a peak working set limit of 5500 MiB, and at least 6000 MiB of available physical memory before launch. The runner saves status, timing, resources and output hashes under `formal/runs/`. It discards temporary solver output after classification.

## Recorded outcome

[Measured results](measured_results.json) summarizes the two archived Windows runs. Twelve security queries and two renewal-reachability checks were marked PASS. Q07–Q09 reached the working set limit and were marked INCONCLUSIVE. Q16 and Q17 were marked PASS because ProVerif returned raw `false` and reconstructed the corresponding ISSUE-to-RENEW execution. That checks reachability of a single modeled renewal for each role. The JSON contains timings and SHA-256 digests of the archived input and solver streams.

See [the source-model mapping](SOURCE_MODEL_REVIEW.md) for the scope of the proof model.
