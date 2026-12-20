#if defined(__linux__) && !defined(_POSIX_C_SOURCE)
#define _POSIX_C_SOURCE 200809L
#endif
#include "ua_securitypolicy_hybrid.h"

#include <openssl/crypto.h>
#include <limits.h>
#include <openssl/evp.h>
#include <openssl/hmac.h>
#include <openssl/x509.h>
#include <openssl/x509v3.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define ENVELOPE_HEADER_LENGTH 24U
#define ENVELOPE_VERSION 2U
#define ENVELOPE_ALGORITHM 1U
#define ENVELOPE_CLIENT 1U
#define ENVELOPE_SERVER 2U

static const UA_Byte envelopeMagic[4] = {'H', 'O', 'P', 'N'};

typedef struct {
    UA_ByteString localPrivateKey;
} StandalonePolicyContext;

struct UA_HybridChannelContext {
    void *baseContext;
    UA_HybridChannelRole role;
    UA_HybridSecurityState state;
    UA_UInt64 generation;
    HybridHqcContext *hqc;
    UA_ByteString hqcPublicKey;
    UA_ByteString hqcSecretKey;
    UA_ByteString hqcCiphertext;
    HybridX25519PrivateKey *x25519PrivateKey;
    UA_Byte x25519PublicKey[HYBRID_X25519_KEY_LENGTH];
    UA_Byte peerX25519PublicKey[HYBRID_X25519_KEY_LENGTH];
    UA_Boolean x25519Ready;
    UA_Byte masterSecret[HYBRID_MASTER_SECRET_LENGTH];
    UA_Boolean masterSecretReady;
    UA_Byte localIdentity[32], remoteIdentity[32];
    UA_Byte requestDigest[32], transcriptHash[32];
    UA_Boolean requestBound, transcriptReady;
    UA_Boolean localKeysInstalled, remoteKeysInstalled, peerConfirmed;
    UA_UInt32 boundTokenId;
};

static UA_SecurityPolicyAsymmetricModule baseAsym;
static UA_SecurityPolicySymmetricModule baseSym;
static UA_SecurityPolicyChannelModule baseChannel;
static void (*baseClear)(UA_SecurityPolicy *policy);
static UA_Boolean baseReady = false;

static UA_HybridChannelContext *hybrid(void *p) {
    return (UA_HybridChannelContext *)p;
}
static const UA_HybridChannelContext *hybridConst(const void *p) {
    return (const UA_HybridChannelContext *)p;
}
static void *base(void *p) {
    return p ? hybrid(p)->baseContext : NULL;
}
static const void *baseConst(const void *p) {
    return p ? hybridConst(p)->baseContext : NULL;
}

static void
secureStringClear(UA_ByteString *s) {
    if(s && s->data)
        OPENSSL_cleanse(s->data, s->length);
    if(s)
        UA_ByteString_clear(s);
}

static void
clearHybrid(UA_HybridChannelContext *c, UA_Boolean clearMaster) {
    if(!c)
        return;
    hybrid_x25519_private_key_free(c->x25519PrivateKey);
    c->x25519PrivateKey = NULL;
    OPENSSL_cleanse(c->x25519PublicKey, sizeof(c->x25519PublicKey));
    OPENSSL_cleanse(c->peerX25519PublicKey, sizeof(c->peerX25519PublicKey));
    c->x25519Ready = false;
    secureStringClear(&c->hqcPublicKey);
    secureStringClear(&c->hqcSecretKey);
    secureStringClear(&c->hqcCiphertext);
    hybrid_hqc_context_free(c->hqc);
    c->hqc = NULL;
    if(clearMaster) {
        OPENSSL_cleanse(c->masterSecret, sizeof(c->masterSecret));
        c->masterSecretReady = false;
    }
}

static UA_StatusCode
allocateContext(UA_HybridChannelRole role, UA_HybridChannelContext **out) {
    if(!out)
        return UA_STATUSCODE_BADINVALIDARGUMENT;
    *out = (UA_HybridChannelContext *)UA_calloc(1, sizeof(**out));
    if(!*out)
        return UA_STATUSCODE_BADOUTOFMEMORY;
    (*out)->role = role;
    (*out)->state = UA_HYBRID_STATE_IDLE;
    return UA_STATUSCODE_GOOD;
}

/* Forward all RSA/AES/HMAC operations to the untouched Basic256Sha256
 * implementation, unwrapping only the channel context. */
static UA_StatusCode asymVerify(void *c, const UA_ByteString *m,
                                const UA_ByteString *s) {
    return baseAsym.cryptoModule.signatureAlgorithm.verify(base(c), m, s);
}
static UA_StatusCode asymSign(void *c, const UA_ByteString *m, UA_ByteString *s) {
    return baseAsym.cryptoModule.signatureAlgorithm.sign(base(c), m, s);
}
static size_t asymLocalSig(const void *c) {
    return baseAsym.cryptoModule.signatureAlgorithm.getLocalSignatureSize(baseConst(c));
}
static size_t asymRemoteSig(const void *c) {
    return baseAsym.cryptoModule.signatureAlgorithm.getRemoteSignatureSize(baseConst(c));
}
static size_t asymLocalSignKey(const void *c) {
    return baseAsym.cryptoModule.signatureAlgorithm.getLocalKeyLength ?
        baseAsym.cryptoModule.signatureAlgorithm.getLocalKeyLength(baseConst(c)) : 0;
}
static size_t asymRemoteSignKey(const void *c) {
    return baseAsym.cryptoModule.signatureAlgorithm.getRemoteKeyLength ?
        baseAsym.cryptoModule.signatureAlgorithm.getRemoteKeyLength(baseConst(c)) : 0;
}
static UA_StatusCode asymEncrypt(void *c, UA_ByteString *d) {
    return baseAsym.cryptoModule.encryptionAlgorithm.encrypt(base(c), d);
}
static UA_StatusCode asymDecrypt(void *c, UA_ByteString *d) {
    return baseAsym.cryptoModule.encryptionAlgorithm.decrypt(base(c), d);
}
static size_t asymLocalEncKey(const void *c) {
    return baseAsym.cryptoModule.encryptionAlgorithm.getLocalKeyLength(baseConst(c));
}
static size_t asymRemoteEncKey(const void *c) {
    return baseAsym.cryptoModule.encryptionAlgorithm.getRemoteKeyLength(baseConst(c));
}
static size_t asymBlock(const void *c) {
    return baseAsym.cryptoModule.encryptionAlgorithm.getRemoteBlockSize(baseConst(c));
}
static size_t asymPlainBlock(const void *c) {
    return baseAsym.cryptoModule.encryptionAlgorithm.getRemotePlainTextBlockSize(baseConst(c));
}
static UA_StatusCode symVerify(void *c, const UA_ByteString *m,
                               const UA_ByteString *s) {
    return baseSym.cryptoModule.signatureAlgorithm.verify(base(c), m, s);
}
static UA_StatusCode symSign(void *c, const UA_ByteString *m, UA_ByteString *s) {
    return baseSym.cryptoModule.signatureAlgorithm.sign(base(c), m, s);
}
static size_t symLocalSig(const void *c) {
    return baseSym.cryptoModule.signatureAlgorithm.getLocalSignatureSize(baseConst(c));
}
static size_t symRemoteSig(const void *c) {
    return baseSym.cryptoModule.signatureAlgorithm.getRemoteSignatureSize(baseConst(c));
}
static size_t symLocalSignKey(const void *c) {
    return baseSym.cryptoModule.signatureAlgorithm.getLocalKeyLength(baseConst(c));
}
static size_t symRemoteSignKey(const void *c) {
    return baseSym.cryptoModule.signatureAlgorithm.getRemoteKeyLength(baseConst(c));
}
static UA_StatusCode symEncrypt(void *c, UA_ByteString *d) {
    return baseSym.cryptoModule.encryptionAlgorithm.encrypt(base(c), d);
}
static UA_StatusCode symDecrypt(void *c, UA_ByteString *d) {
    return baseSym.cryptoModule.encryptionAlgorithm.decrypt(base(c), d);
}
static size_t symLocalEncKey(const void *c) {
    return baseSym.cryptoModule.encryptionAlgorithm.getLocalKeyLength(baseConst(c));
}
static size_t symRemoteEncKey(const void *c) {
    return baseSym.cryptoModule.encryptionAlgorithm.getRemoteKeyLength(baseConst(c));
}
static size_t symBlock(const void *c) {
    return baseSym.cryptoModule.encryptionAlgorithm.getRemoteBlockSize(baseConst(c));
}
static size_t symPlainBlock(const void *c) {
    return baseSym.cryptoModule.encryptionAlgorithm.getRemotePlainTextBlockSize(baseConst(c));
}

