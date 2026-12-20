#include <open62541/plugin/log_stdout.h>
#include <open62541/plugin/pki_default.h>
#include <open62541/plugin/securitypolicy_default.h>
#include <open62541/server.h>
#include <open62541/server_config_default.h>

#include <stdio.h>
#include <string.h>

#ifndef BENCHMARK_PORT
#define BENCHMARK_PORT 15870
#endif
#define BENCHMARK_STRINGIFY_IMPL(x) #x
#define BENCHMARK_STRINGIFY(x) BENCHMARK_STRINGIFY_IMPL(x)
#define TEMPERATURE_NODE_ID "Motor1.Temperature"
#define PAYLOAD_NODE_ID "Benchmark.Payload"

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

static UA_StatusCode
addBenchmarkNodes(UA_Server *server) {
    UA_Double temperature = 72.0;
    UA_VariableAttributes temperatureAttr = UA_VariableAttributes_default;
    temperatureAttr.displayName = UA_LOCALIZEDTEXT("en-US", "Motor1 Temperature");
    temperatureAttr.dataType = UA_TYPES[UA_TYPES_DOUBLE].typeId;
    temperatureAttr.accessLevel = UA_ACCESSLEVELMASK_READ | UA_ACCESSLEVELMASK_WRITE;
    UA_Variant_setScalar(&temperatureAttr.value, &temperature,
                         &UA_TYPES[UA_TYPES_DOUBLE]);
    UA_StatusCode result = UA_Server_addVariableNode(
        server, UA_NODEID_STRING(1, TEMPERATURE_NODE_ID),
        UA_NODEID_NUMERIC(0, UA_NS0ID_OBJECTSFOLDER),
        UA_NODEID_NUMERIC(0, UA_NS0ID_ORGANIZES),
        UA_QUALIFIEDNAME(1, TEMPERATURE_NODE_ID),
        UA_NODEID_NUMERIC(0, UA_NS0ID_BASEDATAVARIABLETYPE),
        temperatureAttr, NULL, NULL);
    if(result != UA_STATUSCODE_GOOD)
        return result;

    UA_ByteString payload = UA_BYTESTRING_NULL;
    UA_VariableAttributes payloadAttr = UA_VariableAttributes_default;
    payloadAttr.displayName = UA_LOCALIZEDTEXT("en-US", "Benchmark Payload");
    payloadAttr.dataType = UA_TYPES[UA_TYPES_BYTESTRING].typeId;
    payloadAttr.accessLevel = UA_ACCESSLEVELMASK_READ | UA_ACCESSLEVELMASK_WRITE;
    UA_Variant_setScalar(&payloadAttr.value, &payload,
                         &UA_TYPES[UA_TYPES_BYTESTRING]);
    return UA_Server_addVariableNode(
        server, UA_NODEID_STRING(1, PAYLOAD_NODE_ID),
        UA_NODEID_NUMERIC(0, UA_NS0ID_OBJECTSFOLDER),
        UA_NODEID_NUMERIC(0, UA_NS0ID_ORGANIZES),
        UA_QUALIFIEDNAME(1, PAYLOAD_NODE_ID),
        UA_NODEID_NUMERIC(0, UA_NS0ID_BASEDATAVARIABLETYPE),
        payloadAttr, NULL, NULL);
}

