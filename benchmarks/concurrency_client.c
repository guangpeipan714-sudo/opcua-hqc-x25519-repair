#include "benchmark_common.h"

#include <open62541/client_config_default.h>
#include <open62541/plugin/log_stdout.h>

#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

static void
sleep_until(double target_ms) {
    while(1) {
        double remaining = target_ms - benchmark_monotonic_ms();
        if(remaining <= 0.0)
            return;
        struct timespec delay;
        delay.tv_sec = (time_t)(remaining / 1000.0);
        delay.tv_nsec = (long)((remaining - (double)delay.tv_sec * 1000.0) * 1e6);
        nanosleep(&delay, NULL);
    }
}

int
main(int argc, char **argv) {
    if(argc != 4) {
        fprintf(stderr, "Usage: %s POLICY DURATION_MS START_MONOTONIC_MS\n", argv[0]);
        return EXIT_FAILURE;
    }
    const char *policy_name = argv[1];
    BenchmarkPolicy policy = benchmark_parse_policy(policy_name);
    double duration_ms = strtod(argv[2], NULL);
    double start_ms = strtod(argv[3], NULL);
    if(duration_ms <= 0.0)
        return EXIT_FAILURE;

    UA_StatusCode result = UA_STATUSCODE_GOOD;
    UA_Client *client = UA_Client_new();
    UA_Logger logger = UA_Log_Stdout_withLevel(UA_LOGLEVEL_ERROR);
    double *latencies = NULL;
    size_t capacity = 16384;
    size_t count = 0;
    int exit_code = EXIT_FAILURE;
    if(!client)
        goto cleanup;
    UA_Client_getConfig(client)->logging = &logger;
    result = benchmark_configure_client(client, policy, 0);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    UA_Client_getConfig(client)->logging = &logger;
    result = UA_Client_connect(client, BENCHMARK_SERVER_URL);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    latencies = (double *)malloc(capacity * sizeof(double));
    if(!latencies)
        goto cleanup;

    for(size_t i=0;i<20;i++) {
        result=benchmark_read_temperature(client);
        if(result!=UA_STATUSCODE_GOOD) goto cleanup;
    }
    const char *ready=getenv("BENCH_READY_FILE");
    const char *gate=getenv("BENCH_START_FILE");
    if(ready && gate) {
        FILE *f=fopen(ready,"w"); if(!f) goto cleanup;
        fprintf(f,"ready\n"); fclose(f);
        for(;;) {
            f=fopen(gate,"r");
            if(f) { int n=fscanf(f,"%lf",&start_ms); fclose(f); if(n==1) break; }
            struct timespec delay={0,1000000}; nanosleep(&delay,NULL);
        }
    }
    sleep_until(start_ms);
    struct rusage usage_start;
    struct rusage usage_end;
    getrusage(RUSAGE_SELF, &usage_start);
    double actual_start = benchmark_monotonic_ms();
    double end_ms = actual_start + duration_ms;
    double total_us = 0.0;
    while(benchmark_monotonic_ms() < end_ms) {
        if(count == capacity) {
            capacity *= 2;
            double *grown = (double *)realloc(latencies, capacity * sizeof(double));
            if(!grown)
                goto cleanup;
            latencies = grown;
        }
        double request_start = benchmark_monotonic_ms();
        result = benchmark_read_temperature(client);
        double latency_us = (benchmark_monotonic_ms() - request_start) * 1000.0;
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
        latencies[count++] = latency_us;
        total_us += latency_us;
    }
    double elapsed_ms = benchmark_monotonic_ms() - actual_start;
    getrusage(RUSAGE_SELF, &usage_end);
    printf("CPU_TOTALS,%.6f,%.6f,%ld\n",benchmark_cpu_ms(&usage_start),benchmark_cpu_ms(&usage_end),usage_end.ru_maxrss);
    printf("WINDOW,%.6f,%.6f,%.6f\n",start_ms,actual_start,actual_start+elapsed_ms);
    for(size_t i=0;i<count;i++) printf("CONCURRENCY_SAMPLE,%zu,%.6f,Good\n",i+1,latencies[i]);
    qsort(latencies,count,sizeof(double),benchmark_compare_double);
    printf("CONCURRENCY,%s,%zu,%.6f,%.6f,%.6f,%.6f,%.6f,%ld\n",
           policy_name, count, elapsed_ms, total_us / (double)count,
           benchmark_percentile(latencies, count, 0.95),
           benchmark_cpu_ms(&usage_end) - benchmark_cpu_ms(&usage_start),
           1000.0 * (double)count / elapsed_ms, usage_end.ru_maxrss);
    result = UA_Client_disconnect(client);
    if(result == UA_STATUSCODE_GOOD)
        exit_code = EXIT_SUCCESS;

cleanup:
    if(exit_code != EXIT_SUCCESS && result != UA_STATUSCODE_GOOD)
        fprintf(stderr, "Concurrency client failed: %s\n", UA_StatusCode_name(result));
    if(client)
        UA_Client_delete(client);
    free(latencies);
    return exit_code;
}