#define FORWARD_SETTER(name, member) \
    static UA_StatusCode name(void *c, const UA_ByteString *v) { \
        return baseChannel.member(base(c), v); \
    }
FORWARD_SETTER(setLocalEnc, setLocalSymEncryptingKey)
FORWARD_SETTER(setLocalSign, setLocalSymSigningKey)
FORWARD_SETTER(setLocalIv, setLocalSymIv)
FORWARD_SETTER(setRemoteEnc, setRemoteSymEncryptingKey)
FORWARD_SETTER(setRemoteSign, setRemoteSymSigningKey)
FORWARD_SETTER(setRemoteIv, setRemoteSymIv)

static UA_StatusCode
compareCertificate(const void *c, const UA_ByteString *certificate) {
    return baseChannel.compareCertificate(baseConst(c), certificate);
}

static int identityDigest(const UA_ByteString *certificate, UA_Byte out[32]) {
    const unsigned char *p = certificate->data;
    X509 *cert = d2i_X509(NULL, &p, (long)certificate->length);
    unsigned int n = 0;
    int ok = cert && X509_digest(cert, EVP_sha256(), out, &n) == 1 && n == 32;
    X509_free(cert);
    return ok;
}

static UA_StatusCode
newContext(const UA_SecurityPolicy *policy, const UA_ByteString *remoteCertificate,
           void **out) {
    if(!policy || !remoteCertificate || !out || !baseReady)
        return UA_STATUSCODE_BADINVALIDARGUMENT;
    UA_HybridChannelContext *c = NULL;
    UA_StatusCode result = allocateContext(UA_HYBRID_ROLE_UNKNOWN, &c);
    if(result != UA_STATUSCODE_GOOD)
        return result;
    if(!identityDigest(&policy->localCertificate, c->localIdentity) ||
       !identityDigest(remoteCertificate, c->remoteIdentity)) {
        UA_free(c);
        return UA_STATUSCODE_BADCERTIFICATEINVALID;
    }
    result = baseChannel.newContext(policy, remoteCertificate, &c->baseContext);
    if(result != UA_STATUSCODE_GOOD) {
        UA_free(c);
        return result;
    }
    *out = c;
    return UA_STATUSCODE_GOOD;
}

static void deleteContext(void *c) {
    UA_HybridSecurityPolicy_deleteChannelContext((UA_HybridChannelContext *)c);
}

static void
wrapBasicCallbacks(UA_SecurityPolicy *p) {
    baseAsym = p->asymmetricModule;
    baseSym = p->symmetricModule;
    baseChannel = p->channelModule;
    baseClear = p->clear;
    baseReady = true;

    UA_SecurityPolicySignatureAlgorithm *as =
        &p->asymmetricModule.cryptoModule.signatureAlgorithm;
    as->verify = asymVerify; as->sign = asymSign;
    as->getLocalSignatureSize = asymLocalSig;
    as->getRemoteSignatureSize = asymRemoteSig;
    as->getLocalKeyLength = asymLocalSignKey;
    as->getRemoteKeyLength = asymRemoteSignKey;
    UA_SecurityPolicyEncryptionAlgorithm *ae =
        &p->asymmetricModule.cryptoModule.encryptionAlgorithm;
    ae->encrypt = asymEncrypt; ae->decrypt = asymDecrypt;
    ae->getLocalKeyLength = asymLocalEncKey;
    ae->getRemoteKeyLength = asymRemoteEncKey;
    ae->getRemoteBlockSize = asymBlock;
    ae->getRemotePlainTextBlockSize = asymPlainBlock;

    UA_SecurityPolicySignatureAlgorithm *ss =
        &p->symmetricModule.cryptoModule.signatureAlgorithm;
    ss->verify = symVerify; ss->sign = symSign;
    ss->getLocalSignatureSize = symLocalSig;
    ss->getRemoteSignatureSize = symRemoteSig;
    ss->getLocalKeyLength = symLocalSignKey;
    ss->getRemoteKeyLength = symRemoteSignKey;
    UA_SecurityPolicyEncryptionAlgorithm *se =
        &p->symmetricModule.cryptoModule.encryptionAlgorithm;
    se->encrypt = symEncrypt; se->decrypt = symDecrypt;
    se->getLocalKeyLength = symLocalEncKey;
    se->getRemoteKeyLength = symRemoteEncKey;
    se->getRemoteBlockSize = symBlock;
    se->getRemotePlainTextBlockSize = symPlainBlock;

    p->certificateSigningAlgorithm = *as;
    p->channelModule.newContext = newContext;
    p->channelModule.deleteContext = deleteContext;
    p->channelModule.setLocalSymEncryptingKey = setLocalEnc;
    p->channelModule.setLocalSymSigningKey = setLocalSign;
    p->channelModule.setLocalSymIv = setLocalIv;
    p->channelModule.setRemoteSymEncryptingKey = setRemoteEnc;
    p->channelModule.setRemoteSymSigningKey = setRemoteSign;
    p->channelModule.setRemoteSymIv = setRemoteIv;
    p->channelModule.compareCertificate = compareCertificate;
}

