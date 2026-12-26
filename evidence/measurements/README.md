# Connection measurements, resources and implementation checks

The first four CSV files contain selected observations from the frozen loopback campaign. The policy labels Basic, AES-128, AES-256 and Repair correspond to Basic, Aes128, Aes256 and Hybrid in the acquisition records. Replicate numbers restart for each policy, batch and workload.

| File | Manuscript | Observations |
|---|---|---|
| [opn.csv](opn.csv) | Table 6 and Section 6.2 | 100 openings per policy in each batch, 200 initial and 400 follow-up |
| [initial_connection.csv](initial_connection.csv) | Table 7 | 10 runs per policy in the initial two-policy batch |
| [client_resources.csv](client_resources.csv) | Section 6.4 | 10 runs per policy in the four-policy follow-up |
| [onehour_resources.csv](onehour_resources.csv) | Table 13 | 35,821 process samples from the first one-hour run |

## Reading the measurements

For Table 6, select `batch=followup` and average each byte count by policy. The proxy counted the UA chunks of the target OpenSecureChannel request and response. For the two proxy round-trip times in Section 6.2, average `opn_proxy_rtt_ms` by policy in `batch=initial`.

For Table 7, average each timing column by policy. Channel opening and full connection both start just before the call to `UA_Client_connect`. Channel opening ends at the OPEN callback, the session phase runs from OPEN to the ACTIVATED callback, and full connection ends when the call returns successfully. The time from ACTIVATED to return accounts for the small difference between the full interval and the sum of the first two intervals. Each run includes one first Read, 1,000 steady Reads and 128 Writes of 64 KiB. The suffixes `_ms` and `_us` denote milliseconds and microseconds. Figure 4 reports a separate batch.

For Section 6.4, average the client process CPU time in milliseconds across runs per policy. Each run reports the higher of two sampled client memory high-water marks. Average those values by policy and divide by 1,024 to convert KiB to MiB.

Both policies in Table 13 shared the same client and server processes. The sampling window includes startup and shutdown. For each process, use the recorded monotonic clock in seconds and cumulative CPU time in seconds. Mean utilization is 100 times the change in CPU time divided by the elapsed time between the first and last samples. The peak is the largest such percentage over consecutive samples. One full core corresponds to 100%.

Resident set size (RSS) is in KiB. The final client RSS field is empty because the sampler did not report a value. For the time-weighted mean, use consecutive samples with RSS at both endpoints. Multiply their average RSS by the interval length, sum these products and divide by the sum of the included interval lengths. Report the highest valid sample as the peak. Subtract the first RSS observed at least 60 seconds after sampling began from the last valid RSS for the change.

## Separate 15-pair pilot

[pilot_768.csv](pilot_768.csv) contains the 30 measured observations from the pilot in Section 6.3. Each replicate pairs HQC-1 (HQC-128) with ML-KEM-768. The order seed was 20261127 and two warm-up pairs were discarded. The `within_block` field gives the execution order. For this comparison, add the two OPN byte counts for one exchange. Subtract ML-KEM-768 from HQC-128 within each replicate and average the 15 differences. The renewal gap was 9.144 ms (pointwise 95% t interval 8.810 to 9.477 ms, 14 degrees of freedom). The pilot is separate from both the 15-pair ML-KEM-512 batch and the 24-block comparison in Table 9.

## Implementation checks

[implementation_checks.json](implementation_checks.json) summarizes the existing checks for Tables 10 and 11. Its fields contain observations, status codes and aggregate counts. The tests have different units and scopes. For example, the 146 API checks were assertions across one opening and two renewals. The 17 token state checks used SecurityPolicy None in process.

- The certificate group uses the eight earlier test conditions rerun against the final release. The source calls this group `historical_certificate_controls`. The observed SDK status and the test outcome have separate fields. An expected rejection counts as a pass.
- Table 11 combines two normal SignAndEncrypt controls with three Repair fault cases on a dedicated loopback server. The initial fault run failed the normal connection/Read prerequisite in all three cases, before a fault could be evaluated. The reported observations come from `retry01`, with a 2,000 ms client timeout. The final Read in each case used a fresh connection. The earlier proxy tests are a separate series.
- The completed clean restart run (`retry02`) used two fresh trusted connections to the original build and retained the same store. The indexed build separately recorded 4,095 to 4,097 entries and then 4,097 to 4,099 across two server starts. The offline storage tests exercised another process and simulated synchronization failure. In `fsync_fixture`, `previous_status` refers to a previously committed entry. The status codes 0x00000000, 0x80040000 and 0x80130000 denote Good, BadResourceUnavailable and BadSecurityChecksFailed, respectively.
- Packet checks cover the recorded captures and the three specified search patterns. The indexed test results and offline derivation comparisons appear in [indexed/checks.json](../indexed/checks.json) and [kdf_check.json](../kdf_check.json).

## Acquisition records

The following identifiers locate the inputs in the original campaign archive `campaign_20261119/experiments/`. This supplement contains selected columns and omits local paths, process identifiers and unrelated log fields.

- Initial batch — `analysis/20261119T070716807106Z/`
- Four-policy follow-up — `paper_four_policy_20261120T031116746330Z/analysis/20261120T033220834672Z/`
- First one-hour run — `raw_data/onehour/duration3600/attempt001/client.resources.jsonl`

Opening measurements come from each batch's `wire_metrics.csv`. Connection and client resource columns come from `case_metrics.csv` with `phase=end_to_end`. The column names retain the original metric names. The one-hour values agree with `analysis/paper_stability_tables_20261120T031053772237Z/results.json`.

The pilot comes from `revision_experiments_20261127/same_framework_run/samples.csv`. Implementation summaries use the following records in `campaign_20261119/` along with the two linked files above.

| Checks | Source records |
|---|---|
| Captures | `captures/verified_aggregate.json`, `experiments/analysis/paper_pcap_protection_20261120T030907454142Z/results.json` and the follow-up batch's `comparison_evidence.json` |
| Normal TCP, certificates and synchronization | `security_results.json` groups `normal_tcp_configuration`, `historical_certificate_controls` and `local_fsync_fault` |
| Repair fault controls and clean restart | `paper_transport_controls_20261120T031618698454Z_retry01` and `normal_restart_20261119T115307Z_retry02` |
| API and state checks | `positive_hybrid_api_20261119T120529054652Z`, `token_state_20261119T115614547842Z`, `generation_boundary_20261119T115709Z` and `paper_x25519_20261120T033221190104Z` |
| Original storage | `paper_persistence_20261120T030936341364Z` and `store_post_commit_crash_20261119T115824780480Z` |

The last three rows refer to subdirectories of `security/execution/`. They use `results.json`, except for `result.json` in the token state directory and `provenance.json` in the persistence directory.
