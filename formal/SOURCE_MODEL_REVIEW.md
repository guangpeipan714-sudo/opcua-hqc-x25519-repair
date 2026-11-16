# Repair source-model mapping

The model represents the Repair secure channel on an attacker-controlled symbolic network. It uses fixed trusted identities and ideal cryptographic primitives, with one ISSUE and one RENEW per connection and unbounded concurrent connections.

| Mechanism | Implementation | Symbolic representation |
| --- | --- | --- |
| Hybrid key establishment | [hybrid_kem.c](../source/plugins/crypto/hybrid/hybrid_kem.c) and [ua_securitypolicy_hybrid.c](../source/plugins/crypto/hybrid/ua_securitypolicy_hybrid.c) | HQC encapsulation and implicit rejection, an X25519 Diffie–Hellman equation, and domain-separated SHAKE256 derivation. |
| Request binding and server confirmation | [ua_securitypolicy_hybrid.c](../source/plugins/crypto/hybrid/ua_securitypolicy_hybrid.c) | The request digest, transcript hash and server MAC bind the modeled request and response context. |
| Pending request and generation checks | [ua_client_connect.c](../source/src/client/ua_client_connect.c), [ua_services_securechannel.c](../source/src/server/ua_services_securechannel.c) and [ua_securitypolicy_hybrid.c](../source/plugins/crypto/hybrid/ua_securitypolicy_hybrid.c) | Request IDs may recur across connections. Peer acceptance requires the pending transaction and the matching channel generation. |
| Replay state | [ua_securitypolicy_hybrid.c](../source/plugins/crypto/hybrid/ua_securitypolicy_hybrid.c) | Connections share a locked, append-only table representing successful reservation in trusted, intact storage. |
| Directional keys and bidirectional data | [ua_securechannel_crypto.c](../source/src/ua_securechannel_crypto.c) and [ua_securechannel.c](../source/src/ua_securechannel.c) | The protected message body and the receiving context bind the channel, token and direction. The public channel and token IDs are checked before decryption. |

The symbolic reachability and agreement claims apply under these abstractions. The model omits certificate-chain processing, encoding and parsing, overlapping token lifetimes, time and counter behavior, storage failures and host restart behavior. The storage assumption covers retention of the same non-rolled-back replay history across connections. The paper reports implementation tests separately.
