#ifndef OPEN62541_UA_SECURITYPOLICY_HYBRID_H
#define OPEN62541_UA_SECURITYPOLICY_HYBRID_H

#include <open62541/plugin/securitypolicy_default.h>

#include "hybrid_kem.h"

_UA_BEGIN_DECLS

#ifndef UA_SECURITY_POLICY_HYBRID_NAME
# define UA_SECURITY_POLICY_HYBRID_NAME \
    "HQC128X25519Basic256Sha256V2"
#endif
#ifndef UA_SECURITY_POLICY_HYBRID_URI
# define UA_SECURITY_POLICY_HYBRID_URI \
    "urn:open62541:SecurityPolicy#HQC128X25519Basic256Sha256V2"
#endif

typedef enum {
    UA_HYBRID_STATE_UNINITIALIZED = 0,
    UA_HYBRID_STATE_IDLE,
    UA_HYBRID_STATE_CLIENT_MATERIAL_READY,
    UA_HYBRID_STATE_SERVER_MATERIAL_READY,
    UA_HYBRID_STATE_MASTER_SECRET_READY,
    UA_HYBRID_STATE_KEYS_DERIVED,
    UA_HYBRID_STATE_FAILED
} UA_HybridSecurityState;

typedef enum {
    UA_HYBRID_ROLE_UNKNOWN = 0,
    UA_HYBRID_ROLE_CLIENT,
    UA_HYBRID_ROLE_SERVER
} UA_HybridChannelRole;

/* The private fields, including all ephemeral private keys, stay internal. */
typedef struct UA_HybridChannelContext UA_HybridChannelContext;

#ifndef UA_ENABLE_HYBRID_SECURITYPOLICY
UA_EXPORT UA_StatusCode
UA_SecurityPolicy_HQC128X25519Basic256Sha256(
    UA_SecurityPolicy *policy,
    const UA_ByteString localCertificate,
    const UA_ByteString localPrivateKey,
    const UA_Logger *logger);
#endif

UA_EXPORT void
UA_SecurityPolicy_Hybrid_clear(UA_SecurityPolicy *policy);

UA_EXPORT UA_StatusCode
UA_HybridSecurityPolicy_newChannelContext(
    const UA_SecurityPolicy *policy,
    UA_HybridChannelRole role,
    UA_HybridChannelContext **channelContext);

UA_EXPORT void
UA_HybridSecurityPolicy_deleteChannelContext(
    UA_HybridChannelContext *channelContext);

UA_EXPORT UA_HybridSecurityState
UA_HybridSecurityPolicy_getChannelState(
    const UA_HybridChannelContext *channelContext);

/* Internal OPN envelope integration. The opaque channelContext is the context
 * owned by UA_SecureChannel. These functions do not derive or install the
 * symmetric SecureChannel keys. */
UA_Boolean
UA_HybridSecurityPolicy_isHybrid(const UA_SecurityPolicy *policy);

UA_StatusCode
UA_HybridSecurityPolicy_checkServerCertificateFormatAndUsage(
    const UA_ByteString *certificateChain);

UA_StatusCode
UA_HybridSecurityPolicy_checkClientCertificateFormatAndUsage(
    const UA_ByteString *certificateChain);

UA_StatusCode
UA_HybridSecurityPolicy_verifyApplicationUri(const UA_ByteString *certificateChain,
                                             const UA_String *expectedUri);

UA_StatusCode
UA_HybridSecurityPolicy_prepareClientNonce(
    void *channelContext, const UA_ByteString *originalClientNonce,
    UA_ByteString *clientNonceEnvelope);

UA_StatusCode
UA_HybridSecurityPolicy_processClientNonce(
    void *channelContext, const UA_ByteString *clientNonceEnvelope,
    UA_ByteString *originalClientNonce, UA_UInt32 requestType,
    UA_UInt32 oldChannelId, UA_UInt32 requestId,
    const UA_ByteString *previousClientNonce);

