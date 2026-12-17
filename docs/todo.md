# To do

Open work on the `holla` library. Tick an item when it's done, and say which library version has it.

## Symbols

- [ ] **Short pins on every part we change.** Open the symbol and set the pin length to *short*, for the parts below and for every part changed from now on.
  Changing the length moves the point where a wire connects, so a schematic that uses the part needs its wires checked after a library update.
  - **SOIC-8:** `SO08`, `AMP-OPAMP-DUAL`, `OPAMP`, `AMP-LT1167`, `IC-AMP-LM486X`, `ADC-INA219`, `DCDC-ADM660`, `IC-DRIVER-RS485`, `MEMORY-EEPROM`, `MEMORY-SERIALFLASH`,
    `POWER-MIC2026`, `RTC-DS1337S`, `RTC-MCP7940N`, `SENSOR-CURRENT-CSA-1V`, `SENSOR-TC-MAX31855`, `SENSOR-TEMP-LM75`, `VREG-MIC4681`
  - **SOIC-16:** `SO16`, `ADC-MCP3304`, `IC-DRIVER-MAX3232`, `IO-HC4051`, `IO-TPL7407L`
  - **SSOP-28:** `CODEC-PCM2900`, `IC-DRIVER-FT232R`, `IO-MCP23017`
  - **TSSOP-28:** `IO-PCA9685`, `IO-SC16IS752`
  - **MSOP-8:** `AMP-INA225`, `RTC-DS1339A`, `SENSOR-TEMP-TMP75`
  - **MSOP-10:** `ADC-ADS1015`
  - **SOIC-14:** `SO14`, `COMM-MAX13433E`
  - **TSSOP-8:** `MEMORY-SERIALFLASH`, listed under SOIC-8 (same symbol)
  - **Diodes and LEDs:** every device in the tables of [library-migration.md](library-migration.md)

## Packages

- [ ] **Update the description field** of the packages changed on 2026-12-16. The eight `IC-` footprints got new descriptions when they were drawn; check the rest.
  - `R-0201` to `R-2512`, `C-0201` to `C-1210`, `FUSE-1206`
  - `D-0603`, `D-1005`, `D-DO-15`, `D-DO-35`, `D-DO-41`, `D-LL-34`, `D-SMA-DO214AC`, `D-SMB-DO214AA`, `D-SMC-DO214AB`, `D-SMINI2`, `D-SMP-DO220AA`, `D-SOD-123`, `D-SOD-323`,
    `D-SOD-523`, `D-VMN2`
  - `LED-0603-CHIP`, `LED-0805-CHIP`, `LED-3MM-THRU`
  - `IC-SOIC-8`, `IC-SOIC-16`, `IC-SSOP-28`, `IC-TSSOP-28`, `IC-MSOP-8`, `IC-MSOP-10`, `IC-SOIC-14`, `IC-TSSOP-8`
