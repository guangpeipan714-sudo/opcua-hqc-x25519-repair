#include "hybrid_kem.h"

#include <limits.h>
#include <oqs/oqs.h>
#include <openssl/crypto.h>
#include <openssl/evp.h>
#include <stdlib.h>
#include <string.h>

#if defined(OQS_KEM_alg_hqc_128)
#define HYBRID_HQC_ALGORITHM OQS_KEM_alg_hqc_128
#elif defined(OQS_KEM_alg_hqc_1)
/* liboqs 0.16 uses HQC-1 for the 128-bit security category. */
#define HYBRID_HQC_ALGORITHM OQS_KEM_alg_hqc_1
#else
#error "The selected liboqs build does not provide HQC-128/HQC-1"
#endif

struct HybridHqcContext {
    OQS_KEM *kem;
};

struct HybridX25519PrivateKey {
    EVP_PKEY *key;
};

static const uint8_t master_domain[] =
    "open62541-HQC128-X25519-master-v2";
static const uint8_t keyblock_domain[] =
    "open62541-HQC128-X25519-keyblock-v2";

HybridHqcContext *
hybrid_hqc_context_new(void) {
    HybridHqcContext *context =
        (HybridHqcContext *)calloc(1U, sizeof(HybridHqcContext));
    if(!context)
        return NULL;

    context->kem = OQS_KEM_new(HYBRID_HQC_ALGORITHM);
    if(!context->kem) {
        free(context);
        return NULL;
    }
    return context;
}

void
hybrid_hqc_context_free(HybridHqcContext *context) {
    if(!context)
        return;
    OQS_KEM_free(context->kem);
    OPENSSL_cleanse(context, sizeof(*context));
    free(context);
}

const char *
hybrid_hqc_algorithm_name(const HybridHqcContext *context) {
    return (context && context->kem) ? context->kem->method_name : NULL;
}

size_t
hybrid_hqc_public_key_length(const HybridHqcContext *context) {
    return (context && context->kem) ? context->kem->length_public_key : 0U;
}

size_t
hybrid_hqc_secret_key_length(const HybridHqcContext *context) {
    return (context && context->kem) ? context->kem->length_secret_key : 0U;
}

size_t
hybrid_hqc_ciphertext_length(const HybridHqcContext *context) {
    return (context && context->kem) ? context->kem->length_ciphertext : 0U;
}

size_t
hybrid_hqc_shared_secret_length(const HybridHqcContext *context) {
    return (context && context->kem) ? context->kem->length_shared_secret : 0U;
}

int
hybrid_hqc_keygen(HybridHqcContext *context,
                  uint8_t *public_key,
                  uint8_t *secret_key) {
    if(!context || !context->kem || !public_key || !secret_key)
        return 0;
    return OQS_KEM_keypair(context->kem, public_key, secret_key) == OQS_SUCCESS;
}

int
hybrid_hqc_encaps(HybridHqcContext *context,
                  const uint8_t *public_key,
                  uint8_t *ciphertext,
                  uint8_t *shared_secret) {
    if(!context || !context->kem || !public_key || !ciphertext || !shared_secret)
        return 0;
    return OQS_KEM_encaps(context->kem, ciphertext, shared_secret, public_key) ==
           OQS_SUCCESS;
}

int
hybrid_hqc_decaps(HybridHqcContext *context,
                  const uint8_t *ciphertext,
                  const uint8_t *secret_key,
                  uint8_t *shared_secret) {
    if(!context || !context->kem || !ciphertext || !secret_key || !shared_secret)
        return 0;
    return OQS_KEM_decaps(context->kem, shared_secret, ciphertext, secret_key) ==
           OQS_SUCCESS;
}

int
hybrid_x25519_keygen(
    HybridX25519PrivateKey **private_key,
    uint8_t public_key[HYBRID_X25519_KEY_LENGTH]) {
    EVP_PKEY_CTX *keygen_context = NULL;
    HybridX25519PrivateKey *result = NULL;
    size_t public_key_length = HYBRID_X25519_KEY_LENGTH;
    int success = 0;

    if(!private_key || !public_key)
        return 0;
    *private_key = NULL;

    result = (HybridX25519PrivateKey *)calloc(1U, sizeof(*result));
    keygen_context = EVP_PKEY_CTX_new_id(EVP_PKEY_X25519, NULL);
    if(!result || !keygen_context ||
       EVP_PKEY_keygen_init(keygen_context) != 1 ||
       EVP_PKEY_keygen(keygen_context, &result->key) != 1 ||
       EVP_PKEY_get_raw_public_key(result->key, public_key,
                                   &public_key_length) != 1 ||
       public_key_length != HYBRID_X25519_KEY_LENGTH)
        goto cleanup;

    *private_key = result;
    result = NULL;
    success = 1;

cleanup:
    EVP_PKEY_CTX_free(keygen_context);
    hybrid_x25519_private_key_free(result);
    return success;
}

