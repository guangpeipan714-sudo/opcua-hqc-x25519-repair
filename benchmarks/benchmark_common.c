#include "benchmark_common.h"

#include <open62541/client_config_default.h>
#include <open62541/client_highlevel.h>
#include <open62541/plugin/securitypolicy_default.h>

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static UA_StatusCode
load_file(const char *path, UA_ByteString *buffer) {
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

double
benchmark_monotonic_ms(void) {
    struct timespec value;
    clock_gettime(CLOCK_MONOTONIC, &value);
    return (double)value.tv_sec * 1000.0 + (double)value.tv_nsec / 1000000.0;
}

double
benchmark_cpu_ms(const struct rusage *usage) {
    return (double)usage->ru_utime.tv_sec * 1000.0 +
        (double)usage->ru_utime.tv_usec / 1000.0 +
        (double)usage->ru_stime.tv_sec * 1000.0 +
        (double)usage->ru_stime.tv_usec / 1000.0;
}

int
benchmark_compare_double(const void *left, const void *right) {
    double a = *(const double *)left;
    double b = *(const double *)right;
    return (a > b) - (a < b);
}

double
benchmark_percentile(const double *sorted, size_t count, double fraction) {
    if(count == 0)
        return NAN;
    double index = fraction * (double)(count - 1);
    size_t lower = (size_t)floor(index);
    size_t upper = (size_t)ceil(index);
    if(lower == upper)
        return sorted[lower];
    return sorted[lower] + (sorted[upper] - sorted[lower]) *
        (index - (double)lower);
}

BenchmarkPolicy
benchmark_parse_policy(const char *name) {
    if(strcmp(name, "None") == 0)
        return BENCHMARK_POLICY_NONE;
    if(strcmp(name, "Basic256Sha256") == 0)
        return BENCHMARK_POLICY_BASIC256SHA256;
    if(strcmp(name, "Aes128_Sha256_RsaOaep") == 0)
        return BENCHMARK_POLICY_AES128;
    if(strcmp(name, "Aes256_Sha256_RsaPss") == 0)
        return BENCHMARK_POLICY_AES256;
    if(strcmp(name, "Hybrid") == 0)
        return BENCHMARK_POLICY_HYBRID;
    fprintf(stderr, "Unknown policy: %s\n", name);
    exit(EXIT_FAILURE);
}

UA_StatusCode
benchmark_configure_client(UA_Client *client, BenchmarkPolicy policy,
                           UA_UInt32 secure_channel_lifetime_ms) {
    UA_ClientConfig *config = UA_Client_getConfig(client);
    if(policy == BENCHMARK_POLICY_NONE) {
        config->securityMode = UA_MESSAGESECURITYMODE_NONE;
        UA_String_clear(&config->securityPolicyUri);
        config->securityPolicyUri = UA_STRING_ALLOC(
            "http://opcfoundation.org/UA/SecurityPolicy#None");
        if(secure_channel_lifetime_ms)
            config->secureChannelLifeTime = secure_channel_lifetime_ms;
        return UA_STATUSCODE_GOOD;
    }

    UA_ByteString certificate = UA_BYTESTRING_NULL;
    UA_ByteString private_key = UA_BYTESTRING_NULL;
    UA_ByteString server_certificate = UA_BYTESTRING_NULL;
    UA_StatusCode result = load_file(CLIENT_CERT_PATH, &certificate);
    if(result == UA_STATUSCODE_GOOD)
        result = load_file(CLIENT_KEY_PATH, &private_key);
    if(result == UA_STATUSCODE_GOOD)
        result = load_file(SERVER_CERT_PATH, &server_certificate);
    if(result == UA_STATUSCODE_GOOD)
        result = UA_ClientConfig_setDefaultEncryption(
            config, certificate, private_key, &server_certificate, 1, NULL, 0);
    if(result == UA_STATUSCODE_GOOD) {
        UA_String_clear(&config->clientDescription.applicationUri);
        config->clientDescription.applicationUri = UA_STRING_ALLOC("urn:hqc:client");
        config->securityMode = UA_MESSAGESECURITYMODE_SIGNANDENCRYPT;
        UA_String_clear(&config->securityPolicyUri);
        if(policy == BENCHMARK_POLICY_BASIC256SHA256) {
            config->securityPolicyUri = UA_STRING_ALLOC(
                "http://opcfoundation.org/UA/SecurityPolicy#Basic256Sha256");
        } else if(policy == BENCHMARK_POLICY_AES128) {
            config->securityPolicyUri = UA_STRING_ALLOC(
                "http://opcfoundation.org/UA/SecurityPolicy#Aes128_Sha256_RsaOaep");
        } else if(policy == BENCHMARK_POLICY_AES256) {
            config->securityPolicyUri = UA_STRING_ALLOC(
                "http://opcfoundation.org/UA/SecurityPolicy#Aes256_Sha256_RsaPss");
        } else {
            result = UA_ClientConfig_addSecurityPolicyHQC128X25519Basic256Sha256(
                config, &certificate, &private_key);
            if(result == UA_STATUSCODE_GOOD)
                config->securityPolicyUri = UA_STRING_ALLOC(
                    UA_SECURITY_POLICY_HYBRID_URI);
        }
        if(secure_channel_lifetime_ms)
            config->secureChannelLifeTime = secure_channel_lifetime_ms;
    }
    UA_ByteString_clear(&certificate);
    UA_ByteString_memZero(&private_key);
    UA_ByteString_clear(&private_key);
    UA_ByteString_clear(&server_certificate);
    return result;
}

UA_StatusCode
benchmark_read_temperature(UA_Client *client) {
    UA_Variant value;
    UA_Variant_init(&value);
    UA_StatusCode result = UA_Client_readValueAttribute(
        client, UA_NODEID_STRING(1, BENCHMARK_TEMPERATURE_NODE_ID), &value);
    if(result == UA_STATUSCODE_GOOD &&
       !UA_Variant_hasScalarType(&value, &UA_TYPES[UA_TYPES_DOUBLE]))
        result = UA_STATUSCODE_BADTYPEMISMATCH;
    UA_Variant_clear(&value);
    return result;
}

UA_StatusCode
benchmark_read_payload(UA_Client *client, size_t expected_length) {
    UA_Variant value;
    UA_Variant_init(&value);
    UA_StatusCode result = UA_Client_readValueAttribute(
        client, UA_NODEID_STRING(1, BENCHMARK_PAYLOAD_NODE_ID), &value);
    if(result == UA_STATUSCODE_GOOD) {
        if(!UA_Variant_hasScalarType(&value, &UA_TYPES[UA_TYPES_BYTESTRING])) {
            result = UA_STATUSCODE_BADTYPEMISMATCH;
        } else {
            const UA_ByteString *payload = (const UA_ByteString *)value.data;
            if(payload->length != expected_length)
                result = UA_STATUSCODE_BADUNEXPECTEDERROR;
        }
    }
    UA_Variant_clear(&value);
    return result;
}

UA_StatusCode
benchmark_write_payload(UA_Client *client, UA_ByteString *payload) {
    UA_Variant value;
    UA_Variant_init(&value);
    UA_Variant_setScalar(&value, payload, &UA_TYPES[UA_TYPES_BYTESTRING]);
    return UA_Client_writeValueAttribute(
        client, UA_NODEID_STRING(1, BENCHMARK_PAYLOAD_NODE_ID), &value);
}