UA_StatusCode
UA_SecurityPolicy_HQC128X25519Basic256Sha256(
    UA_SecurityPolicy *policy, const UA_ByteString certificate,
    const UA_ByteString privateKey, const UA_Logger *logger) {
    if(!policy)
        return UA_STATUSCODE_BADINVALIDARGUMENT;

    /* Credential-free mode is retained only for the standalone primitive test. */
    if(certificate.length == 0 || privateKey.length == 0) {
        memset(policy, 0, sizeof(*policy));
        StandalonePolicyContext *pc =
            (StandalonePolicyContext *)UA_calloc(1, sizeof(*pc));
        if(!pc)
            return UA_STATUSCODE_BADOUTOFMEMORY;
        UA_String uri = UA_STRING(UA_SECURITY_POLICY_HYBRID_URI);
        UA_StatusCode result = UA_ByteString_copy(&privateKey, &pc->localPrivateKey);
        result |= UA_ByteString_copy(&certificate, &policy->localCertificate);
        result |= UA_String_copy(&uri, &policy->policyUri);
        if(result != UA_STATUSCODE_GOOD) {
            UA_ByteString_clear(&pc->localPrivateKey); UA_free(pc);
            UA_ByteString_clear(&policy->localCertificate);
            UA_String_clear(&policy->policyUri);
            return result;
        }
        policy->policyContext = pc;
        policy->logger = logger;
        policy->clear = UA_SecurityPolicy_Hybrid_clear;
        return UA_STATUSCODE_GOOD;
    }

    UA_StatusCode result = UA_SecurityPolicy_Basic256Sha256(
        policy, certificate, privateKey, logger);
    if(result != UA_STATUSCODE_GOOD)
        return result;
    wrapBasicCallbacks(policy);
    policy->policyUri = UA_STRING(UA_SECURITY_POLICY_HYBRID_URI);
    policy->clear = UA_SecurityPolicy_Hybrid_clear;
    return UA_STATUSCODE_GOOD;
}

void
UA_SecurityPolicy_Hybrid_clear(UA_SecurityPolicy *policy) {
    if(!policy)
        return;
    if(policy->symmetricModule.generateNonce && baseClear) {
        baseClear(policy);
        memset(policy, 0, sizeof(*policy));
        return;
    }
    StandalonePolicyContext *pc = (StandalonePolicyContext *)policy->policyContext;
    if(pc) {
        secureStringClear(&pc->localPrivateKey);
        OPENSSL_cleanse(pc, sizeof(*pc));
        UA_free(pc);
    }
    UA_ByteString_clear(&policy->localCertificate);
    UA_String_clear(&policy->policyUri);
    memset(policy, 0, sizeof(*policy));
}

UA_StatusCode
UA_HybridSecurityPolicy_newChannelContext(const UA_SecurityPolicy *policy,
    UA_HybridChannelRole role, UA_HybridChannelContext **out) {
    if(!policy || !policy->policyContext ||
       (role != UA_HYBRID_ROLE_CLIENT && role != UA_HYBRID_ROLE_SERVER))
        return UA_STATUSCODE_BADINVALIDARGUMENT;
    return allocateContext(role, out);
}

void
UA_HybridSecurityPolicy_deleteChannelContext(UA_HybridChannelContext *c) {
    if(!c)
        return;
    if(c->baseContext && baseReady)
        baseChannel.deleteContext(c->baseContext);
    c->baseContext = NULL;
    clearHybrid(c, true);
    OPENSSL_cleanse(c, sizeof(*c));
    UA_free(c);
}

UA_HybridSecurityState
UA_HybridSecurityPolicy_getChannelState(const UA_HybridChannelContext *c) {
    return c ? c->state : UA_HYBRID_STATE_UNINITIALIZED;
}

static UA_StatusCode
checkCertificateFormatAndUsage(const UA_ByteString *certificateChain,
                               uint32_t requiredExtendedUsage) {
    if(!certificateChain || !certificateChain->data || certificateChain->length == 0 ||
       certificateChain->length > LONG_MAX)
        return UA_STATUSCODE_BADCERTIFICATEINVALID;

    /* Validate the complete DER sequence before accepting the leaf's role. */
    const unsigned char *position = certificateChain->data;
    const unsigned char *end = position + certificateChain->length;
    UA_Boolean validLeafUsage = false;
    while(position < end) {
        UA_Boolean isLeaf = (position == certificateChain->data);
        X509 *certificate = d2i_X509(NULL, &position, (long)(end - position));
        if(!certificate)
            return UA_STATUSCODE_BADCERTIFICATEINVALID;
        if(isLeaf) {
            const uint32_t requiredKeyUsage = KU_DIGITAL_SIGNATURE | KU_NON_REPUDIATION |
                KU_KEY_ENCIPHERMENT | KU_DATA_ENCIPHERMENT;
            const uint32_t flags = X509_get_extension_flags(certificate);
            /* OpenSSL treats an absent usage extension as unrestricted. */
            EVP_PKEY *key = X509_get0_pubkey(certificate);
            validLeafUsage = key && EVP_PKEY_base_id(key) == EVP_PKEY_RSA &&
                !(flags & EXFLAG_INVALID) &&
                (flags & EXFLAG_KUSAGE) && (flags & EXFLAG_XKUSAGE) &&
                (X509_get_key_usage(certificate) & requiredKeyUsage) == requiredKeyUsage &&
                (X509_get_extended_key_usage(certificate) & requiredExtendedUsage);
        }
        X509_free(certificate);
    }
    return validLeafUsage ? UA_STATUSCODE_GOOD : UA_STATUSCODE_BADCERTIFICATEUSENOTALLOWED;
}

UA_StatusCode
UA_HybridSecurityPolicy_checkServerCertificateFormatAndUsage(
    const UA_ByteString *certificateChain) {
    return checkCertificateFormatAndUsage(certificateChain, XKU_SSL_SERVER);
}

UA_StatusCode
UA_HybridSecurityPolicy_checkClientCertificateFormatAndUsage(
    const UA_ByteString *certificateChain) {
    return checkCertificateFormatAndUsage(certificateChain, XKU_SSL_CLIENT);
}

