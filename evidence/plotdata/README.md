# Data for Figures 4–5 and 7–11 and the steady Read comparisons in Section 6.4

These UTF-8 CSV files retain the recorded numerical precision. Figure 5 uses the initial analysis batch 20261119T070716807106Z. The other figures use four-policy batch 20261120T031116746330Z, analysis 20261120T033220834672Z. Replicate numbers restart for each policy and condition.

| Display label | Recorded policy |
| --- | --- |
| Basic | Basic256Sha256 |
| AES-128 | Aes128_Sha256_RsaOaep |
| AES-256 | Aes256_Sha256_RsaPss |
| Repair | Hybrid (HQC-128 and X25519) |

## Reading the files

The figure CSVs retain the filenames from commit 4c73c8b7. The first column gives the numbering in the revised paper. The submission archive also includes the steady Read run means described below.

| Figure | CSV | Observation and calculation |
| --- | --- | --- |
| 4 | Fig04_05_connection.csv | Each policy has 10 runs. Both clocks start at the connect call. Figure 4 shows the SecureChannel OPEN callback and the return of `UA_Client_connect` after session activation. Both intervals include discovery and TCP setup. Times are in ms. |
| 5 | Fig06_microbenchmark.csv | Each operation has 200 timed calls after 10 warm-ups. The point is the arithmetic mean in microseconds and the line spans the minimum and maximum. The calls are serial measurements within one process. |
| 7 and 8 | Fig08_09_payload.csv | Each policy and payload size has eight runs. Figure 7 uses mean Read latency per run in microseconds. Figure 8 uses useful payload bytes read divided by 1,048,576 and elapsed seconds, in MiB/s. Average the run throughputs directly. |
| 9 | Fig10_concurrency.csv | Each policy and client count has five groups. A group reports successful Reads divided by seconds from first client start to last client finish. |
| 10 | Fig11_explicit_renewal.csv | Each policy has 25 times in ms from the explicit renewal trigger to the observed token change. Plot every time. For sorted observations, the quartiles and median are values 7, 13 and 19. Whiskers end at the most extreme observations within 1.5 interquartile ranges of the box. |
| 11 | Fig12_automatic_renewal.csv | Overlay three runs per policy. Plot elapsed seconds against latency in microseconds divided by 1,000 to obtain ms. A value of 1 in token_changed marks a triangle when TokenId differed across the Read. A value of 0 marks a dot. |

For Figures 4, 7, 8 and 9, compute the arithmetic mean within each policy and condition. Use the sample standard deviation divided by the square root of the run count for the standard error. For the two-sided 95% interval, add and subtract the standard error times the Student t critical value. The frozen analysis used 2.262157163 for 10 runs, 2.364624252 for eight runs and 2.776445105 for five groups.

## Read statistics in Sections 6.4, 6.5, 6.7 and 6.8

Run `python3 -B evidence/verify_read_stats.py` from the extracted archive root with Python 3.11 or later. The check uses the standard library and reads the CSVs offline.

For Section 6.4, [section_6_4_steady_read.csv](section_6_4_steady_read.csv) contains 40 rows from the four-policy batch. We selected `phase=end_to_end` and `metric=read_mean_us` from `case_metrics.csv` and checked each value against the corresponding client output. The `recorded_policy` column retains the short batch labels Basic, Aes128, Aes256 and Hybrid. The `policy` and `replicate` columns identify the same runs as in Fig04_05_connection.csv.

Each row gives the mean of 1,000 steady Reads in microseconds. For each baseline, subtract its run mean from the Repair mean at the same replicate number. The 10 paired differences give a pointwise 95% Student t interval and a two-sided paired t test with nine degrees of freedom. Apply the Holm adjustment to the three p values together.

For the short runs, pool the Repair calls in Fig12_automatic_renewal.csv. For each one-hour run, use [onehour.csv](../figures/data/onehour.csv) and match Hybrid to Basic256Sha256 by run and attempt. The script computes P95 and P99 by linear interpolation at zero-based rank (n − 1)p, checks whether the observed ranges of switch and other Reads overlap, and reports paired mean differences in milliseconds. Basic ran first in each one-hour pair.

## Figure 5 operation index

Indices follow the figure from top to bottom. The timer pair measures two clock reads.

| Index | Operation | Index | Operation |
| ---: | --- | ---: | --- |
| 1 | HQC-128 key generation | 12 | Master secret |
| 2 | HQC-128 encapsulation | 13 | Client-to-server keys |
| 3 | HQC-128 decapsulation | 14 | Server-to-client keys |
| 4 | X25519 key generation | 15 | Confirmation MAC |
| 5 | X25519 agreement | 16 | Confirmation key and MAC |
| 6 | Encode client envelope | 17 | AES-256-CBC encryption |
| 7 | Decode client envelope | 18 | AES-256-CBC decryption |
| 8 | Encode server envelope | 19 | HMAC generation |
| 9 | Decode server envelope | 20 | HMAC verification |
| 10 | Request digest | 21 | SHAKE256 expansion |
| 11 | Transcript digest | 22 | Timer pair |

## Cross-checks

The connection, operation, payload and concurrency observations come from the two batches’ case_metrics.csv records. The renewal files use renewal_samples.csv and stability_samples.csv. We checked the run means and confidence limits against summary.csv, the operation summaries against operations.csv and all 7,109 automatic Read observations against short.csv. We also matched the plotted values, error bars, quartiles, whiskers and switch markers to the corresponding SVG figures.
