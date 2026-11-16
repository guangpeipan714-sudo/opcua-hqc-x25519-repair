#include "benchmark_common.h"

#include <open62541/client_config_default.h>
#include <open62541/plugin/log_stdout.h>

#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>

static double
mean(const double *values, size_t count) {
    double total = 0.0;
    for(size_t i = 0; i < count; ++i)
        total += values[i];
    return total / (double)count;
}

int
main(int argc, char **argv) {
    if(argc != 4) {
        fprintf(stderr, "Usage: %s POLICY PAYLOAD_BYTES ITERATIONS\n", argv[0]);
        return EXIT_FAILURE;
    }
    const char *policy_name = argv[1];
    BenchmarkPolicy policy = benchmark_parse_policy(policy_name);
    size_t payload_bytes = (size_t)strtoull(argv[2], NULL, 10);
    size_t iterations = (size_t)strtoull(argv[3], NULL, 10);
    if(payload_bytes == 0 || iterations == 0)
        return EXIT_FAILURE;

    int exit_code = EXIT_FAILURE;
    UA_StatusCode result = UA_STATUSCODE_GOOD;
    UA_Client *client = UA_Client_new();
    UA_ByteString payload = UA_BYTESTRING_NULL;
    double *write_us = NULL;
    double *read_us = NULL;
    if(!client)
        goto cleanup;
    UA_Logger logger = UA_Log_Stdout_withLevel(UA_LOGLEVEL_ERROR);
    UA_Client_getConfig(client)->logging = &logger;
    result = benchmark_configure_client(client, policy, 0);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    UA_Client_getConfig(client)->logging = &logger;

    result = UA_ByteString_allocBuffer(&payload, payload_bytes);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    for(size_t i = 0; i < payload.length; ++i)
        payload.data[i] = (UA_Byte)(i & 0xffU);
    write_us = (double *)calloc(iterations, sizeof(double));
    read_us = (double *)calloc(iterations, sizeof(double));
    if(!write_us || !read_us)
        goto cleanup;

    result = UA_Client_connect(client, BENCHMARK_SERVER_URL);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    for(size_t i = 0; i < 4; ++i) {
        result = benchmark_write_payload(client, &payload);
        if(result == UA_STATUSCODE_GOOD)
            result = benchmark_read_payload(client, payload_bytes);
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
    }

    struct rusage usage_start;
    struct rusage usage_end;
    getrusage(RUSAGE_SELF, &usage_start);
    double phase_start = benchmark_monotonic_ms();
    for(size_t i = 0; i < iterations; ++i) {
        double start = benchmark_monotonic_ms();
        result = benchmark_write_payload(client, &payload);
        write_us[i] = (benchmark_monotonic_ms() - start) * 1000.0;
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
    }
    double write_seconds = (benchmark_monotonic_ms() - phase_start) / 1000.0;

    phase_start = benchmark_monotonic_ms();
    for(size_t i = 0; i < iterations; ++i) {
        double start = benchmark_monotonic_ms();
        result = benchmark_read_payload(client, payload_bytes);
        read_us[i] = (benchmark_monotonic_ms() - start) * 1000.0;
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
    }
    double read_seconds = (benchmark_monotonic_ms() - phase_start) / 1000.0;
    getrusage(RUSAGE_SELF, &usage_end);

    printf("MEASURED_TOTALS,%.9f,%.9f,%.6f,%.6f,%ld\n",write_seconds,read_seconds,benchmark_cpu_ms(&usage_start),benchmark_cpu_ms(&usage_end),usage_end.ru_maxrss);
    for(size_t i=0;i<iterations;i++) {
        printf("PAYLOAD_WRITE_SAMPLE,%zu,%.6f,Good\n",i+1,write_us[i]);
        printf("PAYLOAD_READ_SAMPLE,%zu,%.6f,Good\n",i+1,read_us[i]);
    }
    double write_mean = mean(write_us, iterations);
    double read_mean = mean(read_us, iterations);
    qsort(write_us, iterations, sizeof(double), benchmark_compare_double);
    qsort(read_us, iterations, sizeof(double), benchmark_compare_double);
    double transferred_mib = ((double)payload_bytes * (double)iterations) /
        (1024.0 * 1024.0);
    printf("PAYLOAD,%s,%zu,%zu,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%ld\n",
           policy_name, payload_bytes, iterations,
           write_mean, benchmark_percentile(write_us, iterations, 0.95),
           read_mean, benchmark_percentile(read_us, iterations, 0.95),
           transferred_mib / write_seconds, transferred_mib / read_seconds,
           benchmark_cpu_ms(&usage_end) - benchmark_cpu_ms(&usage_start),
           usage_end.ru_maxrss);
    result = UA_Client_disconnect(client);
    if(result == UA_STATUSCODE_GOOD)
        exit_code = EXIT_SUCCESS;

cleanup:
    if(exit_code != EXIT_SUCCESS && result != UA_STATUSCODE_GOOD)
        fprintf(stderr, "Payload sweep failed: %s\n", UA_StatusCode_name(result));
    if(client)
        UA_Client_delete(client);
    UA_ByteString_memZero(&payload);
    UA_ByteString_clear(&payload);
    free(write_us);
    free(read_us);
    return exit_code;
}