UA_StatusCode
UA_HybridSecurityPolicy_verifyApplicationUri(const UA_ByteString *certificateChain,
                                             const UA_String *expectedUri) {
    if(!expectedUri || !expectedUri->data || expectedUri->length == 0 ||
       memchr(expectedUri->data, 0, expectedUri->length))
        return UA_STATUSCODE_BADCERTIFICATEURIINVALID;
    if(!certificateChain || !certificateChain->data || certificateChain->length == 0 ||
       certificateChain->length > LONG_MAX)
        return UA_STATUSCODE_BADCERTIFICATEINVALID;

    /* The sender's chain is leaf first. Only the leaf identifies the peer. */
    const unsigned char *position = certificateChain->data;
    X509 *leaf = d2i_X509(NULL, &position, (long)certificateChain->length);
    if(!leaf)
        return UA_STATUSCODE_BADCERTIFICATEINVALID;
    GENERAL_NAMES *names = X509_get_ext_d2i(leaf, NID_subject_alt_name, NULL, NULL);
    X509_free(leaf);
    if(!names)
        return UA_STATUSCODE_BADCERTIFICATEURIINVALID;

    unsigned uriCount = 0;
    UA_Boolean match = false;
    for(int i = 0; i < sk_GENERAL_NAME_num(names); ++i) {
        const GENERAL_NAME *name = sk_GENERAL_NAME_value(names, i);
        if(name->type != GEN_URI)
            continue;
        if(++uriCount != 1)
            break;
        const ASN1_IA5STRING *uri = name->d.uniformResourceIdentifier;
        const int length = ASN1_STRING_length(uri);
        const unsigned char *data = ASN1_STRING_get0_data(uri);
        match = length > 0 && (size_t)length == expectedUri->length &&
            memcmp(data, expectedUri->data, (size_t)length) == 0;
    }
    GENERAL_NAMES_free(names);
    return (uriCount == 1 && match) ? UA_STATUSCODE_GOOD :
        UA_STATUSCODE_BADCERTIFICATEURIINVALID;
}

UA_Boolean
UA_HybridSecurityPolicy_isHybrid(const UA_SecurityPolicy *policy) {
    UA_String uri = UA_STRING(UA_SECURITY_POLICY_HYBRID_URI);
    return policy && UA_String_equal(&policy->policyUri, &uri);
}

static void writeU32(UA_Byte *p, UA_UInt32 v) {
    p[0]=(UA_Byte)(v>>24); p[1]=(UA_Byte)(v>>16);
    p[2]=(UA_Byte)(v>>8); p[3]=(UA_Byte)v;
}
static UA_UInt32 readU32(const UA_Byte *p) {
    return ((UA_UInt32)p[0]<<24)|((UA_UInt32)p[1]<<16)|
           ((UA_UInt32)p[2]<<8)|(UA_UInt32)p[3];
}


#ifndef UA_HYBRID_REPLAY_CAPACITY
# define UA_HYBRID_REPLAY_CAPACITY 4096U
#endif
/* Process-lifetime, bounded, never-evicted reservations. OpenSSL provides a
 * real lock even in an open62541 build with UA_MULTITHREADING < 100. */
static CRYPTO_ONCE replayOnce = CRYPTO_ONCE_STATIC_INIT;
static CRYPTO_RWLOCK *replayLock;
static UA_Byte replayKeys[UA_HYBRID_REPLAY_CAPACITY][32];
static size_t replayCount;
static void initReplayLock(void) { replayLock = CRYPTO_THREAD_lock_new(); }


#if defined(UA_HYBRID_REPLAY_PERSISTENCE) && defined(__linux__)
#include <stdio.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
/* Protected deployment state; never contains private keys or shared secrets.
 * Complete records are fsynced before acceptance. Partial/corrupt state fails closed. */
static UA_Boolean rkIO(int fd, void *buf, size_t n, off_t at, UA_Boolean wr) {
    size_t done=0;
    while(done<n) {
        ssize_t x=wr?pwrite(fd,(const char*)buf+done,n-done,at+(off_t)done)
                    :pread(fd,(char*)buf+done,n-done,at+(off_t)done);
        if(x<0 && errno==EINTR)continue;
        if(x<=0)return false;
        done+=(size_t)x;
    }
    return true;
}
static UA_Boolean rkSyncParent(const char *path) {
    char *p=(char*)malloc(strlen(path)+1);
    if(!p)return false;
    strcpy(p,path);char *slash=strrchr(p,'/');
    if(!slash){free(p);return false;}
    if(slash==p)slash[1]=0;else *slash=0;
    int fd=open(p,O_RDONLY|O_DIRECTORY|O_CLOEXEC);free(p);
    if(fd<0)return false;
    int ok=fsync(fd);close(fd);return ok==0;
}
static UA_StatusCode persistentReplay(const UA_Byte *key) {
    static const UA_Byte header[16]={'H','Q','C','R','K','2',0,0,0,0,0,0,0,0,0,1};
    const char *path=getenv("UA_HYBRID_REPLAY_CACHE_FILE");
    if(!path || path[0]!='/' || strlen(path)>4096)return UA_STATUSCODE_BADCONFIGURATIONERROR;
    int fd=open(path,O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600);
    if(fd<0)return UA_STATUSCODE_BADRESOURCEUNAVAILABLE;
    UA_StatusCode result=UA_STATUSCODE_BADRESOURCEUNAVAILABLE;
    if(flock(fd,LOCK_EX)!=0){close(fd);return result;}
    struct stat st;
    if(fstat(fd,&st)!=0 || !S_ISREG(st.st_mode) || st.st_uid!=geteuid() ||
       st.st_nlink!=1 || (st.st_mode&077)!=0)goto finish;
    if(st.st_size==0) {
        if(!rkIO(fd,(void*)header,16,0,true) || fsync(fd)!=0 || !rkSyncParent(path))goto finish;
        st.st_size=16;
    }
    if(st.st_size<16 || (st.st_size-16)%32 || st.st_size>16+(off_t)UA_HYBRID_REPLAY_CAPACITY*32)goto finish;
    UA_Byte actual[16];
    if(!rkIO(fd,actual,16,0,false) || CRYPTO_memcmp(actual,header,16))goto finish;
    size_t n=(size_t)(st.st_size-16)/32;
    if(n && !rkIO(fd,replayKeys,n*32,16,false))goto finish;
    replayCount=n;
    if(!key){result=UA_STATUSCODE_GOOD;goto finish;}
    for(size_t i=0;i<n;i++)if(CRYPTO_memcmp(replayKeys[i],key,32)==0){result=UA_STATUSCODE_BADSECURITYCHECKSFAILED;goto finish;}
    if(n>=UA_HYBRID_REPLAY_CAPACITY)goto finish;
    if(!rkIO(fd,(void*)key,32,16+(off_t)n*32,true) || fsync(fd)!=0)goto finish;
    memcpy(replayKeys[n],key,32);replayCount=n+1;result=UA_STATUSCODE_GOOD;
finish:
    flock(fd,LOCK_UN);close(fd);return result;
}
#endif

