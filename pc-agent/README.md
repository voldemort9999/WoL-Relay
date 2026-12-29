# Windows agent

**The source is not in this repository yet.** Like the firmware, the installed copy contains private keys and will be published once they are moved to a settings file.

A PC that is off can be woken by a network packet alone. Turning it off needs something running in Windows, and that is this agent. It:

- accepts the same signed commands as the board, over UDP port 50510 and over the internet;
- runs shutdown, restart, hibernate or sleep;
- reports how long Windows has been up and whether the PC has internet.

The message format is in [docs/PROTOCOL.md](../docs/PROTOCOL.md).
