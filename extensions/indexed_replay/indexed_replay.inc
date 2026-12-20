/* SPDX-License-Identifier: MPL-2.0
 * Indexed, append-only HQCRK2 storage for Linux. Included in a separate build
 * of ua_securitypolicy_hybrid.c, while the existing process lock is held.
 * On-disk format and failure statuses are unchanged. Trusted, stable state
 * path and rollback prevention are deployment assumptions.
 */
#include <sys/types.h>
#include <limits.h>

typedef struct {
    UA_Byte key[32];
    UA_Boolean occupied;
} ReplaySlot;

typedef struct {
    dev_t dev;
    ino_t ino;
    size_t size, slots;
    ReplaySlot *items;
    UA_Boolean valid;
} ReplayIndex;
static ReplayIndex tableIndex;

static size_t replayMaxRecords(void) {
    /* A representability limit, not a guarantee of disk or RAM availability. */
    size_t slots = 1;
    while(slots <= SIZE_MAX / sizeof(ReplaySlot) / 2)
        slots *= 2;
    const uintmax_t maxOffset = sizeof(off_t) >= 8 ? INT64_MAX : INT32_MAX;
    const uintmax_t fileMax = (maxOffset - 16u) / 32u;
    const size_t indexMax = slots - slots / 4;
    return fileMax < indexMax ? (size_t)fileMax : indexMax;
}

static void replayReset(void) {
    free(tableIndex.items);
    memset(&tableIndex, 0, sizeof(tableIndex));
}

static ReplaySlot *replayFind(ReplaySlot *items, size_t count, const UA_Byte key[32]) {
    /* RK is a SHA-256 digest. A prefix selects only the starting bucket.
     * Match all 32 bytes, even when several records have the same prefix. */
    size_t hash = 0;
    memcpy(&hash, key, sizeof(hash));
    size_t i = hash & (count - 1);
    while(items[i].occupied && CRYPTO_memcmp(items[i].key, key, 32) != 0)
        i = (i + 1) & (count - 1);
    return &items[i];
}

static UA_Boolean replaySpace(size_t need) {
    if(need > replayMaxRecords())
        return false;
    size_t n = tableIndex.slots ? tableIndex.slots : 64;
    while(need > n - n/4) {
        if(n > SIZE_MAX / sizeof(ReplaySlot) / 2)
            return false;
        n *= 2;
    }
    if(n == tableIndex.slots)
        return true;
    ReplaySlot *fresh = (ReplaySlot *)calloc(n, sizeof(ReplaySlot));
    if(!fresh)
        return false;
    for(size_t j = 0; j < tableIndex.slots; ++j) {
        ReplaySlot *old = &tableIndex.items[j];
        if(old->occupied)
            *replayFind(fresh, n, old->key) = *old;
    }
    free(tableIndex.items);
    tableIndex.items = fresh;
    tableIndex.slots = n;
    return true;
}

static void replayRemember(ReplaySlot *dst, const UA_Byte key[32]) {
    memcpy(dst->key, key, 32);
    dst->occupied = true;
    tableIndex.size++;
}

static UA_Boolean replayCatchUp(int fd, const struct stat *st, size_t n) {
    if(!tableIndex.valid || tableIndex.dev != st->st_dev || tableIndex.ino != st->st_ino) {
        replayReset();
        tableIndex.dev = st->st_dev;
        tableIndex.ino = st->st_ino;
        tableIndex.valid = true;
    }
    if(n < tableIndex.size || !replaySpace(n))
        return false;
    UA_Byte buf[256][32];
    while(tableIndex.size < n) {
        size_t k = n - tableIndex.size;
        if(k > 256)
            k = 256;
        if(!rkIO(fd, buf, k*32, 16 + (off_t)tableIndex.size * 32, false))
            return false;
        for(size_t j = 0; j < k; ++j) {
            ReplaySlot *s = replayFind(tableIndex.items, tableIndex.slots, buf[j]);
            if(s->occupied)
                return false;
            replayRemember(s, buf[j]);
        }
    }
    return true;
}

static UA_StatusCode persistentReplay(const UA_Byte *key) {
    static const UA_Byte magic[16]={'H','Q','C','R','K','2',0,0,0,0,0,0,0,0,0,1};
    const char *path = getenv("UA_HYBRID_REPLAY_CACHE_FILE");
    if(!path || path[0] != '/' || strlen(path) > 4096)
        return UA_STATUSCODE_BADCONFIGURATIONERROR;
    int fd = open(path, O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC, 0600);
    if(fd < 0)
        return UA_STATUSCODE_BADRESOURCEUNAVAILABLE;
    UA_StatusCode result = UA_STATUSCODE_BADRESOURCEUNAVAILABLE;
    if(flock(fd, LOCK_EX) != 0) {
        close(fd);
        return result;
    }
    struct stat st;
    UA_Byte header[16], record[32];
    uintmax_t n;
    ReplaySlot *slot;
    if(fstat(fd, &st) != 0 || !S_ISREG(st.st_mode) || st.st_uid != geteuid() ||
       st.st_nlink != 1 || (st.st_mode & 077) != 0)
        goto done;
    if(tableIndex.valid && tableIndex.dev == st.st_dev && tableIndex.ino == st.st_ino &&
       st.st_size < 16 + (off_t)tableIndex.size * 32)
        goto done;
    if(st.st_size == 0) {
        memcpy(header, magic, 16);
        if(!rkIO(fd, header, 16, 0, true) || fsync(fd) != 0)
            goto done;
        st.st_size = 16;
    }
    if(st.st_size < 16 || (st.st_size - 16) % 32 != 0 ||
       !rkIO(fd, header, 16, 0, false) || CRYPTO_memcmp(header, magic, 16) != 0)
        goto done;
    /* Retry parent sync when the first operation on a new path failed. */
    if((!tableIndex.valid || tableIndex.dev != st.st_dev || tableIndex.ino != st.st_ino) &&
       !rkSyncParent(path))
        goto done;
    n = (uintmax_t)(st.st_size - 16) / 32u;
    if(n > replayMaxRecords() || !replayCatchUp(fd, &st, (size_t)n))
        goto done;
    replayCount = tableIndex.size;
    if(!key) {
        result = UA_STATUSCODE_GOOD;
        goto done;
    }
    slot = replayFind(tableIndex.items, tableIndex.slots, key);
    if(slot->occupied) {
        result = UA_STATUSCODE_BADSECURITYCHECKSFAILED;
        goto done;
    }
    if(n >= replayMaxRecords() || !replaySpace((size_t)n + 1))
        goto done;
    slot = replayFind(tableIndex.items, tableIndex.slots, key);
    memcpy(record, key, 32);
    if(!rkIO(fd, record, 32, st.st_size, true) || fsync(fd) != 0)
        goto done;
    replayRemember(slot, key);
    replayCount = tableIndex.size;
    result = UA_STATUSCODE_GOOD;
done:
    flock(fd, LOCK_UN);
    close(fd);
    return result;
}
