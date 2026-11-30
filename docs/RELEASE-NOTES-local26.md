# ADA Local.26 Test 1

Experimental Windows prerelease for the Steam version of **ZONE OF THE ENDERS The 2nd Runner MARS**.

## Changes

- **Vascilia Nephtis 1.** Imported the health-dependent effects for all four CPU Jehuty forms. The Local.25 crash on seed `zoe2-d68f87781d2d2b93` occurred when Damaged Jehuty requested an effect missing from the arena.
- **Nephtis clone arena.** Guarded a dialogue counter that tried to read the native Nephtis actor after she had been replaced.
- **Boss HP bars.** The bar now tracks current HP against the scaled maximum. Boss HP settings include 1×, 1.5×, 2× and 3×.

## Verification and known issues

Slot 06 loaded into Nephtis 1 on the guarded build. Boss defeat, the next-area transition and live HP bar behaviour remain to be verified. The guarded build passed offline validation and isolated Apply, attachment preflight and Restore checks. The intermittent charged energy ball issue remains open.

## Installation

1. Download and extract the entire ZIP. Keep the launcher, `app` and `runtime` together.
2. Run `ADA Randomiser.exe`, select your Steam installation and build a fresh seed.
3. Close ZOE2 before applying the seed. Reopen the game through Steam and attach ADA at the main menu before loading a save.

Each player supplies their own game installation. See `SHA256SUMS.txt` for the ZIP checksum.
