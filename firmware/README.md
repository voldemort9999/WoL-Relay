# Board firmware

**The source is not in this repository yet.** The running build has Wi-Fi and signing keys compiled in, so it will be published once those are moved to a separate, ignored `secrets.h`.

What the board does, as seen from the client:

- Listens for signed commands on the message service and on `POST /cmd`.
- Sends the Wake-on-LAN magic packet over the Ethernet cable, over Wi-Fi, or both.
- Passes shutdown, restart, hibernate and sleep on to the PC.
- Watches the PC and reports when it is really on or off, on `GET /event` and over the internet.
- Tells apart a PC that is on, off, not answering, or without power.

The full contract is in [docs/PROTOCOL.md](../docs/PROTOCOL.md). To try the client without a board, use the [simulator](../simulator/simulator.py).