int
hybrid_x25519_derive(
    const HybridX25519PrivateKey *private_key,
    const uint8_t peer_public_key[HYBRID_X25519_KEY_LENGTH],
    uint8_t shared_secret[HYBRID_X25519_KEY_LENGTH]) {
    EVP_PKEY *peer_key = NULL;
    EVP_PKEY_CTX *derive_context = NULL;
    size_t shared_secret_length = HYBRID_X25519_KEY_LENGTH;
    int success = 0;

    if(!private_key || !private_key->key || !peer_public_key || !shared_secret)
        return 0;

    peer_key = EVP_PKEY_new_raw_public_key(EVP_PKEY_X25519, NULL,
                                           peer_public_key,
                                           HYBRID_X25519_KEY_LENGTH);
    derive_context = EVP_PKEY_CTX_new(private_key->key, NULL);
    if(!peer_key || !derive_context ||
       EVP_PKEY_derive_init(derive_context) != 1 ||
       EVP_PKEY_derive_set_peer(derive_context, peer_key) != 1 ||
       EVP_PKEY_derive(derive_context, shared_secret,
                       &shared_secret_length) != 1 ||
       shared_secret_length != HYBRID_X25519_KEY_LENGTH)
        goto cleanup;

    success = 1;

cleanup:
    EVP_PKEY_CTX_free(derive_context);
    EVP_PKEY_free(peer_key);
    return success;
}

void
hybrid_x25519_private_key_free(HybridX25519PrivateKey *private_key) {
    if(!private_key)
        return;
    EVP_PKEY_free(private_key->key);
    OPENSSL_cleanse(private_key, sizeof(*private_key));
    free(private_key);
}

static int
shake256_begin(EVP_MD_CTX **context) {
    *context = EVP_MD_CTX_new();
    return *context && EVP_DigestInit_ex(*context, EVP_shake256(), NULL) == 1;
}

int
hybrid_master_secret(
    const uint8_t *hqc_shared_secret,
    size_t hqc_shared_secret_length,
    const uint8_t x25519_shared_secret[HYBRID_X25519_KEY_LENGTH],
    uint8_t master_secret[HYBRID_MASTER_SECRET_LENGTH]) {
    EVP_MD_CTX *context = NULL;
    int success = 0;

    if(!hqc_shared_secret || hqc_shared_secret_length == 0U ||
       !x25519_shared_secret || !master_secret || !shake256_begin(&context))
        goto cleanup;

    if(EVP_DigestUpdate(context, master_domain,
                        sizeof(master_domain) - 1U) != 1 ||
       EVP_DigestUpdate(context, hqc_shared_secret,
                        hqc_shared_secret_length) != 1 ||
       EVP_DigestUpdate(context, x25519_shared_secret,
                        HYBRID_X25519_KEY_LENGTH) != 1 ||
       EVP_DigestFinalXOF(context, master_secret,
                          HYBRID_MASTER_SECRET_LENGTH) != 1)
        goto cleanup;

    success = 1;

cleanup:
    EVP_MD_CTX_free(context);
    return success;
}

static void
encode_u32_be(uint32_t value, uint8_t output[4]) {
    output[0] = (uint8_t)(value >> 24U);
    output[1] = (uint8_t)(value >> 16U);
    output[2] = (uint8_t)(value >> 8U);
    output[3] = (uint8_t)value;
}

int
hybrid_derive_keyblock(
    const uint8_t master_secret[HYBRID_MASTER_SECRET_LENGTH],
    const char *direction_label,
    const uint8_t *context_data,
    size_t context_length,
    uint8_t keyblock[HYBRID_KEYBLOCK_LENGTH]) {
    EVP_MD_CTX *context = NULL;
    uint8_t encoded_length[4];
    size_t label_length;
    int success = 0;

    if(!master_secret || !direction_label || !keyblock ||
       (context_length > 0U && !context_data))
        return 0;

    label_length = strlen(direction_label);
    if(label_length == 0U || label_length > UINT32_MAX ||
       context_length > UINT32_MAX || !shake256_begin(&context))
        goto cleanup;

    if(EVP_DigestUpdate(context, keyblock_domain,
                        sizeof(keyblock_domain) - 1U) != 1 ||
       EVP_DigestUpdate(context, master_secret,
                        HYBRID_MASTER_SECRET_LENGTH) != 1)
        goto cleanup;

    encode_u32_be((uint32_t)label_length, encoded_length);
    if(EVP_DigestUpdate(context, encoded_length, sizeof(encoded_length)) != 1 ||
       EVP_DigestUpdate(context, direction_label, label_length) != 1)
        goto cleanup;

    encode_u32_be((uint32_t)context_length, encoded_length);
    if(EVP_DigestUpdate(context, encoded_length, sizeof(encoded_length)) != 1 ||
       (context_length > 0U &&
        EVP_DigestUpdate(context, context_data, context_length) != 1) ||
       EVP_DigestFinalXOF(context, keyblock, HYBRID_KEYBLOCK_LENGTH) != 1)
        goto cleanup;

    success = 1;

cleanup:
    EVP_MD_CTX_free(context);
    OPENSSL_cleanse(encoded_length, sizeof(encoded_length));
    return success;
}
