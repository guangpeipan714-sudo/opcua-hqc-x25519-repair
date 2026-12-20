/* Local unit harness. Compiled separately and never linked into the server. */
#define _POSIX_C_SOURCE 200809L
#include "ua_securitypolicy_hybrid.c"
#define PUBLIC __attribute__((visibility("default")))
static int failNext;
int __real_fsync(int fd);
int __wrap_fsync(int fd) {
    if(failNext) { failNext=0; errno=EIO; return -1; }
    return __real_fsync(fd);
}
PUBLIC void failSync(void) {failNext=1;}
PUBLIC UA_UInt32 reserve(const UA_Byte k[32]) {
    return UA_HybridSecurityPolicy_reserveReplayKey(k);
}
PUBLIC size_t countKeys(void) { return UA_HybridSecurityPolicy_replayCacheCount(); }
PUBLIC size_t limitKeys(void) { return UA_HybridSecurityPolicy_replayCacheCapacity(); }
PUBLIC int digests(const UA_Byte *cl, const UA_Byte *sv, UA_UInt32 rid,
                   UA_Byte *envelope, UA_Byte *out) {
    UA_HybridChannelContext peer;
    memset(&peer, 0, sizeof(peer));
    UA_ByteString ec = {2329, envelope};
    memcpy(peer.remoteIdentity, cl, 32);
    memcpy(peer.localIdentity, sv, 32);
    if(!requestDigest(&peer, false, 1, 17, rid, &ec, out) ||
       !replayDigest(&peer, &ec, out + 32))
        return 0;
    memcpy(peer.localIdentity, cl, 32);
    memcpy(peer.remoteIdentity, sv, 32);
    return requestDigest(&peer, true, 1, 17, rid, &ec, out + 64);
}
