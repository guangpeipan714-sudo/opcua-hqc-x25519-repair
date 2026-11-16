#ifndef OPEN62541_HYBRID_KEM_H
#define OPEN62541_HYBRID_KEM_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define HYBRID_X25519_KEY_LENGTH 32U
#define HYBRID_MASTER_SECRET_LENGTH 32U
#define HYBRID_KEYBLOCK_LENGTH 80U
#define HYBRID_SIGNING_KEY_LENGTH 32U
#define HYBRID_ENCRYPTION_KEY_LENGTH 32U
#define HYBRID_IV_LENGTH 16U

typedef struct HybridHqcContext HybridHqcContext;
typedef struct HybridX25519PrivateKey HybridX25519PrivateKey;

HybridHqcContext *hybrid_hqc_context_new(void);
void hybrid_hqc_context_free(HybridHqcContext *context);
const char *hybrid_hqc_algorithm_name(const HybridHqcContext *context);
size_t hybrid_hqc_public_key_length(const HybridHqcContext *context);
size_t hybrid_hqc_secret_key_length(const HybridHqcContext *context);
size_t hybrid_hqc_ciphertext_length(const HybridHqcContext *context);
size_t hybrid_hqc_shared_secret_length(const HybridHqcContext *context);

int hybrid_hqc_keygen(HybridHqcContext *context,
                      uint8_t *public_key,
                      uint8_t *secret_key);
int hybrid_hqc_encaps(HybridHqcContext *context,
                      const uint8_t *public_key,
                      uint8_t *ciphertext,
                      uint8_t *shared_secret);
int hybrid_hqc_decaps(HybridHqcContext *context,
                      const uint8_t *ciphertext,
                      const uint8_t *secret_key,
                      uint8_t *shared_secret);

int hybrid_x25519_keygen(
    HybridX25519PrivateKey **private_key,
    uint8_t public_key[HYBRID_X25519_KEY_LENGTH]);
int hybrid_x25519_derive(
    const HybridX25519PrivateKey *private_key,
    const uint8_t peer_public_key[HYBRID_X25519_KEY_LENGTH],
    uint8_t shared_secret[HYBRID_X25519_KEY_LENGTH]);
void hybrid_x25519_private_key_free(HybridX25519PrivateKey *private_key);

int hybrid_master_secret(
    const uint8_t *hqc_shared_secret,
    size_t hqc_shared_secret_length,
    const uint8_t x25519_shared_secret[HYBRID_X25519_KEY_LENGTH],
    uint8_t master_secret[HYBRID_MASTER_SECRET_LENGTH]);

int hybrid_derive_keyblock(
    const uint8_t master_secret[HYBRID_MASTER_SECRET_LENGTH],
    const char *direction_label,
    const uint8_t *context,
    size_t context_length,
    uint8_t keyblock[HYBRID_KEYBLOCK_LENGTH]);

#ifdef __cplusplus
}
#endif

#endif
