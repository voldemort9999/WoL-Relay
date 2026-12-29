# Hardware

## Parts

| Part | Notes |
|---|---|
| ESP32-WROOM-32 development board, 30 pins | Main controller, Wi-Fi |
| W5500 Lite Ethernet module | Wired link to the PC, over SPI |
| 7 female-to-female jumper wires | See below |
| USB cable and 5 V supply | Must stay powered while the PC is off |
| Ethernet cable | Board to PC |
| 3D-printed enclosure | Files in [enclosure/](enclosure/) |
| 2 × M3 × 12 mm pan head screws | Hold the lock |
| 2 × M3 × 12 mm countersunk screws | Hold the cover |

## Connections

| W5500 Lite | ESP32 | Purpose |
|---|---|---|
| 3V3 | 3V3 | Power. Not 5 V |
| GND | GND | Ground |
| SCLK | SPI clock | |
| MOSI | SPI data out | |
| MISO | SPI data in | |
| CS | Any free output | Chip select |
| RST | Any free output | Lets the ESP32 restart the module |

The GPIO numbers are set in the firmware and will be listed here when it is published.

## PC settings

- Turn on Wake-on-LAN in the BIOS/UEFI. It is often called *Wake on LAN* or *Power On By PCI-E*.
- Turn off *ErP* or *Deep Sleep*, which cuts power to the network port.
- In Windows, allow the network adapter to wake the PC with a magic packet.
- Turn off Fast Startup if waking from a full shutdown does not work.
