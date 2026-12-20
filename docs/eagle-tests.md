# Ten EAGLE placement tests

[Watch all ten full-board runs and compare Fusion results](anneal-boards.md).

Run `python scripts/fetch_eagle.py --smoke` from the project root to
download the boards and exercise the [annealer](annealing.md). Omit `--smoke`
to fetch and validate only. The [manifest](../examples/eagle-boards.json)
pins commits and SHA-256 digests. Local copies stay under `output/eagle-tests/`.
Each upstream project retains its own license.

Every input has layer 20 dimension wires and embedded packages. The checker
resolves every contact to a footprint pad and counts duplicate references
once. Footprints below exclude artwork without pads. Nets connect at least
two distinct pads. The links open the exact GitHub revisions.

| Design | Local file | Footprints | Nets | Original mm | Trial mm |
| --- | --- | ---: | ---: | ---: | ---: |
| [Adafruit PCA9685 rev C](https://github.com/adafruit/Adafruit-16-Channel-PWM-Servo-Driver-PCB/blob/32578c83a5ba2946249b80b1aa1fb18ae4e61e7d/Adafruit%20PCA9685%20rev%20C.brd) | `pca9685.brd` | 38 | 46 | 720.38 | 715.60 |
| [Adafruit METRO 328 CP2104](https://github.com/adafruit/Adafruit-METRO-328-PCB/blob/1d635d70533c446c925ec77240370cfee4fba7ad/Metro%20THM%2BLDO%20Rev%20C%20-%20CP2104.brd) | `metro328.brd` | 60 | 53 | 1222.55 | 1217.49 |
| [Adafruit BNO055 STEMMA QT](https://github.com/adafruit/Adafruit-BNO055-Breakout-PCB/blob/64c5a387aa807edb01eff440d1cd07ce4b608642/Adafruit%20BNO055%20STEMMA%20QT.brd) | `bno055.brd` | 26 | 17 | 180.79 | 182.41 |
| [Adafruit Feather RP2040 rev B](https://github.com/adafruit/Adafruit-Feather-RP2040-PCB/blob/ea88166891ee0a1697a3899a5d55ab3722a2f125/Adafruit%20Feather%20RP2040%20rev%20B.brd) | `feather-rp2040.brd` | 55 | 53 | 582.27 | 583.07 |
| [Adafruit PowerBoost 500C](https://github.com/adafruit/Adafruit-PowerBoost-500-Charger-PCB/blob/68258d7d14932951b72911ef3be3c1138dce2d6c/Adafruit%20PowerBoost%20500C.brd) | `powerboost.brd` | 37 | 18 | 137.50 | 144.23 |
| [Adafruit Motor Shield v2.3](https://github.com/adafruit/Adafruit-Motor-Shield-V2-PCB/blob/ff0173e93d24c1c93d48a2427d4642259dd8ec45/Adafruit%20Motor%20Shield%20v2.3.brd) | `motor-shield.brd` | 50 | 61 | 829.60 | 886.54 |
| [Adafruit MAX31865](https://github.com/adafruit/Adafruit-MAX31865-PCB/blob/456676008584923c0892454c5a9b0b33346f05f2/Adafruit%20MAX31865.brd) | `max31865.brd` | 25 | 19 | 134.35 | 130.95 |
| [SparkFun Qwiic Joystick](https://github.com/sparkfun/Qwiic_Joystick/blob/872ce30c7db70375220e67d78398a19f7c60b9ab/Hardware/Qwiic%20Joystick_Eagle/Qwiic%20Joystick.brd) | `joystick.brd` | 17 | 11 | 250.70 | 232.64 |
| [SparkFun Qwiic OpenLog](https://github.com/sparkfun/Qwiic_OpenLog/blob/f3f6a3ec3f70fe4c14612b38fac360f26ee79a4c/Hardware/Qwiic-OpenLog.brd) | `openlog.brd` | 25 | 20 | 219.82 | 226.22 |
| [SparkFun GPS-RTK2 ZED-F9P](https://github.com/sparkfun/Qwiic_GPS-RTK2/blob/898a676f3136b68118331e3683299951df3e7133/Hardware/Qwiic%20GPS-RTK2%20-%20ublox%20ZED-F9P.brd) | `gps-rtk2.brd` | 62 | 52 | 658.90 | 637.95 |

Each trial moves the first four unlocked, two-pad top-side resistors or
capacitors in XML order. Other footprints stay fixed. The test runs 3,000
proposals with seed 123, a 0.05 mm grid, 0.12 mm clearance, 0.35 mm margin
and no displacement cap. Results measure modeled airwire length.
All ten produced checked placements. Five shortened the estimate.

An initial 5 mm movement limit left the RP2040, PowerBoost, Motor Shield and
OpenLog runs without a legal result under these approximations. Both sides
share a rectangular placement model based on pad envelopes and outline wire
endpoints. Cutouts, rounded corners, full package geometry and existing copper
are outside this test. The trial operates in memory and leaves routed sources
unchanged. This four-passive smoke test skips Fusion. The full-board study above includes DRC.