UA_StatusCode UA_HybridSecurityPolicy_reserveReplayKey(const UA_Byte key[32]) {
    if(!key || !CRYPTO_THREAD_run_once(&replayOnce, initReplayLock) || !replayLock ||
       !CRYPTO_THREAD_write_lock(replayLock))
        return UA_STATUSCODE_BADINTERNALERROR;
    UA_StatusCode r = UA_STATUSCODE_GOOD;
#if defined(UA_HYBRID_REPLAY_PERSISTENCE) && defined(__linux__)
    r=persistentReplay(key);
#ifdef UA_HYBRID_REPLAY_DIAGNOSTICS
    fprintf(stderr,"RK_RESERVATION_STATUS,0x%08x%c",(unsigned)r,10);fflush(stderr);
#endif
    goto done;
#endif
    for(size_t i=0; i<replayCount; ++i) {
        if(CRYPTO_memcmp(replayKeys[i], key, 32) == 0) {
            r = UA_STATUSCODE_BADSECURITYCHECKSFAILED;
            goto done;
        }
    }
    if(replayCount >= UA_HYBRID_REPLAY_CAPACITY) {
        r = UA_STATUSCODE_BADRESOURCEUNAVAILABLE;
        goto done;
    }
    memcpy(replayKeys[replayCount++], key, 32);
 done:
    CRYPTO_THREAD_unlock(replayLock);
    return r;
}
size_t UA_HybridSecurityPolicy_replayCacheCapacity(void) {
    return UA_HYBRID_REPLAY_CAPACITY;
}
size_t UA_HybridSecurityPolicy_replayCacheCount(void) {
    if(!CRYPTO_THREAD_run_once(&replayOnce, initReplayLock) || !replayLock ||
       !CRYPTO_THREAD_write_lock(replayLock)) return 0;
#if defined(UA_HYBRID_REPLAY_PERSISTENCE) && defined(__linux__)
    if(persistentReplay(NULL)!=UA_STATUSCODE_GOOD){CRYPTO_THREAD_unlock(replayLock);return 0;}
#endif
    size_t n = replayCount;
    CRYPTO_THREAD_unlock(replayLock);
    return n;
}

static int digestBytes(EVP_MD_CTX *d, const void *data, size_t n) {
    return n == 0 || (data && EVP_DigestUpdate(d, data, n) == 1);
}
static int digestU32(EVP_MD_CTX *d, UA_UInt32 n) {
    UA_Byte b[4]; writeU32(b,n); return digestBytes(d,b,sizeof(b));
}
static int digestLP(EVP_MD_CTX *d, const UA_ByteString *s) {
    return s && s->length <= UINT32_MAX && digestU32(d,(UA_UInt32)s->length) &&
        digestBytes(d,s->data,s->length);
}
static EVP_MD_CTX *digestStart(const char *domain) {
    EVP_MD_CTX *d = EVP_MD_CTX_new();
    if(!d || EVP_DigestInit_ex(d,EVP_sha256(),NULL) != 1 ||
       !digestBytes(d,domain,strlen(domain))) { EVP_MD_CTX_free(d); return NULL; }
    return d;
}
static int digestEnd(EVP_MD_CTX *d, UA_Byte out[32], int ok) {
    unsigned int n=0;
    ok = ok && EVP_DigestFinal_ex(d,out,&n) == 1 && n == 32;
    EVP_MD_CTX_free(d); return ok;
}
static int requestDigest(const UA_HybridChannelContext *c, UA_Boolean client,
                        UA_UInt32 type, UA_UInt32 oldId, UA_UInt32 rid,
                        const UA_ByteString *ec, UA_Byte out[32]) {
    EVP_MD_CTX *d=digestStart("open62541-hybrid-request-v2");
    if(!d) return 0;
    UA_String uri=UA_STRING(UA_SECURITY_POLICY_HYBRID_URI);
    const UA_Byte *cid=client ? c->localIdentity : c->remoteIdentity;
    const UA_Byte *sid=client ? c->remoteIdentity : c->localIdentity;
    int ok=digestLP(d,&uri) && digestBytes(d,cid,32) && digestBytes(d,sid,32) &&
        digestU32(d,type) && digestU32(d,oldId) && digestU32(d,rid) && digestLP(d,ec);
    return digestEnd(d,out,ok);
}
static int replayDigest(const UA_HybridChannelContext *c,
                        const UA_ByteString *ec, UA_Byte out[32]) {
    EVP_MD_CTX *d=digestStart("open62541-hybrid-replay-v2");
    if(!d) return 0;
    return digestEnd(d,out,digestBytes(d,c->remoteIdentity,32) &&
                     digestBytes(d,c->localIdentity,32) && digestLP(d,ec));
}
static int transcriptDigest(const UA_HybridChannelContext *c, UA_UInt32 ch,
                           UA_UInt32 tok, const UA_ByteString *ns,
                           const UA_ByteString *ct, const UA_Byte xp[32],
                           UA_Byte out[32]) {
    EVP_MD_CTX *d=digestStart("open62541-hybrid-transcript-v2");
    if(!d) return 0;
    UA_ByteString x={32,(UA_Byte*)(uintptr_t)xp};
    int ok=digestBytes(d,c->requestDigest,32) && digestU32(d,ch) &&
        digestU32(d,tok) && digestU32(d,(UA_UInt32)c->generation) &&
        digestLP(d,ns) && digestLP(d,ct) && digestLP(d,&x);
    return digestEnd(d,out,ok);
}
static int serverProof(const UA_Byte ms[32], const UA_Byte th[32], UA_Byte tag[32]) {
    static const char kd[]="open62541-hybrid-server-confirm-key-v2";
    static const char md[]="open62541-hybrid-server-confirm-v2";
    UA_Byte key[32]={0}, input[sizeof(md)-1+32];
    unsigned int n=0;
    EVP_MD_CTX *d=EVP_MD_CTX_new();
    int ok=d && EVP_DigestInit_ex(d,EVP_shake256(),NULL) == 1 &&
        digestBytes(d,kd,sizeof(kd)-1) && digestBytes(d,ms,32) &&
        digestBytes(d,th,32) && EVP_DigestFinalXOF(d,key,32) == 1;
    if(ok) {
        memcpy(input,md,sizeof(md)-1); memcpy(input+sizeof(md)-1,th,32);
        ok=HMAC(EVP_sha256(),key,32,input,sizeof(input),tag,&n) != NULL && n == 32;
    }
    EVP_MD_CTX_free(d); OPENSSL_cleanse(key,sizeof(key));
    OPENSSL_cleanse(input,sizeof(input)); return ok;
}

#ifdef UA_HYBRID_ENABLE_BENCHMARK_HOOKS

UA_EXPORT UA_Boolean
UA_HybridSecurityPolicy_benchRequestDigest(
    const void *channelContext, UA_Boolean client,
    UA_UInt32 type, UA_UInt32 oldId, UA_UInt32 rid,
    const UA_ByteString *envelope, UA_Byte out[32]) {
    if(!channelContext || !envelope || !out)
        return (UA_Boolean)0;
    return (UA_Boolean)(requestDigest(
        (const UA_HybridChannelContext *)channelContext,
        client, type, oldId, rid, envelope, out) != 0);
}

UA_EXPORT UA_Boolean
UA_HybridSecurityPolicy_benchReplayDigest(
    const void *channelContext,
    const UA_ByteString *envelope, UA_Byte out[32]) {
    if(!channelContext || !envelope || !out)
        return (UA_Boolean)0;
    return (UA_Boolean)(replayDigest(
        (const UA_HybridChannelContext *)channelContext,
        envelope, out) != 0);
}