UA_StatusCode
UA_HybridSecurityPolicy_prepareServerNonce(
    void *channelContext, const UA_ByteString *originalServerNonce,
    UA_UInt32 channelId, UA_UInt32 tokenId, UA_ByteString *serverNonceEnvelope);

UA_StatusCode
UA_HybridSecurityPolicy_processServerNonce(
    void *channelContext, const UA_ByteString *serverNonceEnvelope,
    UA_UInt32 channelId, UA_UInt32 tokenId, UA_ByteString *originalServerNonce);

UA_StatusCode
UA_HybridSecurityPolicy_getMasterSecret(
    const void *channelContext,
    UA_Byte masterSecret[HYBRID_MASTER_SECRET_LENGTH]);

UA_StatusCode
UA_HybridSecurityPolicy_getChannelInfo(
    const void *channelContext, UA_HybridChannelRole *role,
    UA_UInt32 *generation);


/* V2 helpers: only bind/process authenticated OPN requests in the network path. */
UA_StatusCode UA_HybridSecurityPolicy_bindClientRequest(
    void *channelContext, UA_UInt32 requestType, UA_UInt32 oldChannelId,
    UA_UInt32 requestId, const UA_ByteString *envelope);
UA_StatusCode UA_HybridSecurityPolicy_getTranscriptHash(
    const void *channelContext, UA_Byte out[32]);
void UA_HybridSecurityPolicy_markKeysInstalled(void *channelContext, UA_Boolean local);
void UA_HybridSecurityPolicy_markPeerConfirmed(void *channelContext, UA_UInt32 tokenId);
UA_Boolean UA_HybridSecurityPolicy_isPeerConfirmed(const void *channelContext);
/* Internal, nonsecret test observability. Cache has no reset/eviction API. */
UA_StatusCode UA_HybridSecurityPolicy_reserveReplayKey(const UA_Byte key[32]);
size_t UA_HybridSecurityPolicy_replayCacheCount(void);
size_t UA_HybridSecurityPolicy_replayCacheCapacity(void);

/* Standalone foundation test. This does not modify or open a SecureChannel. */
UA_EXPORT UA_StatusCode
UA_HybridSecurityPolicy_selfTest(
    UA_HybridChannelContext *channelContext,
    UA_Byte masterSecret[HYBRID_MASTER_SECRET_LENGTH],
    UA_Byte keyBlock[HYBRID_KEYBLOCK_LENGTH]);


#ifdef UA_HYBRID_ENABLE_BENCHMARK_HOOKS

/* Test-only wrappers around the original static cryptographic functions. */
UA_EXPORT UA_Boolean
UA_HybridSecurityPolicy_benchRequestDigest(
    const void *channelContext, UA_Boolean client,
    UA_UInt32 type, UA_UInt32 oldId, UA_UInt32 rid,
    const UA_ByteString *envelope, UA_Byte out[32]);

UA_EXPORT UA_Boolean
UA_HybridSecurityPolicy_benchReplayDigest(
    const void *channelContext,
    const UA_ByteString *envelope, UA_Byte out[32]);

UA_EXPORT UA_StatusCode
UA_HybridSecurityPolicy_benchSetTranscriptState(
    void *channelContext, UA_UInt32 generation,
    const UA_Byte requestHash[32]);

UA_EXPORT UA_Boolean
UA_HybridSecurityPolicy_benchTranscriptDigest(
    const void *channelContext,
    UA_UInt32 channelId, UA_UInt32 tokenId,
    const UA_ByteString *nonce,
    const UA_ByteString *ciphertext,
    const UA_Byte xPublic[32], UA_Byte out[32]);

UA_EXPORT UA_Boolean
UA_HybridSecurityPolicy_benchServerProof(
    const UA_Byte masterSecret[32],
    const UA_Byte transcriptHash[32], UA_Byte tag[32]);

#endif /* UA_HYBRID_ENABLE_BENCHMARK_HOOKS */

_UA_END_DECLS

#endif
