# WoL-Relay

**Turn a desktop PC on and off from anywhere, even when it is fully shut down.**

![Render of the closed relay box with its Ethernet and USB cables](docs/images/hero.png)

WoL-Relay is a small box that stays next to a PC and draws its own power. It listens for signed commands over the internet or local Wi-Fi, wakes the PC over an Ethernet cable, and reports back when Windows is really running. It is built from an ESP32 board, a W5500 Ethernet module and a 3D-printed enclosure.

It is in use today. In the [field log](docs/FIELD-LOG.md), a PC that had been shut down was woken over the internet and had Windows ready **27 seconds** later.

## Why it exists

Remote desktop only works while the PC is on. Leaving a desktop on all day wastes power, and Wake-on-LAN packets normally do not cross the internet. A hostel or campus network also gives no access to the router, so port forwarding is not an option.

The relay solves this with an outgoing connection only. No router settings, open ports or fixed IP address are needed.

## What it can do

| Command | Windows power state | Result |
|---|---|---|
| **Wake** | From S3, S4 or S5 | Turns the PC on and confirms when Windows is ready |
| **Shutdown** | S5 | Turns the PC off and confirms it |
| **Hibernate** | S4 | Saves the session to disk and turns off |
| **Sleep** | S3 | Low-power standby |
| **Restart** | | Reboots Windows |
| **Status** | | On, off, not answering, or no power |

Wake from S4 and S5 is confirmed in the field log. The log has no sleep cycle yet.

## How it works

```mermaid
flowchart LR
    L["Laptop<br/>pc_control.py"]
    N(["ntfy message service<br/>(internet)"])
    B["WoL-Relay board<br/>ESP32 + W5500"]
    P["Desktop PC<br/>Windows agent"]

    L -- "signed command" --> N
    N --> B
    N --> P
    L -- "same Wi-Fi: HTTP" --> B
    L -- "same Wi-Fi: UDP" --> P
    B == "Ethernet cable" ==> P
    B -. "Wi-Fi" .-> P
```

The client sends each command over every available path at the same time. The first genuine reply wins, and a one-time code stops the command from running twice.

| Route | Path | Still works when |
|---|---|---|
| 1 | Internet → PC | The board is offline (the PC must be on) |
| 2 | Internet → board → Ethernet cable → PC | The PC is off |
| 3 | Wi-Fi → board → Ethernet cable → PC | The internet is down |
| 4 | Internet → board → Wi-Fi → PC | The Ethernet cable is out |

## Results from real use

| Action | Confirmed time |
|---|---|
| Wake from shutdown, over the cable | 27 s to Windows ready |
| Wake from hibernate, over Wi-Fi | 17 s to Windows ready |
| Shutdown | 13 to 15 s to power off |
| Hibernate | 4 s to power off |

The [field log](docs/FIELD-LOG.md) has every confirmed command, and the attempts that got no reply.

## Security

The internet path uses a public message service, so the design assumes that others can see the messages.

- **Signed:** every command and reply carries an HMAC-SHA256 signature. Without the key, a command is ignored.
- **Fresh:** each command has a time and a one-time code, so a receiver can reject a recorded message that is sent again.
- **Nothing exposed:** the board reaches the internet through outgoing connections only, so no router port is opened.
- **No secrets here:** keys and addresses live in `config.json`, which git ignores.

Commands are signed, not encrypted: someone who knew the topic name could read that a wake was sent, but could not send one. See the [protocol](docs/PROTOCOL.md).

## Hardware

![Cutaway render: both boards, the wiring and the orange lock inside the box](docs/images/inside.png)

*Cutaway with the front wall removed. The ESP32 is on the left, the Ethernet module on the right, and the orange lock holds both.*

- ESP32-WROOM-32 development board, 30 pins
- W5500 Lite Ethernet module, connected over SPI
- Seven jumper wires, one USB cable, one Ethernet cable
- Four M3 screws and a 3D-printed box, 110 × 41 × 51 mm

Parts, connections and PC settings are in [hardware/](hardware/README.md).

### Enclosure

| Cover lifted | USB side |
|---|---|
| ![Render of the box with its cover lifted](docs/images/exploded.png) | ![Render of the USB side of the box](docs/images/usb-side.png) |

The box is designed for this build. It holds both boards without glue, needs no supports to print, and keeps the USB, LAN, BOOT and EN access open. The [STL files, print settings and assembly steps](hardware/enclosure/README.md) are ready to use.

*The box pictures are renders of the real STL files with simplified boards and illustrative wire positions. Photos will replace them after printing.*

## Try it without hardware

The repository includes a simulator that acts as the board, the PC and the message service. You need Python 3.9 or newer, and nothing else.

```
git clone https://github.com/voldemort9999/WoL-Relay.git
cd WoL-Relay
python simulator/simulator.py
```

It prints the command to run in a second terminal. From there you can wake a pretend PC, check its status and shut it down.

Run the tests with:

```
python -m unittest discover tests
```

They run the real client against the simulator, and cover the wake and power-off cycles, each board route, forged commands and replayed commands.

## Use it with a real board

1. Copy `client/config.example.json` to `client/config.json`.
2. Fill in your key, topics, board address and PC address.
3. Run the client:

```
python client/pc_control.py                       # menu
python client/pc_control.py status                # one command
python client/pc_control.py wake --route cable
python client/pc_control.py shutdown --yes
```

`shutdown`, `restart`, `hibernate` and `sleep` close all apps by force, so save your work first.

## Repository

| Folder | Contents |
|---|---|
| [`client/`](client/) | The control program for the laptop |
| [`simulator/`](simulator/) | Pretend board and PC for testing |
| [`tests/`](tests/) | End-to-end and security tests |
| [`hardware/`](hardware/README.md) | Parts, connections and the 3D-printable enclosure |
| [`docs/`](docs/) | [Protocol](docs/PROTOCOL.md) and [field log](docs/FIELD-LOG.md) |
| [`firmware/`](firmware/README.md), [`pc-agent/`](pc-agent/README.md) | What each one does. Source to be added once its keys are removed |

## Progress

- [x] Relay working with a real PC, over internet, Wi-Fi and Ethernet
- [x] Signed protocol, client, simulator and tests
- [x] Enclosure designed and ready to print
- [ ] Enclosure printed and assembled
- [ ] Photos and video of the finished unit
- [ ] Firmware and Windows agent source published

### Where it started

![First prototype: a small ESP32-C3 board wired to the W5500 module](docs/images/early-prototype.jpg)

The first prototype used a tiny ESP32-C3 board, shown here with the same Ethernet module. The current version uses the larger ESP32-WROOM-32 board.

## Project support

This is a student project. The next step is printing the enclosure. The build will be documented here with photos and video, and the team that prints it will be credited in this section.