int
main(void) {
    UA_ByteString certificate = UA_BYTESTRING_NULL;
    UA_ByteString privateKey = UA_BYTESTRING_NULL;
    UA_ByteString clientCertificate = UA_BYTESTRING_NULL;
    UA_ServerConfig config;
    UA_Server *server = NULL;
    UA_Logger logger = UA_Log_Stdout_withLevel(UA_LOGLEVEL_ERROR);
    UA_StatusCode result;
    int exitCode = 1;
    memset(&config, 0, sizeof(config));

    result = loadFile(SERVER_CERT_PATH, &certificate);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    result = loadFile(SERVER_KEY_PATH, &privateKey);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;

    result = loadFile(CLIENT_CERT_PATH, &clientCertificate);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    result = UA_ServerConfig_setMinimal(&config, BENCHMARK_PORT, &certificate);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    config.logging = &logger;

    /* Limit the benchmark service to the measurement host. */
    UA_String listenUrl = UA_STRING(
        "opc.tcp://127.0.0.1:" BENCHMARK_STRINGIFY(BENCHMARK_PORT));
    UA_Array_delete(config.serverUrls, config.serverUrlsSize,
                    &UA_TYPES[UA_TYPES_STRING]);
    config.serverUrls = NULL;
    config.serverUrlsSize = 0;
    result = UA_Array_copy(&listenUrl, 1, (void**)&config.serverUrls,
                           &UA_TYPES[UA_TYPES_STRING]);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    config.serverUrlsSize = 1;

    /* Explicit trust for both channel and Session peer verification. */
    result = UA_CertificateVerification_Trustlist(&config.secureChannelPKI,
        &clientCertificate, 1, NULL, 0, NULL, 0);
    if(result != UA_STATUSCODE_GOOD) goto configError;
    result = UA_CertificateVerification_Trustlist(&config.sessionPKI,
        &clientCertificate, 1, NULL, 0, NULL, 0);
    if(result != UA_STATUSCODE_GOOD) goto configError;
    UA_String_clear(&config.applicationDescription.applicationUri);
    config.applicationDescription.applicationUri = UA_STRING_ALLOC("urn:hqc-opcua-server");

    result = UA_ServerConfig_addSecurityPolicyBasic256Sha256(
        &config, &certificate, &privateKey);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    result = UA_ServerConfig_addEndpoint(
        &config,
        UA_STRING("http://opcfoundation.org/UA/SecurityPolicy#Basic256Sha256"),
        UA_MESSAGESECURITYMODE_SIGNANDENCRYPT);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    result = UA_ServerConfig_addSecurityPolicyAes128Sha256RsaOaep(
        &config, &certificate, &privateKey);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    result = UA_ServerConfig_addEndpoint(
        &config,
        UA_STRING("http://opcfoundation.org/UA/SecurityPolicy#Aes128_Sha256_RsaOaep"),
        UA_MESSAGESECURITYMODE_SIGNANDENCRYPT);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    result = UA_ServerConfig_addSecurityPolicyAes256Sha256RsaPss(
        &config, &certificate, &privateKey);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    result = UA_ServerConfig_addEndpoint(
        &config,
        UA_STRING("http://opcfoundation.org/UA/SecurityPolicy#Aes256_Sha256_RsaPss"),
        UA_MESSAGESECURITYMODE_SIGNANDENCRYPT);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    result = UA_ServerConfig_addSecurityPolicyHQC128X25519Basic256Sha256(
        &config, &certificate, &privateKey);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;
    result = UA_ServerConfig_addEndpoint(
        &config, UA_STRING(UA_SECURITY_POLICY_HYBRID_URI),
        UA_MESSAGESECURITYMODE_SIGNANDENCRYPT);
    if(result != UA_STATUSCODE_GOOD)
        goto configError;

    server = UA_Server_newWithConfig(&config);
    if(!server)
        goto cleanup;
    result = addBenchmarkNodes(server);
    if(result != UA_STATUSCODE_GOOD)
        goto cleanup;
    result = UA_Server_runUntilInterrupt(server);
    exitCode = (result == UA_STATUSCODE_GOOD) ? 0 : 1;
    goto cleanup;

configError:
    UA_ServerConfig_clean(&config);
cleanup:
    if(server)
        UA_Server_delete(server);
    UA_ByteString_clear(&certificate);
    UA_ByteString_clear(&clientCertificate);
    UA_ByteString_memZero(&privateKey);
    UA_ByteString_clear(&privateKey);
    return exitCode;
}