/* Call once during setup, outside the timed region. */
UA_EXPORT UA_StatusCode
UA_HybridSecurityPolicy_benchSetTranscriptState(
    void *channelContext, UA_UInt32 generation,
    const UA_Byte requestHash[32]) {
    if(!channelContext || !requestHash)
        return UA_STATUSCODE_BADINVALIDARGUMENT;

    UA_HybridChannelContext *c =
        (UA_HybridChannelContext *)channelContext;
    c->generation = generation;
    memcpy(c->requestDigest, requestHash, 32);
    return UA_STATUSCODE_GOOD;
}

UA_EXPORT UA_Boolean
UA_HybridSecurityPolicy_benchTranscriptDigest(
    const void *channelContext,
    UA_UInt32 channelId, UA_UInt32 tokenId,
    const UA_ByteString *nonce,
    const UA_ByteString *ciphertext,
    const UA_Byte xPublic[32], UA_Byte out[32]) {
    if(!channelContext || !nonce || !ciphertext ||
       !xPublic || !out)
        return (UA_Boolean)0;

    return (UA_Boolean)(transcriptDigest(
        (const UA_HybridChannelContext *)channelContext,
        channelId, tokenId, nonce, ciphertext, xPublic, out) != 0);
}

UA_EXPORT UA_Boolean
UA_HybridSecurityPolicy_benchServerProof(
    const UA_Byte masterSecret[32],
    const UA_Byte transcriptHash[32], UA_Byte tag[32]) {
    if(!masterSecret || !transcriptHash || !tag)
        return (UA_Boolean)0;
    return (UA_Boolean)(serverProof(
        masterSecret, transcriptHash, tag) != 0);
}

#endif /* UA_HYBRID_ENABLE_BENCHMARK_HOOKS */

static void resetRound(UA_HybridChannelContext *c) {
    clearHybrid(c,true);
    OPENSSL_cleanse(c->requestDigest,sizeof(c->requestDigest));
    OPENSSL_cleanse(c->transcriptHash,sizeof(c->transcriptHash));
    c->requestBound=false; c->transcriptReady=false; c->boundTokenId=0;
    c->localKeysInstalled=false; c->remoteKeysInstalled=false; c->peerConfirmed=false;
}

static UA_StatusCode
buildEnvelope(UA_Byte type, UA_UInt32 generation,
              const UA_ByteString *nonce, const UA_ByteString *hqcData,
              const UA_Byte xPublic[HYBRID_X25519_KEY_LENGTH], UA_ByteString *out) {
    if(!nonce || !hqcData || !xPublic || !out || nonce->length != 32 ||
       hqcData->length > UINT32_MAX)
        return UA_STATUSCODE_BADINVALIDARGUMENT;
    size_t trailer=(type==ENVELOPE_SERVER) ? 64 : 0;
    size_t length=ENVELOPE_HEADER_LENGTH+nonce->length+hqcData->length+32+trailer;
    if(length < nonce->length || length < hqcData->length)
        return UA_STATUSCODE_BADENCODINGLIMITSEXCEEDED;
    UA_StatusCode r=UA_ByteString_allocBuffer(out,length);
    if(r != UA_STATUSCODE_GOOD) return r;
    UA_Byte *p=out->data;
    memcpy(p,envelopeMagic,4); p[4]=ENVELOPE_VERSION; p[5]=ENVELOPE_ALGORITHM;
    p[6]=type; p[7]=0; writeU32(p+8,generation); writeU32(p+12,32);
    writeU32(p+16,(UA_UInt32)hqcData->length); writeU32(p+20,32); p+=24;
    memcpy(p,nonce->data,32); p+=32;
    memcpy(p,hqcData->data,hqcData->length); p+=hqcData->length;
    memcpy(p,xPublic,32); p+=32;
    if(trailer) memset(p,0,trailer);
    return UA_STATUSCODE_GOOD;
}
typedef struct {
    UA_UInt32 generation;
    UA_ByteString nonce,hqcData;
    const UA_Byte *xPublic,*requestDigest,*tag;
} ParsedEnvelope;
static UA_StatusCode
parseEnvelope(const UA_ByteString *in, UA_Byte type, size_t hqcLength,
              ParsedEnvelope *p) {
    size_t trailer=(type==ENVELOPE_SERVER) ? 64 : 0;
    if(!in || !p || in->length < ENVELOPE_HEADER_LENGTH+trailer ||
       memcmp(in->data,envelopeMagic,4) != 0 || in->data[4] != ENVELOPE_VERSION ||
       in->data[5] != ENVELOPE_ALGORITHM || in->data[6] != type || in->data[7] != 0)
        return UA_STATUSCODE_BADDECODINGERROR;
    UA_UInt32 nl=readU32(in->data+12), hl=readU32(in->data+16), xl=readU32(in->data+20);
    if(nl != 32 || hl != hqcLength || xl != 32 ||
       (size_t)nl+hl+xl != in->length-24-trailer)
        return UA_STATUSCODE_BADSECURITYCHECKSFAILED;
    p->generation=readU32(in->data+8);
    p->nonce.length=nl; p->nonce.data=in->data+24;
    p->hqcData.length=hl; p->hqcData.data=p->nonce.data+nl;
    p->xPublic=p->hqcData.data+hl;
    p->requestDigest=trailer ? p->xPublic+32 : NULL;
    p->tag=trailer ? p->requestDigest+32 : NULL;
    return UA_STATUSCODE_GOOD;
}

