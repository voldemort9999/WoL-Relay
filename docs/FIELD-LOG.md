# Field log

These are results from the working relay and a real Windows PC, recorded by the client between 26 and 29 December 2026. The client writes this log by itself. The original was in Hinglish and is translated here.

## Commands confirmed by the board

| When | Command | Path of the confirmation | Result |
|---|---|---|---|
| 26 Dec, 23:41 | Wake | Local Wi-Fi | Windows ready after 26 s |
| 26 Dec, 23:45 | Hibernate | Local Wi-Fi | PC off after 4 s |
| 26 Dec, 23:46 | Wake from hibernate, magic packet over Wi-Fi | Internet | Windows ready after 17 s |
| 28 Dec, 12:14 | Shutdown | Local Wi-Fi | PC off after 15 s |
| 28 Dec, 12:28 | Hibernate | Local Wi-Fi | PC off after 4 s |
| 29 Dec, 00:20 | Shutdown | Local Wi-Fi | PC off after 13 s |
| 29 Dec, 00:21 | Wake from shutdown, magic packet over the cable | Internet | Windows ready after 27 s |

## One full cycle, as logged

```
29-12-2026 00:20:45  SHUTDOWN sent (route: auto, internet yes, Wi-Fi yes)
29-12-2026 00:20:45       0.3s  Wi-Fi -> PC: ok shutdown
29-12-2026 00:20:45       0.4s  Wi-Fi -> Board: ok shutdown
29-12-2026 00:20:47       2.1s  internet -> PC: ok shutdown
29-12-2026 00:21:02      16.8s  Wi-Fi -> Board: done shutdown, PC off after 13 s
29-12-2026 00:21:02  RESULT: DONE, shutdown, PC off after 13 s
29-12-2026 00:21:20  WAKE sent (route: cable, internet yes, Wi-Fi no)
29-12-2026 00:21:25       5.1s  internet -> Board: ok wake sent (cable)
29-12-2026 00:21:53      33.5s  internet -> Board: done wake, Windows ready after 27 s
29-12-2026 00:21:53  RESULT: DONE, wake, Windows ready after 27 s
```

## What the log does not show

- **Sleep (S3):** the command is supported, but this log has no sleep cycle in it yet.
- **Three wake attempts on 28 December got no reply.** The board could not be reached on any path, and the client reported that instead of waiting forever. The log does not say why.
- Some commands have an `ok` but no final result, because the client was closed or stopped waiting first.
