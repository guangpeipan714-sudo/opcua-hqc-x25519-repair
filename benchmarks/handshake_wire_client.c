#include "benchmark_common.h"

#include <open62541/client.h>
#include <open62541/plugin/log_stdout.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    double start_ms;
    double channel_open_ms;
    double session_active_ms;
    UA_SecureChannelState previous_channel;
    UA_SessionState previous_session;
} ConnectionTiming;

static ConnectionTiming timing;

static void
state_callback(UA_Client *client, UA_SecureChannelState channel_state,
               UA_SessionState session_state, UA_StatusCode connect_status) {
    (void)client;
    (void)connect_status;
    double now = benchmark_monotonic_ms();
    if(channel_state == UA_SECURECHANNELSTATE_OPEN &&
       timing.previous_channel != UA_SECURECHANNELSTATE_OPEN)
        timing.channel_open_ms = now;
    if(session_state == UA_SESSIONSTATE_ACTIVATED &&
       timing.previous_session != UA_SESSIONSTATE_ACTIVATED)
        timing.session_active_ms = now;
    timing.previous_channel = channel_state;
    timing.previous_session = session_state;
}

int
main(int argc, char **argv) {
    if(argc != 4) {
        fprintf(stderr, "Usage: %s POLICY SERVER_URL RUN_ID\n", argv[0]);
        return EXIT_FAILURE;
    }

    const char *policy_name = argv[1];
    const char *server_url = argv[2];
    const char *run_id = argv[3];
    BenchmarkPolicy policy = benchmark_parse_policy(policy_name);
    UA_Client *client = UA_Client_new();
    if(!client)
        return EXIT_FAILURE;

    UA_Logger logger = UA_Log_Stdout_withLevel(UA_LOGLEVEL_ERROR);
    UA_StatusCode result = benchmark_configure_client(client, policy, 0);
    UA_ClientConfig *config = UA_Client_getConfig(client);
    config->logging = &logger;
    config->stateCallback = state_callback;
    config->timeout = 10000;
    if(result != UA_STATUSCODE_GOOD) {
        UA_Client_delete(client);
        return EXIT_FAILURE;
    }

    memset(&timing, 0, sizeof(timing));
    timing.start_ms = benchmark_monotonic_ms();
    result = UA_Client_connect(client, server_url);
    double end_ms = benchmark_monotonic_ms();
    if(result != UA_STATUSCODE_GOOD ||
       timing.channel_open_ms <= timing.start_ms ||
       timing.session_active_ms <= timing.channel_open_ms) {
        fprintf(stderr, "%s run %s failed: %s\n", policy_name, run_id,
                UA_StatusCode_name(result));
        UA_Client_delete(client);
        return EXIT_FAILURE;
    }

    double secure_channel_ms = timing.channel_open_ms - timing.start_ms;
    double session_ms = timing.session_active_ms - timing.channel_open_ms;
    double connect_ms = end_ms - timing.start_ms;
    printf("CONNECTION_TIMING,%.9f,%.9f,%.9f,%.9f\n", timing.start_ms, timing.channel_open_ms, timing.session_active_ms, end_ms);
    printf("%s,%s,%.6f,%.6f,%.6f,GOOD\n", run_id, policy_name,
           secure_channel_ms, session_ms, connect_ms);

    (void)UA_Client_disconnect(client);
    UA_Client_delete(client);
    return EXIT_SUCCESS;
}
