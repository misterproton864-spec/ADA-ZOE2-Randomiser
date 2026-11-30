# Local.26 Test 1 gameplay checks

- The reported Nephtis 1 encounter loaded in the slot 06 retest. Defeat and
  the next-area transition remain unverified. The Nephtis clone arena guard
  passed offline checks and is awaiting gameplay verification.
- Boss HP and HUD calculations passed offline checks. Live behaviour for
  damage, healing, phases, and side modes remains unverified.
- The intermittent charged energy ball issue remains open. It did not recur
  on the slot 06 baseline pass.

# Local.25 Test 2 gameplay checks

- Playable Jehuty's body was reported missing after leaving the Jehuty Ver.2
  encounter. The screenshot showed pieces and effects still visible. The cause
  and repeatability are open.
- Jehuty has intermittently failed to reach full charge in crowded fights.
  This needs a gameplay reproduction and verification.
- The stronger CPU Jehuty ranged attack selection passed offline tests. Its
  combat behaviour still needs live testing. Increased Homing Laser frequency
  and CPU Zero Shift for Ver.2, Damaged and Naked Jehuty remain future changes.
- Aumaan's panel travel and collision, imported boss boundaries, HUD scaling,
  train enemies and audio coverage still need broader gameplay checks.

Targeted runs on one seed cleared the moving-wall passage, Vic Viper in Inhert's
arena, Jehuty Ver.2, Inhert on the BAHRAM ship and the full Viola AI rescue in
Boss Sequence. This is an experimental prerelease, with broader playtesting
still pending.
