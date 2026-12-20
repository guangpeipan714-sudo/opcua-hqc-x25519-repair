#ifndef PERFORMANCE_BENCHMARK_COMMON_H
#define PERFORMANCE_BENCHMARK_COMMON_H

#include <open62541/client.h>
#include <open62541/types.h>

#include <stddef.h>
#include <sys/resource.h>

#define BENCHMARK_SERVER_URL "opc.tcp://127.0.0.1:15870"
#define BENCHMARK_TEMPERATURE_NODE_ID "Motor1.Temperature"
#define BENCHMARK_PAYLOAD_NODE_ID "Benchmark.Payload"

typedef enum {
    BENCHMARK_POLICY_NONE,
    BENCHMARK_POLICY_BASIC256SHA256,
    BENCHMARK_POLICY_AES128,
    BENCHMARK_POLICY_AES256,
    BENCHMARK_POLICY_HYBRID
} BenchmarkPolicy;

double benchmark_monotonic_ms(void);
double benchmark_cpu_ms(const struct rusage *usage);
int benchmark_compare_double(const void *left, const void *right);
double benchmark_percentile(const double *sorted, size_t count, double fraction);
BenchmarkPolicy benchmark_parse_policy(const char *name);
UA_StatusCode benchmark_configure_client(UA_Client *client,
                                         BenchmarkPolicy policy,
                                         UA_UInt32 secure_channel_lifetime_ms);
UA_StatusCode benchmark_read_temperature(UA_Client *client);
UA_StatusCode benchmark_read_payload(UA_Client *client, size_t expected_length);
UA_StatusCode benchmark_write_payload(UA_Client *client, UA_ByteString *payload);

#endif
