/* Public services; private channel state is observed read-only for real rollover. */
#include "benchmark_common.h"
#include "ua_client_internal.h"
#include "ua_securitypolicy_hybrid.h"
#include <open62541/client_config_default.h>
#include <open62541/plugin/log_stdout.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <time.h>

static void sleep_ms(UA_UInt32 ms) {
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
    if(argc != 4) {
        fprintf(stderr, "Usage: %s POLICY CYCLES REQUESTED_LIFETIME_MS\n", argv[0]);
        return EXIT_FAILURE;
    }
    const char *policy_name = argv[1];
    BenchmarkPolicy policy = benchmark_parse_policy(policy_name);
    size_t cycles = (size_t)strtoull(argv[2], NULL, 10);
    UA_UInt32 lifetime_ms = (UA_UInt32)strtoul(argv[3], NULL, 10);
    if(!cycles || lifetime_ms < 1000U)
        return EXIT_FAILURE;
    UA_StatusCode result = UA_STATUSCODE_GOOD;
    UA_Client *client = NULL;
    UA_Logger logger = UA_Log_Stdout_withLevel(UA_LOGLEVEL_ERROR);
    double *renewal_ms = (double *)calloc(cycles, sizeof(double));
    size_t successes = 0;
    int exit_code = EXIT_FAILURE;
    if(!renewal_ms) goto cleanup;
    struct rusage usage_start, usage_end;
    getrusage(RUSAGE_SELF, &usage_start);
    for(size_t i = 0; i < cycles; ++i) {
        /* Independent fresh channel for each forced-renew sample. Successive
         * automatic renewals are measured separately by stability_client. */
        client = UA_Client_new();
        if(!client) goto cleanup;
        UA_Client_getConfig(client)->logging = &logger;
        result = benchmark_configure_client(client, policy, lifetime_ms);
        if(result != UA_STATUSCODE_GOOD) goto cleanup;
        UA_Client_getConfig(client)->logging = &logger;
        result = UA_Client_connect(client, BENCHMARK_SERVER_URL);
        if(result != UA_STATUSCODE_GOOD) goto cleanup;
        UA_UInt32 old_token = client->channel.securityToken.tokenId;
        UA_UInt32 old_channel = client->channel.securityToken.channelId;
        UA_UInt32 revised = client->channel.securityToken.revisedLifetime;
        UA_UInt32 old_generation = 0, new_generation = 0;
        result = generation(client, policy, &old_generation);
        if(result != UA_STATUSCODE_GOOD || !old_token || !old_channel || !revised) {
            if(result == UA_STATUSCODE_GOOD) result = UA_STATUSCODE_BADINVALIDSTATE;
            goto cleanup;
        }
        /* No iterate during wait: no automatic renewal before timed trigger.
         * Wait follows actual revised lifetime, rather than the request. */
        sleep_ms((UA_UInt32)((double)revised * 0.80));
        double start = benchmark_monotonic_ms();
        UA_StatusCode trigger = UA_Client_renewSecureChannel(client);
        UA_StatusCode wait_status = trigger;
        UA_StatusCode read_status = UA_STATUSCODE_BADINVALIDSTATE;
        UA_Boolean read_attempted = false;
        /* The public trigger is asynchronous. Wait for a token switch before
         * the read, whose response then exercises the newly installed epoch. */
        if(trigger == UA_STATUSCODE_GOOD) {
            double deadline = start + 10000.0;
            while(client->channel.securityToken.tokenId == old_token &&
                  wait_status == UA_STATUSCODE_GOOD &&
                  benchmark_monotonic_ms() < deadline)
                wait_status = UA_Client_run_iterate(client, 1);
            if(wait_status == UA_STATUSCODE_GOOD &&
               client->channel.securityToken.tokenId == old_token)
                wait_status = UA_STATUSCODE_BADTIMEOUT;
        }
        double token_switch_ms = benchmark_monotonic_ms();
        double read_start_ms = token_switch_ms;
        if(wait_status == UA_STATUSCODE_GOOD) {
            read_start_ms = benchmark_monotonic_ms();
            read_attempted = true;
            read_status = benchmark_read_temperature(client);
        }
        double read_end_ms = benchmark_monotonic_ms();
        renewal_ms[i] = token_switch_ms - start;
        printf("RENEWAL_TIMING,%s,%zu,%.9f,%.9f,%.6f,%.9f,%.9f,%.6f,0x%08x,0x%08x,0x%08x\n",
               policy_name, i+1, start, token_switch_ms, renewal_ms[i],
               read_start_ms, read_end_ms, (read_end_ms-read_start_ms)*1000.0,
               (unsigned)trigger, (unsigned)wait_status, (unsigned)read_status);
        UA_UInt32 new_token = client->channel.securityToken.tokenId;
        UA_UInt32 new_channel = client->channel.securityToken.channelId;
        UA_StatusCode info = generation(client, policy, &new_generation);
        result = trigger != UA_STATUSCODE_GOOD ? trigger :
            (wait_status != UA_STATUSCODE_GOOD ? wait_status : read_status);
        if(result == UA_STATUSCODE_GOOD && info != UA_STATUSCODE_GOOD) result = info;
        if(result == UA_STATUSCODE_GOOD &&
           (new_token == old_token || new_channel != old_channel ||
            (policy == BENCHMARK_POLICY_HYBRID && new_generation <= old_generation)))
            result = UA_STATUSCODE_BADINVALIDSTATE;
        /* First five fields retain old schema; following fields are nonsecret. */
        printf("RENEWAL_SAMPLE,%s,%zu,%.6f,%s,%u,%u,%u,%u,%u,%u,%u,%s,%s,%s\n",
               policy_name, i + 1, renewal_ms[i], UA_StatusCode_name(result),
               revised, old_channel, new_channel, old_token, new_token,
               old_generation, new_generation, UA_StatusCode_name(trigger),
               UA_StatusCode_name(wait_status),
               read_attempted ? UA_StatusCode_name(read_status) : "NotAttempted");
        fflush(stdout);
        if(result != UA_STATUSCODE_GOOD) goto cleanup;
        ++successes;
        result = UA_Client_disconnect(client);
        UA_Client_delete(client);
        client = NULL;
        if(result != UA_STATUSCODE_GOOD) goto cleanup;
    }
    getrusage(RUSAGE_SELF, &usage_end);
    printf("CPU_TOTALS,%.6f,%.6f,%ld\n", benchmark_cpu_ms(&usage_start), benchmark_cpu_ms(&usage_end), usage_end.ru_maxrss);
    double total = 0.0;
    for(size_t i = 0; i < successes; ++i) total += renewal_ms[i];
    qsort(renewal_ms, successes, sizeof(double), benchmark_compare_double);
    printf("RENEWAL_SUMMARY,%s,%zu,%zu,%.6f,%.6f,%.6f,%.6f,%ld\n",
           policy_name, cycles, successes, total / (double)successes,
           benchmark_percentile(renewal_ms, successes, 0.95),
           benchmark_percentile(renewal_ms, successes, 0.99),
           benchmark_cpu_ms(&usage_end) - benchmark_cpu_ms(&usage_start),
           usage_end.ru_maxrss);
    exit_code = EXIT_SUCCESS;
cleanup:
    if(exit_code != EXIT_SUCCESS)
        fprintf(stderr, "Renewal benchmark failed: %s\n", UA_StatusCode_name(result));
    if(client) UA_Client_delete(client);
    free(renewal_ms);
    return exit_code;
}

