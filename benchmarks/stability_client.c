/* Public services; internal token/channel state is read-only observability. */
#include "benchmark_common.h"
#include "ua_client_internal.h"
#include "ua_securitypolicy_hybrid.h"
#include <open62541/client_config_default.h>
#include <open62541/plugin/log_stdout.h>
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <time.h>

typedef struct {
    double timestamp_s, latency_us;
    UA_StatusCode status;
    UA_UInt32 old_token, new_token, old_channel, new_channel;
    UA_UInt32 old_generation, new_generation;
    UA_Boolean changed;
} Sample;
static void sleep_ms(unsigned ms) {
    struct timespec delay = {(time_t)(ms / 1000U), (long)(ms % 1000U) * 1000000L};
    while(nanosleep(&delay, &delay) != 0 && errno == EINTR) {}
}
static UA_StatusCode generation(UA_Client *client, BenchmarkPolicy policy,
                                UA_UInt32 *out) {
    *out = 0;
    if(policy != BENCHMARK_POLICY_HYBRID) return UA_STATUSCODE_GOOD;
    UA_HybridChannelRole role;
    return UA_HybridSecurityPolicy_getChannelInfo(client->channel.channelContext,
                                                 &role, out);
}
int main(int argc, char **argv) {
    if(argc != 5) {
        fprintf(stderr, "Usage: %s POLICY DURATION_S REQUESTED_LIFETIME_MS READ_INTERVAL_MS\n",
                argv[0]);
        return EXIT_FAILURE;
    }
    const char *policy_name = argv[1];
    BenchmarkPolicy policy = benchmark_parse_policy(policy_name);
    double duration_s = strtod(argv[2], NULL);
    UA_UInt32 lifetime_ms = (UA_UInt32)strtoul(argv[3], NULL, 10);
    unsigned interval_ms = (unsigned)strtoul(argv[4], NULL, 10);
    if(duration_s <= 0.0 || lifetime_ms < 1000U || !interval_ms)
        return EXIT_FAILURE;
    UA_StatusCode result = UA_STATUSCODE_GOOD;
    UA_Client *client = UA_Client_new();
    UA_Logger logger = UA_Log_Stdout_withLevel(UA_LOGLEVEL_ERROR);
    /* Sleep occurs after each attempt, so this is an upper bound plus margin. */
    size_t capacity = (size_t)(duration_s * 1000.0 / (double)interval_ms) + 128U;
    double *latencies = (double *)calloc(capacity, sizeof(double));
    Sample *samples = (Sample *)calloc(capacity, sizeof(Sample));
    size_t count = 0, attempts = 0, failures = 0, renewals = 0, identity_failures = 0;
    double maximum_us = 0.0, total_us = 0.0;
    int exit_code = EXIT_FAILURE;
    if(!client || !latencies || !samples) goto cleanup;
    UA_Client_getConfig(client)->logging = &logger;
    result = benchmark_configure_client(client, policy, lifetime_ms);
    if(result != UA_STATUSCODE_GOOD) goto cleanup;
    UA_Client_getConfig(client)->logging = &logger;
    result = UA_Client_connect(client, BENCHMARK_SERVER_URL);
    if(result != UA_STATUSCODE_GOOD) goto cleanup;
    UA_UInt32 initial_token = client->channel.securityToken.tokenId;
    UA_UInt32 initial_channel = client->channel.securityToken.channelId;
    UA_UInt32 revised = client->channel.securityToken.revisedLifetime;
    UA_UInt32 current_generation = 0;
    result = generation(client, policy, &current_generation);
    if(result != UA_STATUSCODE_GOOD) goto cleanup;
    UA_UInt32 initial_generation = current_generation;
    struct rusage usage_start, usage_end;
    getrusage(RUSAGE_SELF, &usage_start);
    double start_ms = benchmark_monotonic_ms();
    double end_ms = start_ms + duration_s * 1000.0;
    while(benchmark_monotonic_ms() < end_ms) {
        if(attempts >= capacity) {
            result = UA_STATUSCODE_BADOUTOFMEMORY;
            goto cleanup;
        }
        Sample *s = &samples[attempts++];
        s->old_token = client->channel.securityToken.tokenId;
        s->old_channel = client->channel.securityToken.channelId;
        s->old_generation = current_generation;
        double request_start = benchmark_monotonic_ms();
        s->status = benchmark_read_temperature(client);
        s->latency_us = (benchmark_monotonic_ms() - request_start) * 1000.0;
        s->timestamp_s = (benchmark_monotonic_ms() - start_ms) / 1000.0;
        s->new_token = client->channel.securityToken.tokenId;
        s->new_channel = client->channel.securityToken.channelId;
        UA_StatusCode info = generation(client, policy, &current_generation);
        s->new_generation = current_generation;
        s->changed = s->new_token != s->old_token;
        if(s->status == UA_STATUSCODE_GOOD && info != UA_STATUSCODE_GOOD)
            s->status = info;
        if(s->new_channel != initial_channel || !s->new_token ||
           (policy == BENCHMARK_POLICY_HYBRID &&
            ((s->changed && s->new_generation <= s->old_generation) ||
             (!s->changed && s->new_generation != s->old_generation)))) {
            ++identity_failures;
            if(s->status == UA_STATUSCODE_GOOD) s->status = UA_STATUSCODE_BADINVALIDSTATE;
        }
        if(s->changed && s->status == UA_STATUSCODE_GOOD) ++renewals;
        if(s->status != UA_STATUSCODE_GOOD) {
            ++failures;
        } else {
            latencies[count++] = s->latency_us;
            total_us += s->latency_us;
            if(s->latency_us > maximum_us) maximum_us = s->latency_us;
        }
        sleep_ms(interval_ms);
    }
    double observed_duration_s = (benchmark_monotonic_ms() - start_ms) / 1000.0;
    getrusage(RUSAGE_SELF, &usage_end);
    printf("CPU_TOTALS,%.6f,%.6f,%ld\n", benchmark_cpu_ms(&usage_start), benchmark_cpu_ms(&usage_end), usage_end.ru_maxrss);
    /* File/stdout output follows the entire measured phase. Failures and their
     * durations are retained as well as successful observations. */
    for(size_t i = 0; i < attempts; ++i) {
        Sample *s = &samples[i];
        printf("STABILITY_SAMPLE,%s,%.6f,%.6f,%s,%u,%u,%u,%u,%u,%u,%u\n",
               policy_name, s->timestamp_s, s->latency_us, UA_StatusCode_name(s->status),
               s->old_token, s->new_token, s->old_channel, s->new_channel,
               s->old_generation, s->new_generation, (unsigned)s->changed);
        if(s->changed)
            printf("STABILITY_TOKEN_EVENT,%s,%.6f,%u,%u,%u,%u,%u,%u,%s\n",
                   policy_name, s->timestamp_s, s->old_token, s->new_token,
                   s->old_channel, s->new_channel, s->old_generation, s->new_generation,
                   UA_StatusCode_name(s->status));
    }
    qsort(latencies, count, sizeof(double), benchmark_compare_double);
    printf("STABILITY_SUMMARY,%s,%.3f,%u,%u,%zu,%zu,%.6f,%.6f,%.6f,%.6f,%ld,%zu,%zu,%u,%u,%u,%u,%u,%.6f\n",
           policy_name, duration_s, lifetime_ms, interval_ms, count, failures,
           count ? total_us / (double)count : NAN,
           benchmark_percentile(latencies, count, 0.95), maximum_us,
           benchmark_cpu_ms(&usage_end) - benchmark_cpu_ms(&usage_start), usage_end.ru_maxrss,
           renewals, identity_failures, initial_token, client->channel.securityToken.tokenId,
           initial_generation, current_generation, revised, observed_duration_s);
    result = UA_Client_disconnect(client);
    /* A duration shorter than revised lifetime need not renew. Otherwise an
     * empty renewal count cannot support the claimed continuous-renew test. */
    if(result == UA_STATUSCODE_GOOD && !failures && count &&
       (duration_s * 1000.0 <= (double)revised || renewals > 0))
        exit_code = EXIT_SUCCESS;
cleanup:
    if(exit_code != EXIT_SUCCESS)
        fprintf(stderr, "Stability benchmark failed: %s; failures=%zu, renewals=%zu\n",
                UA_StatusCode_name(result), failures, renewals);
    if(client) UA_Client_delete(client);
    free(latencies);
    free(samples);
    return exit_code;
}
