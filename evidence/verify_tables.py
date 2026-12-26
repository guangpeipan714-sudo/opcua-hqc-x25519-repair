"""Recalculate Tables 6, 7 and 13 and the client resource means with Python 3.11+."""
import csv
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parent / "measurements"


def read(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sample(rows, policy, n):
    group = [r for r in rows if r["policy"] == policy]
    assert len(group) == len({r["replicate"] for r in group}) == n
    return group


def means(rows, fields):
    return [fmean(float(r[name]) for r in rows) for name in fields]


def check(label, values, expected, digits):
    values = [round(v, d) for v, d in zip(values, digits, strict=True)]
    print(label, *values)
    assert values == expected, (label, values, expected)


def opening():
    wire = read("opn.csv")
    assert len(wire) == 600
    assert all(int(r["opn_request_bytes"]) + int(r["opn_response_bytes"])
               == int(r["opn_total_bytes"]) for r in wire)
    for policy, sizes in {"Basic": [1635, 1641, 3276], "AES-128": [1642, 1648, 3290],
                          "AES-256": [1641, 1647, 3288], "Repair": [4451, 7017, 11468]}.items():
        data = sample([r for r in wire if r["batch"] == "followup"], policy, 100)
        fields = ("opn_request_bytes", "opn_response_bytes", "opn_total_bytes")
        check("Table 6 (B) " + policy, means(data, fields), sizes, [0] * 3)
    connection = read("initial_connection.csv")
    for policy, rtt, times in [
            ("Basic", 1.692, [4.364, 1.484, 5.849, 160.557, 95.315, 250.125]),
            ("Repair", 10.391, [19.648, 1.926, 21.575, 131.246, 94.833, 251.729])]:
        initial = sample([r for r in wire if r["batch"] == "initial"], policy, 100)
        check("Initial RTT (ms) " + policy, means(initial, ["opn_proxy_rtt_ms"]), [rtt], [3])
        group = sample(connection, policy, 10)
        fields = ("sc_connect_to_open_ms", "session_open_to_activated_ms", "full_connect_ms",
                  "first_read_us", "read_mean_us", "write_mean_us")
        assert all(float(r[fields[0]]) + float(r[fields[1]]) <= float(r[fields[2]]) for r in group)
        check("Table 7 " + policy, means(group, fields), times, [3] * 6)


def resources():
    data = read("client_resources.csv")
    for policy, expected in [("Basic", [77.026, 8.450]), ("Repair", [83.050, 9.000])]:
        cpu, memory = means(sample(data, policy, 10), ["client_cpu_ms_connect_and_business",
                                                      "client_sampled_vmhwm_kib"])
        check("Client CPU (ms) and peak (MiB) " + policy, [cpu, memory / 1024], expected, [3, 3])
    data = read("onehour_resources.csv")
    assert len(data) == 35821
    for role, expected in [("client", [0.0542, 19.9273, 9215.87, 9216, 0]),
                           ("server", [0.0469, 19.9317, 11263.99, 11264, 0])]:
        times = [float(r["monotonic_s"]) for r in data]
        cpu = [float(r[role + "_cpu_s"]) for r in data]
        rss = [int(x) if (x := r[role + "_rss_kib"]) else None for r in data]
        elapsed = times[-1] - times[0]
        rate = 100 * (cpu[-1] - cpu[0]) / elapsed
        peak = area = duration = 0.0
        for i in range(1, len(times)):
            dt = times[i] - times[i-1]
            assert dt > 0
            peak = max(peak, 100 * (cpu[i] - cpu[i-1]) / dt)
            if rss[i-1] is not None and rss[i] is not None:
                area += (rss[i-1] + rss[i]) * dt / 2
                duration += dt
        valid = [v for t, v in zip(times, rss) if v is not None]
        first = next(v for t, v in zip(times, rss) if t - times[0] >= 60 and v is not None)
        check("Table 13 " + role, [rate, peak, area / duration, max(valid), valid[-1] - first],
              expected, [4, 4, 2, 0, 0])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable validation.")
    opening()
    resources()
