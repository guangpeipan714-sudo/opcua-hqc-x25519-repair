"""Check the replay-store argument in Supplementary Appendix C.

Fix one replay key x. Only a lookup of x that observes absence can
create a pending insertion. Requests for other keys, unsuccessful
lookups and waiting threads have no effect on this projection.
Holding the common lock for another key can only delay these transitions.
A successful insert enables one ServerRequest, which may interleave
with return of the lock token. Counts are not bounded in the search.
The mapping of the protocol onto this automaton is a manual argument.
This is not a ProVerif result for Q08.
"""
from collections import deque
from typing import NamedTuple


class State(NamedTuple):
    seen: bool
    lock: str
    pending: int
    accepted: int


def steps(s):
    if s.lock == "free" and not s.seen:
        yield "miss under lock", s._replace(lock="miss")
    if s.lock == "miss":
        yield "insert", s._replace(seen=True, lock="inserted", pending=s.pending + 1)
    if s.lock == "inserted":
        yield "unlock", s._replace(lock="free")
    if s.pending > 0:
        yield "ServerRequest", s._replace(pending=s.pending - 1, accepted=s.accepted + 1)


def check():
    initial = State(False, "free", 0, 0)
    queue = deque([initial])
    visited = {initial}
    transitions = 0
    while queue:
        state = queue.popleft()
        for label, target in steps(state):
            transitions += 1
            print(state, label, target)
            if target.pending + target.accepted != int(target.seen):
                raise RuntimeError("reservation invariant violated")
            if target not in visited:
                visited.add(target)
                queue.append(target)
    maximum = max(s.accepted for s in visited)
    if maximum != 1:
        raise RuntimeError("no acceptance or repeated acceptance")
    print(f"states={len(visited)} edges={transitions} max_acceptances={maximum}")


if __name__ == "__main__":
    check()