UA_StatusCode
UA_HybridSecurityPolicy_prepareClientNonce(void *context,
    const UA_ByteString *nonce, UA_ByteString *out) {
    UA_HybridChannelContext *c=hybrid(context);
    if(!c || !nonce || !out) return UA_STATUSCODE_BADINVALIDARGUMENT;
    if(c->generation >= UINT32_MAX) {
        resetRound(c); c->state=UA_HYBRID_STATE_FAILED;
        return UA_STATUSCODE_BADSECURITYCHECKSFAILED;
    }
    resetRound(c); c->role=UA_HYBRID_ROLE_CLIENT; ++c->generation;
    c->hqc=hybrid_hqc_context_new(); if(!c->hqc) goto error;
    size_t pk=hybrid_hqc_public_key_length(c->hqc), sk=hybrid_hqc_secret_key_length(c->hqc);
    if(!pk || !sk || UA_ByteString_allocBuffer(&c->hqcPublicKey,pk) ||
       UA_ByteString_allocBuffer(&c->hqcSecretKey,sk) ||
       !hybrid_hqc_keygen(c->hqc,c->hqcPublicKey.data,c->hqcSecretKey.data) ||
       !hybrid_x25519_keygen(&c->x25519PrivateKey,c->x25519PublicKey)) goto error;
    c->x25519Ready=true; c->state=UA_HYBRID_STATE_CLIENT_MATERIAL_READY;
    if(buildEnvelope(ENVELOPE_CLIENT,(UA_UInt32)c->generation,nonce,&c->hqcPublicKey,
                     c->x25519PublicKey,out) == UA_STATUSCODE_GOOD)
        return UA_STATUSCODE_GOOD;
 error:
    resetRound(c); c->state=UA_HYBRID_STATE_FAILED;
    return UA_STATUSCODE_BADSECURITYCHECKSFAILED;
}
UA_StatusCode
UA_HybridSecurityPolicy_bindClientRequest(void *context, UA_UInt32 type,
    UA_UInt32 oldId, UA_UInt32 rid, const UA_ByteString *ec) {
    UA_HybridChannelContext *c=hybrid(context);
    if(!c || c->role != UA_HYBRID_ROLE_CLIENT || c->requestBound ||
       c->state != UA_HYBRID_STATE_CLIENT_MATERIAL_READY)
        return UA_STATUSCODE_BADINVALIDSTATE;
    if(!requestDigest(c,true,type,oldId,rid,ec,c->requestDigest))
        return UA_STATUSCODE_BADINTERNALERROR;
    c->requestBound=true; return UA_STATUSCODE_GOOD;
}
UA_StatusCode
UA_HybridSecurityPolicy_processClientNonce(void *context,
    const UA_ByteString *in, UA_ByteString *original, UA_UInt32 type,
    UA_UInt32 oldId, UA_UInt32 rid, const UA_ByteString *previous) {
    UA_HybridChannelContext *c=hybrid(context);
    if(!c || !in || !original || !previous) return UA_STATUSCODE_BADINVALIDARGUMENT;
    HybridHqcContext *h=hybrid_hqc_context_new();
    ParsedEnvelope p; memset(&p,0,sizeof(p));
    UA_Byte q[32],rk[32],xs[32]={0},*hs=NULL; size_t ssl=0;
    UA_StatusCode r=UA_STATUSCODE_BADSECURITYCHECKSFAILED;
    if(!h || parseEnvelope(in,ENVELOPE_CLIENT,hybrid_hqc_public_key_length(h),&p) ||
       !p.generation || p.generation <= c->generation ||
       UA_ByteString_equal(&p.nonce,previous) ||
       !requestDigest(c,false,type,oldId,rid,in,q) || !replayDigest(c,in,rk)) goto error;
    r=UA_HybridSecurityPolicy_reserveReplayKey(rk);
    if(r != UA_STATUSCODE_GOOD) goto error;
    resetRound(c); c->role=UA_HYBRID_ROLE_SERVER; c->generation=p.generation;
    c->hqc=h; h=NULL; memcpy(c->requestDigest,q,32); c->requestBound=true;
    memcpy(c->peerX25519PublicKey,p.xPublic,32);
    size_t ctl=hybrid_hqc_ciphertext_length(c->hqc);
    ssl=hybrid_hqc_shared_secret_length(c->hqc); hs=(UA_Byte *)OPENSSL_malloc(ssl);
    r=UA_STATUSCODE_BADSECURITYCHECKSFAILED;
    if(!ctl || !ssl || !hs || UA_ByteString_copy(&p.nonce,original) ||
       UA_ByteString_copy(&p.hqcData,&c->hqcPublicKey) ||
       UA_ByteString_allocBuffer(&c->hqcCiphertext,ctl) ||
       !hybrid_hqc_encaps(c->hqc,c->hqcPublicKey.data,c->hqcCiphertext.data,hs) ||
       !hybrid_x25519_keygen(&c->x25519PrivateKey,c->x25519PublicKey) ||
       !hybrid_x25519_derive(c->x25519PrivateKey,c->peerX25519PublicKey,xs) ||
       !hybrid_master_secret(hs,ssl,xs,c->masterSecret)) goto error;
    OPENSSL_clear_free(hs,ssl); OPENSSL_cleanse(xs,sizeof(xs));
    c->x25519Ready=true; c->masterSecretReady=true;
    c->state=UA_HYBRID_STATE_MASTER_SECRET_READY; return UA_STATUSCODE_GOOD;
 error:
    hybrid_hqc_context_free(h); if(hs) OPENSSL_clear_free(hs,ssl);
    OPENSSL_cleanse(xs,sizeof(xs)); UA_ByteString_clear(original);
    resetRound(c); c->state=UA_HYBRID_STATE_FAILED; return r;
}
UA_StatusCode
UA_HybridSecurityPolicy_prepareServerNonce(void *context,
    const UA_ByteString *nonce, UA_UInt32 ch, UA_UInt32 tok, UA_ByteString *out) {
    UA_HybridChannelContext *c=hybrid(context);
    if(!c || !nonce || !out || c->role != UA_HYBRID_ROLE_SERVER ||
       !c->masterSecretReady || !c->requestBound || !c->x25519Ready || !ch || !tok)
        return UA_STATUSCODE_BADINVALIDSTATE;
    UA_StatusCode r=buildEnvelope(ENVELOPE_SERVER,(UA_UInt32)c->generation,nonce,
                                 &c->hqcCiphertext,c->x25519PublicKey,out);
    if(r != UA_STATUSCODE_GOOD) return r;
    UA_Byte *tail=out->data+out->length-64;
    memcpy(tail,c->requestDigest,32);
    if(!transcriptDigest(c,ch,tok,nonce,&c->hqcCiphertext,c->x25519PublicKey,
                         c->transcriptHash) ||
       !serverProof(c->masterSecret,c->transcriptHash,tail+32)) {
        secureStringClear(out); resetRound(c); c->state=UA_HYBRID_STATE_FAILED;
        return UA_STATUSCODE_BADSECURITYCHECKSFAILED;
    }
    c->transcriptReady=true; c->boundTokenId=tok; return UA_STATUSCODE_GOOD;
}
UA_StatusCode
UA_HybridSecurityPolicy_processServerNonce(void *context,
    const UA_ByteString *in, UA_UInt32 ch, UA_UInt32 tok, UA_ByteString *original) {
    UA_HybridChannelContext *c=hybrid(context);
    if(!c || !in || !original || c->role != UA_HYBRID_ROLE_CLIENT ||
       !c->requestBound || !c->hqc || !c->x25519PrivateKey || !ch || !tok)
        return UA_STATUSCODE_BADINVALIDSTATE;
    ParsedEnvelope p; memset(&p,0,sizeof(p));
    UA_Byte xs[32]={0},tag[32]={0},*hs=NULL; size_t ssl=0;
    if(parseEnvelope(in,ENVELOPE_SERVER,hybrid_hqc_ciphertext_length(c->hqc),&p) ||
       p.generation != c->generation || CRYPTO_memcmp(p.requestDigest,c->requestDigest,32))
        goto error;
    memcpy(c->peerX25519PublicKey,p.xPublic,32);
    ssl=hybrid_hqc_shared_secret_length(c->hqc); hs=(UA_Byte *)OPENSSL_malloc(ssl);
    if(!ssl || !hs || !hybrid_hqc_decaps(c->hqc,p.hqcData.data,c->hqcSecretKey.data,hs) ||
       !hybrid_x25519_derive(c->x25519PrivateKey,c->peerX25519PublicKey,xs) ||
       !hybrid_master_secret(hs,ssl,xs,c->masterSecret) ||
       !transcriptDigest(c,ch,tok,&p.nonce,&p.hqcData,p.xPublic,c->transcriptHash) ||
       !serverProof(c->masterSecret,c->transcriptHash,tag) ||
       CRYPTO_memcmp(tag,p.tag,32) || UA_ByteString_copy(&p.nonce,original)) goto error;
    OPENSSL_clear_free(hs,ssl); OPENSSL_cleanse(xs,sizeof(xs));
    OPENSSL_cleanse(tag,sizeof(tag)); c->requestBound=false;
    c->masterSecretReady=true; c->transcriptReady=true; c->boundTokenId=tok;
    c->state=UA_HYBRID_STATE_MASTER_SECRET_READY; return UA_STATUSCODE_GOOD;
 error:
    if(hs) OPENSSL_clear_free(hs,ssl);
    OPENSSL_cleanse(xs,sizeof(xs));
    OPENSSL_cleanse(tag,sizeof(tag)); UA_ByteString_clear(original);
    resetRound(c); c->state=UA_HYBRID_STATE_FAILED;
    return UA_STATUSCODE_BADSECURITYCHECKSFAILED;
}
UA_StatusCode UA_HybridSecurityPolicy_getTranscriptHash(const void *context, UA_Byte out[32]) {
    const UA_HybridChannelContext *c=hybridConst(context);
    if(!c || !out || !c->transcriptReady) return UA_STATUSCODE_BADINVALIDSTATE;
    memcpy(out,c->transcriptHash,32); return UA_STATUSCODE_GOOD;
}
void UA_HybridSecurityPolicy_markKeysInstalled(void *context, UA_Boolean local) {
    UA_HybridChannelContext *c=hybrid(context); if(!c) return;
    if(local) c->localKeysInstalled=true; else c->remoteKeysInstalled=true;
    if(c->localKeysInstalled && c->remoteKeysInstalled) {
        clearHybrid(c,true); c->state=UA_HYBRID_STATE_KEYS_DERIVED;
    }
}
void UA_HybridSecurityPolicy_markPeerConfirmed(void *context, UA_UInt32 tok) {
    UA_HybridChannelContext *c=hybrid(context);
    if(c && c->transcriptReady && tok == c->boundTokenId) c->peerConfirmed=true;
}
UA_Boolean UA_HybridSecurityPolicy_isPeerConfirmed(const void *context) {
    const UA_HybridChannelContext *c=hybridConst(context); return c && c->peerConfirmed;
}

