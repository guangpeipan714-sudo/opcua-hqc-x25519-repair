#include <open62541/client.h>
#include <open62541/client_config_default.h>
#include <open62541/client_highlevel.h>
#include <open62541/plugin/log_stdout.h>
#include <open62541/plugin/securitypolicy_default.h>

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>

#define SERVER_URL "opc.tcp://127.0.0.1:15870"
#define TEMPERATURE_NODE_ID "Motor1.Temperature"
#define PAYLOAD_NODE_ID "Benchmark.Payload"

typedef enum { POLICY_NONE, POLICY_BASIC256SHA256, POLICY_AES128, POLICY_AES256, POLICY_HYBRID } BenchmarkPolicy;

typedef struct {
    double connectStartMs;
    double secureChannelOpenMs;
    double sessionActivatedMs;
    UA_SecureChannelState previousChannelState;
    UA_SessionState previousSessionState;
} ConnectionTiming;

static ConnectionTiming connectionTiming;

static double
monotonicMilliseconds(void) {
    struct timespec value;
    clock_gettime(CLOCK_MONOTONIC, &value);
    return (double)value.tv_sec * 1000.0 + (double)value.tv_nsec / 1000000.0;
}

static void
stateCallback(UA_Client *client, UA_SecureChannelState channelState,
              UA_SessionState sessionState, UA_StatusCode connectStatus) {
    (void)client;
    (void)connectStatus;
    double now = monotonicMilliseconds();
    if(channelState == UA_SECURECHANNELSTATE_OPEN &&
       connectionTiming.previousChannelState != UA_SECURECHANNELSTATE_OPEN)
        connectionTiming.secureChannelOpenMs = now;
    if(sessionState == UA_SESSIONSTATE_ACTIVATED &&
       connectionTiming.previousSessionState != UA_SESSIONSTATE_ACTIVATED)
        connectionTiming.sessionActivatedMs = now;
    connectionTiming.previousChannelState = channelState;
    connectionTiming.previousSessionState = sessionState;
}

static double
cpuMilliseconds(const struct rusage *usage) {
    return (double)usage->ru_utime.tv_sec * 1000.0 +
        (double)usage->ru_utime.tv_usec / 1000.0 +
        (double)usage->ru_stime.tv_sec * 1000.0 +
        (double)usage->ru_stime.tv_usec / 1000.0;
}

static int
compareDouble(const void *left, const void *right) {
    double a = *(const double *)left;
    double b = *(const double *)right;
    return (a > b) - (a < b);
}

static double
percentile(const double *sorted, size_t count, double fraction) {
    double index = fraction * (double)(count - 1);
    size_t lower = (size_t)floor(index);
    size_t upper = (size_t)ceil(index);
    if(lower == upper)
        return sorted[lower];
    return sorted[lower] + (sorted[upper] - sorted[lower]) *
        (index - (double)lower);
}

static UA_StatusCode
loadFile(const char *path, UA_ByteString *buffer) {
    FILE *file = fopen(path, "rb");
    if(!file)
        return UA_STATUSCODE_BADNOTFOUND;
    if(fseek(file, 0, SEEK_END) != 0) {
        fclose(file);
        return UA_STATUSCODE_BADUNEXPECTEDERROR;
    }
    long size = ftell(file);
    if(size <= 0 || fseek(file, 0, SEEK_SET) != 0) {
        fclose(file);
        return UA_STATUSCODE_BADUNEXPECTEDERROR;
    }
    UA_StatusCode result = UA_ByteString_allocBuffer(buffer, (size_t)size);
    if(result == UA_STATUSCODE_GOOD &&
       fread(buffer->data, 1, buffer->length, file) != buffer->length) {
        UA_ByteString_clear(buffer);
        result = UA_STATUSCODE_BADUNEXPECTEDERROR;
    }
    fclose(file);
    return result;
}

static BenchmarkPolicy
parsePolicy(const char *name) {
    if(strcmp(name, "None") == 0)
        return POLICY_NONE;
    if(strcmp(name, "Basic256Sha256") == 0)
        return POLICY_BASIC256SHA256;
    if(strcmp(name, "Aes128_Sha256_RsaOaep") == 0)
        return POLICY_AES128;
    if(strcmp(name, "Aes256_Sha256_RsaPss") == 0)
        return POLICY_AES256;
    if(strcmp(name, "Hybrid") == 0)
        return POLICY_HYBRID;
    fprintf(stderr, "Unknown policy: %s\n", name);
    exit(EXIT_FAILURE);
}

static UA_StatusCode
readTemperature(UA_Client *client) {
    UA_Variant value;
    UA_Variant_init(&value);
    UA_StatusCode result = UA_Client_readValueAttribute(
        client, UA_NODEID_STRING(1, TEMPERATURE_NODE_ID), &value);
    if(result == UA_STATUSCODE_GOOD &&
       !UA_Variant_hasScalarType(&value, &UA_TYPES[UA_TYPES_DOUBLE]))
        result = UA_STATUSCODE_BADTYPEMISMATCH;
    UA_Variant_clear(&value);
    return result;
}

