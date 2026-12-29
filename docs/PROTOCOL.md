# Command protocol, version 1

One text line carries one command. The same line is accepted over the internet, over local HTTP and over UDP, so a command can be sent on several paths at once and still run only once.

## Command

```
v1|<command>|<route>|<unix time>|<nonce>|<signature>
```

| Field | Values |
|---|---|
| `command` | `wake`, `shutdown`, `restart`, `hibernate`, `sleep`, `status` |
| `route` | `auto`, `net`, `cable`, `wifi` |
| `unix time` | Seconds since 1970, set by the sender |
| `nonce` | 16 random hex characters, new for every command |
| `signature` | HMAC-SHA256 of everything before the last `\|`, as 64 hex characters |

## Reply

```
r1|<who>|<nonce>|<text>|<signature>
```

`who` is `esp` (the board) or `pc` (the Windows agent). The nonce is copied from the command, so the client can match a reply to its request and ignore everything else.

| Text starts with | Meaning |
|---|---|
| `ok` | Accepted. The outcome is not known yet |
| `done` | Finished and confirmed, for example `done wake, Windows ready after 27 s` |
| `fail` | Tried, but the PC did not reach the requested state |
| `err` | The command could not be handled |

A `status` reply from the board looks like this:

```
pc=on last=shutdown agent=[up=1260 net=up]
```

`pc` is one of `on`, `off`, `silent` (link is up but Windows is not answering) or `nopower` (the PC's network port is dead).

## Transports

| Path | Address | Notes |
|---|---|---|
| Internet | `POST https://ntfy.sh/<topic>` | Replies are streamed from `/<reply topic>/raw` |
| Local HTTP | `POST http://<board>/cmd` | The response body is the first reply |
| Local HTTP | `GET http://<board>/event` | `<nonce>\|<text>`, where the text is `waiting` until the outcome is known |
| Local UDP | Port 50510 on the PC | Reaches the PC agent without the board |

## Rules for a receiver

1. Check the signature with a constant-time comparison. Drop the line silently if it is wrong.
2. Drop commands whose time is too far from the receiver's clock. The simulator allows 120 seconds.
3. Remember recent nonces. If one comes again, send the first answer again and do not act twice.

The simulator follows all three rules, and [the tests](../tests/test_client.py) check them there.