UA_StatusCode
UA_HybridSecurityPolicy_getMasterSecret(const void *channelContext,
    UA_Byte out[HYBRID_MASTER_SECRET_LENGTH]) {
    const UA_HybridChannelContext *c=hybridConst(channelContext);
    if(!c || !out || !c->masterSecretReady) return UA_STATUSCODE_BADINVALIDSTATE;
    memcpy(out,c->masterSecret,HYBRID_MASTER_SECRET_LENGTH);
    return UA_STATUSCODE_GOOD;
}

UA_StatusCode
UA_HybridSecurityPolicy_getChannelInfo(const void *channelContext,
    UA_HybridChannelRole *role, UA_UInt32 *generation) {
    const UA_HybridChannelContext *c=hybridConst(channelContext);
    if(!c || !role || !generation ||
       (c->role != UA_HYBRID_ROLE_CLIENT &&
        c->role != UA_HYBRID_ROLE_SERVER) ||
       c->generation == 0 || c->generation > UINT32_MAX)
        return UA_STATUSCODE_BADINVALIDSTATE;
    *role=c->role;
    *generation=(UA_UInt32)c->generation;
    return UA_STATUSCODE_GOOD;
}

UA_StatusCode
UA_HybridSecurityPolicy_selfTest(UA_HybridChannelContext *client,
    UA_Byte master[HYBRID_MASTER_SECRET_LENGTH],
    UA_Byte keyBlock[HYBRID_KEYBLOCK_LENGTH]) {
    static UA_Byte nonceData[32]={0};
    static const UA_Byte context[]="open62541-hybrid-policy-foundation-test-v2";
    UA_HybridChannelContext *server=NULL;
    UA_ByteString nonce={sizeof(nonceData),nonceData}, ce=UA_BYTESTRING_NULL;
    UA_ByteString se=UA_BYTESTRING_NULL, cn=UA_BYTESTRING_NULL, sn=UA_BYTESTRING_NULL;
    UA_Byte serverMaster[HYBRID_MASTER_SECRET_LENGTH]={0};
    UA_Byte serverBlock[HYBRID_KEYBLOCK_LENGTH]={0};
    UA_StatusCode r=allocateContext(UA_HYBRID_ROLE_SERVER,&server);
    if(r==UA_STATUSCODE_GOOD) r=UA_HybridSecurityPolicy_prepareClientNonce(client,&nonce,&ce);
    if(r==UA_STATUSCODE_GOOD) r=UA_HybridSecurityPolicy_bindClientRequest(client,0,0,1,&ce);
    UA_ByteString previous=UA_BYTESTRING_NULL;
    if(r==UA_STATUSCODE_GOOD) r=UA_HybridSecurityPolicy_processClientNonce(server,&ce,&cn,0,0,1,&previous);
    if(r==UA_STATUSCODE_GOOD) r=UA_HybridSecurityPolicy_prepareServerNonce(server,&nonce,1,1,&se);
    if(r==UA_STATUSCODE_GOOD) r=UA_HybridSecurityPolicy_processServerNonce(client,&se,1,1,&sn);
    if(r==UA_STATUSCODE_GOOD) r=UA_HybridSecurityPolicy_getMasterSecret(client,master);
    if(r==UA_STATUSCODE_GOOD) r=UA_HybridSecurityPolicy_getMasterSecret(server,serverMaster);
    if(r==UA_STATUSCODE_GOOD && CRYPTO_memcmp(master,serverMaster,sizeof(serverMaster)))
        r=UA_STATUSCODE_BADSECURITYCHECKSFAILED;
    if(r==UA_STATUSCODE_GOOD &&
       (!hybrid_derive_keyblock(master,"client-to-server",context,sizeof(context)-1,keyBlock) ||
        !hybrid_derive_keyblock(serverMaster,"client-to-server",context,sizeof(context)-1,serverBlock) ||
        CRYPTO_memcmp(keyBlock,serverBlock,sizeof(serverBlock))))
        r=UA_STATUSCODE_BADSECURITYCHECKSFAILED;
    client->state=(r==UA_STATUSCODE_GOOD) ? UA_HYBRID_STATE_KEYS_DERIVED : UA_HYBRID_STATE_FAILED;
    UA_HybridSecurityPolicy_deleteChannelContext(server);
    secureStringClear(&ce); secureStringClear(&se);
    secureStringClear(&cn); secureStringClear(&sn);
    OPENSSL_cleanse(serverMaster,sizeof(serverMaster));
    OPENSSL_cleanse(serverBlock,sizeof(serverBlock));
    return r;
}