static UA_StatusCode
writePayload(UA_Client *client, UA_ByteString *payload) {
    UA_Variant value;
    UA_Variant_init(&value);
    UA_Variant_setScalar(&value, payload, &UA_TYPES[UA_TYPES_BYTESTRING]);
    return UA_Client_writeValueAttribute(
        client, UA_NODEID_STRING(1, PAYLOAD_NODE_ID), &value);
}

int
main(int argc, char **argv) {
    if(argc != 5) {
        fprintf(stderr, "Usage: %s POLICY READ_ITERATIONS THROUGHPUT_ITERATIONS PAYLOAD_BYTES\n",
                argv[0]);
        return EXIT_FAILURE;
    }
    const char *policyName = argv[1];
    BenchmarkPolicy policy = parsePolicy(policyName);
    size_t readIterations = (size_t)strtoull(argv[2], NULL, 10);
    size_t throughputIterations = (size_t)strtoull(argv[3], NULL, 10);
    size_t payloadBytes = (size_t)strtoull(argv[4], NULL, 10);
    if(readIterations == 0 || throughputIterations == 0 || payloadBytes == 0)
        return EXIT_FAILURE;

    UA_ByteString certificate = UA_BYTESTRING_NULL;
    UA_ByteString privateKey = UA_BYTESTRING_NULL;
    UA_ByteString serverCertificate = UA_BYTESTRING_NULL;
    UA_ByteString payload = UA_BYTESTRING_NULL;
    double *latencies = NULL;
    double *writeLatencies = NULL;
    UA_Client *client = NULL;
    UA_Logger logger = UA_Log_Stdout_withLevel(UA_LOGLEVEL_ERROR);
    UA_StatusCode result = UA_STATUSCODE_GOOD;
    const char *stage = "initialization";
    int exitCode = EXIT_FAILURE;

    client = UA_Client_new();
    if(!client)
        goto cleanup;
    UA_ClientConfig *config = UA_Client_getConfig(client);
    config->logging = &logger;
    config->stateCallback = stateCallback;
    if(policy != POLICY_NONE) {
        result = loadFile(CLIENT_CERT_PATH, &certificate);
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
        result = loadFile(CLIENT_KEY_PATH, &privateKey);
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
        result = loadFile(SERVER_CERT_PATH, &serverCertificate);
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
        result = UA_ClientConfig_setDefaultEncryption(
            config, certificate, privateKey, &serverCertificate, 1, NULL, 0);
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
        config->logging = &logger;
        UA_String_clear(&config->clientDescription.applicationUri);
        config->clientDescription.applicationUri = UA_STRING_ALLOC("urn:hqc:client");
        config->securityMode = UA_MESSAGESECURITYMODE_SIGNANDENCRYPT;
        UA_String_clear(&config->securityPolicyUri);
        if(policy == POLICY_BASIC256SHA256) {
            config->securityPolicyUri = UA_STRING_ALLOC(
                "http://opcfoundation.org/UA/SecurityPolicy#Basic256Sha256");
        } else if(policy == POLICY_AES128) {
            config->securityPolicyUri = UA_STRING_ALLOC(
                "http://opcfoundation.org/UA/SecurityPolicy#Aes128_Sha256_RsaOaep");
        } else if(policy == POLICY_AES256) {
            config->securityPolicyUri = UA_STRING_ALLOC(
                "http://opcfoundation.org/UA/SecurityPolicy#Aes256_Sha256_RsaPss");
        } else {
            result = UA_ClientConfig_addSecurityPolicyHQC128X25519Basic256Sha256(
                config, &certificate, &privateKey);
            if(result != UA_STATUSCODE_GOOD)
                goto cleanup;
            config->securityPolicyUri = UA_STRING_ALLOC(UA_SECURITY_POLICY_HYBRID_URI);
        }
    } else {
        config->securityMode = UA_MESSAGESECURITYMODE_NONE;
        UA_String_clear(&config->securityPolicyUri);
        config->securityPolicyUri = UA_STRING_ALLOC(
            "http://opcfoundation.org/UA/SecurityPolicy#None");
    }
    config->logging = &logger;
    config->stateCallback = stateCallback;

    latencies = (double *)calloc(readIterations, sizeof(double));
    writeLatencies = (double *)calloc(throughputIterations,sizeof(double));
    if(!latencies || !writeLatencies)
        goto cleanup;
    result = UA_ByteString_allocBuffer(&payload, payloadBytes);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    for(size_t i = 0; i < payload.length; ++i)
        payload.data[i] = (UA_Byte)(i & 0xffU);

    struct rusage usageStart;
    struct rusage usageEnd;
    getrusage(RUSAGE_SELF, &usageStart);
    memset(&connectionTiming, 0, sizeof(connectionTiming));
    connectionTiming.connectStartMs = monotonicMilliseconds();
    stage = "connection and Session establishment";
    result = UA_Client_connect(client, SERVER_URL);
    double connectReturnMs = monotonicMilliseconds();
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    if(connectionTiming.secureChannelOpenMs <= connectionTiming.connectStartMs ||
       connectionTiming.sessionActivatedMs <= connectionTiming.secureChannelOpenMs) {
        result = UA_STATUSCODE_BADINVALIDSTATE;
        goto cleanup;
    }
    double secureChannelMs = connectionTiming.secureChannelOpenMs -
        connectionTiming.connectStartMs;
    double sessionMs = connectionTiming.sessionActivatedMs -
        connectionTiming.secureChannelOpenMs;

    stage = "first MSG Read";
    double firstReadStartMs = monotonicMilliseconds();
    result = readTemperature(client);
    double firstReadEndMs = monotonicMilliseconds();
    printf("FIRST_READ_SAMPLE,%.9f,%.9f,%.6f,%s,0x%08x\n",
           firstReadStartMs, firstReadEndMs,
           (firstReadEndMs-firstReadStartMs)*1000.0,
           UA_StatusCode_name(result), (unsigned)result);
    if(result != UA_STATUSCODE_GOOD) goto cleanup;
    stage = "read warm-up";
    for(size_t i = 0; i < 20; ++i) {
        result = readTemperature(client);
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
    }
    stage = "throughput warm-up";
    for(size_t i = 0; i < 4; ++i) {
        result = writePayload(client, &payload);
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
    }

    stage = "timed reads";
    double readTotalUs = 0.0;
    for(size_t i = 0; i < readIterations; ++i) {
        double start = monotonicMilliseconds();
        result = readTemperature(client);
        latencies[i] = (monotonicMilliseconds() - start) * 1000.0;
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
        readTotalUs += latencies[i];
    }
    /* Raw order retained until after all timed phases. */

    stage = "timed throughput writes";
    double start = monotonicMilliseconds();
    for(size_t i = 0; i < throughputIterations; ++i) {
        double itemStart = monotonicMilliseconds();
        result = writePayload(client, &payload);
        writeLatencies[i]=(monotonicMilliseconds()-itemStart)*1000.0;
        if(result != UA_STATUSCODE_GOOD)
            goto cleanup;
    }
    double throughputSeconds = (monotonicMilliseconds() - start) / 1000.0;
    double transferredMiB = ((double)payloadBytes * (double)throughputIterations) /
        (1024.0 * 1024.0);
    double throughputMiBs = transferredMiB / throughputSeconds;
    getrusage(RUSAGE_SELF, &usageEnd);
    double clientCpuMs = cpuMilliseconds(&usageEnd) - cpuMilliseconds(&usageStart);

    printf("OVERALL_TIMING,%.9f,%.9f,%.6f,%.6f,%.6f,%.6f\n",
           connectionTiming.connectStartMs, connectReturnMs,
           secureChannelMs, sessionMs,
           connectReturnMs-connectionTiming.connectStartMs,
           (firstReadEndMs-firstReadStartMs)*1000.0);
    printf("CONNECTION_TIMING,%.9f,%.9f,%.9f\n", connectionTiming.connectStartMs, connectionTiming.secureChannelOpenMs, connectionTiming.sessionActivatedMs);
    printf("MEASURED_TOTALS,%.9f,%.6f,%.6f,%ld\n",throughputSeconds,cpuMilliseconds(&usageStart),cpuMilliseconds(&usageEnd),usageEnd.ru_maxrss);
    for(size_t i=0;i<readIterations;i++) printf("READ_SAMPLE,%zu,%.6f,Good\n",i+1,latencies[i]);
    for(size_t i=0;i<throughputIterations;i++) printf("WRITE_SAMPLE,%zu,%.6f,Good\n",i+1,writeLatencies[i]);
    qsort(latencies,readIterations,sizeof(double),compareDouble);
    stage = "disconnect";
    result = UA_Client_disconnect(client);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    printf("%s,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%zu,%zu,%zu,%.6f,%ld\n",
           policyName, secureChannelMs, sessionMs,
           readTotalUs / (double)readIterations,
           percentile(latencies, readIterations, 0.50),
           percentile(latencies, readIterations, 0.95),
           throughputMiBs, readIterations, throughputIterations, payloadBytes,
           clientCpuMs, usageEnd.ru_maxrss);
    exitCode = EXIT_SUCCESS;

cleanup:
    if(exitCode != EXIT_SUCCESS && result != UA_STATUSCODE_GOOD)
        fprintf(stderr, "%s benchmark failed during %s: %s\n", policyName,
                stage, UA_StatusCode_name(result));
    if(client)
        UA_Client_delete(client);
    free(latencies);
    free(writeLatencies);
    UA_ByteString_memZero(&payload);
    UA_ByteString_clear(&payload);
    UA_ByteString_clear(&certificate);
    UA_ByteString_memZero(&privateKey);
    UA_ByteString_clear(&privateKey);
    UA_ByteString_clear(&serverCertificate);
    return exitCode;
}

