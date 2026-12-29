# Enclosure V3.2

![All six parts on one plate](../../docs/images/print-plate.png)

A two-part box, 110 × 41 × 51 mm when closed. Both boards sit upside down, so the pins and jumper wires face up. One screwed lock holds both boards.

## Files

| File | Contents |
|---|---|
| [`one-plate.stl`](one-plate.stl) | **Recommended.** All six parts, arranged for printing |
| [`separate-parts/`](separate-parts/) | The same six parts as single files |

Print one or the other, not both.

## Print settings

| Setting | Value |
|---|---|
| Printer used for the profile | Bambu Lab P2S, 0.4 mm nozzle, textured PEI plate |
| Material | PETG, about 97 g |
| Layer height | 0.20 mm |
| Walls | 4 |
| Top and bottom layers | 5 and 5 |
| Infill | 30 % gyroid |
| Supports | Off |
| Brim | Outer only, 4 mm |
| Elephant foot compensation | 0.15 mm |
| Scale and orientation | 100 %, millimetres, auto-orient off |

The box has 8 thin upright tabs inside. They are part of the design, so leave them in.

## Why there are four locks

Boards from different makers vary slightly in size. The four locks look alike but have different clearances, and **only one is used**. `E` is the ESP32 side and `L` is the LAN side. A higher number is looser.

| Start with **E2 L2**, then | Use |
|---|---|
| It fits, but the ESP32 moves | E1 L2 |
| It catches on the Ethernet side | E2 L3 |
| It catches on the ESP32 side | E3 L3 |

## Assembly

1. Unplug all cables. Put the ESP32 in with its chip down and pins up. Hold it 2.6 mm back from the wall, press it straight down, then slide it forward.
2. Put the Ethernet module in with its jack down and pins up. Hold it 3.6 mm back from the wall, press down, then slide it out towards the opening.
3. Fit the lock with its two legs towards the ESP32. It must sit flat by hand. Do not pull it down with the screws.
4. Tighten the two pan head screws in turns. Check that USB, LAN, BOOT and EN are all reachable.
5. Lay the loose wires over the ESP32. Hook the cover in on the USB side, close it, and fit the two countersunk screws.
