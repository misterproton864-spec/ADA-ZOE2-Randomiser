## 6.4.15-local.26-test.1

- Import each CPU Jehuty form's health-dependent effects. Damaged Jehuty
  required a missing effect when loaded into Vascilia Nephtis 1.
- Guard the Nephtis dialogue counter when a replacement occupies the arena.
- Synchronise the boss HUD with current and scaled maximum combat HP, including
  healing and zero HP. Add 1.5x boss HP alongside 1x, 2x, and 3x.
- Slot 06 loaded Nephtis 1 on the guarded test build. Defeat, progression, and
  HUD behaviour during live combat still need verification.

## 6.4.15-local.25-test.2

- Preserve the moving-wall passage's native enemy counts while shuffling types.
- Add four CPU Jehuty forms and hidden NG+ Aumaan Anubis to the boss pool.
- Add strict no-repeat assignment by boss form and increase CPU Jehuty's
  eligible ranged attack selection.
- Include the native Naked Jehuty motion dependency in imported Jehuty fights.
- Update boss arena logic, health-scaling coverage, dialogue metadata and combat
  captures.
- Update the installer journal and verify apply and restore on an isolated copy.

# Local.24 test candidate

- Repair unsafe gameplay/cinematic speech assignments and Vector Cannon cue lengths.
- Include twelve omitted, explicitly identified English ADA scene recordings in Chaos.
- Extend original-file verification and recovery for those twelve files.
- Add read-only Inhert combat/body/transform observations; collision bug remains open.
- Preserve the fixed-seed Story and side-mode archive and mappings.

Seven focused audio/catalogue tests and isolated twelve-file recovery/rollback
checks pass. Real seed generation, preflight and startup/package checks are
recorded in build-verification.json. In-game voice playback remains unverified.

## Local.23 changes carried forward

local.23 experimental candidates

- Ardjet/Viola host: remove an inappropriate ordinary-donor rescue observer and
  extra rescue transition effect while retaining native host progression.
- Foreign Inhert: phase-1 script and zero-HP defeat gate; native phases retained.
- Foreign Aumaan: cancel pending heal/panel transitions and block related states.
- Foreign Vic Viper: initialise once, preserve native range/movement/attacks;
  remove repeated forced-mode resets and helper recovery snap.
- Compact seed storage, compatible music variation, ADA modes and optional
  experimental regular-enemy density work are carried forward.

Read START HERE.txt for limitations and test priorities. No live game validation.

18 November: corrected two cached-original ADA fingerprints and refreshed
full-decode audibility metadata for clean Steam installations.

## Earlier history

# ADA Local.22 â€” development changelog

- Boss health display: keep display values within the signed 16-bit range while preserving the combat HP multiplier. If combat HP falls and the display current stays unchanged for two monitor polls, update the display to the combat fraction. Native display changes take priority. Log shuffled bosses' combat and display HP when combat HP changes.
- Bug-report export: use the actual Local.22 version and include side-mode verification, attachment and health-target diagnostics where available.
- Keep the Local.21 boss, enemy, mode, audio, Inhert and clone-pair code unchanged. Vic Viper v7 remains in place because the latest Valley playtest still reports stationary AI and its cause has not been isolated.

The health display change passed private-memory tests. A full regression seed build verifies script/resource and progression contracts. Neither result proves the HUD appears correctly in gameplay. The latest user playtest confirmed health visibly decreased for Inhert in Compressed Space with Jehuty Ver. 2; other bosses still need observation.
