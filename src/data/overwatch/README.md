# Overwatch damage data

`heroes.json` is generated. Do not edit it by hand; put corrections in the tables at the top of
`scripts/overwatch/build.py` so they survive a rebuild.

Source: the Overwatch Fandom wiki (overwatch.fandom.com) through its MediaWiki API. Each hero page has
"ability boxes" (`Ability_details` templates) with damage, falloff, fire rate, ammo, reload and cast time.

## Rebuilding

```
python3 scripts/overwatch/fetch.py     # caches hero pages to /tmp/overwatch-cache (set OW_CACHE to change)
python3 scripts/overwatch/extract.py   # one row per ability box -> components_raw.json in the cache
python3 scripts/overwatch/build.py     # writes src/data/overwatch/heroes.json and lists the gaps
```

## Shape

```
{ id, name, role, slots: [Cell], ultimate: {label, value, text, detail} | null,
  maxDps: {value, label, note, withPerk?} | null,
  abilities: [{label, text, detail}] | null,
  heals: {slots: [{label, text, detail, value, perk?}], ultimate: {label, text, detail} | null, max: {value, label, detail} | null} | null }
Cell = { label, dps, dpsReload, enhanced: [{label, dps}], estimated, hit, perk? }
```

- `slots` are in column order: primary fire, secondary fire, then other forms, melee, burn damage and perks. At most 4.
- `dps` is damage per second while firing. `enhanced` is the same weapon against a boosted target (burning, infused).
- `estimated: true` means the number is ours (per-hit damage x fire rate, or copied from the hip-fire entry), not the wiki's.
- `dps: null` means the wiki gives no usable rate. `hit` holds the per-hit damage text and the page shows that instead; `detail` (optional) is the breakdown shown on hover.
- `maxDps` is the best sustained weapon DPS of the base kit. It leaves out ultimates, cooldown abilities, perks
  (`withPerk` records the perk figure) and energy-limited weapons (`NOT_IN_MAX`).
- `ultimate.value` is the largest single number in the ultimate's damage text, `/s` when that number is per second.
  It is a rough sort key: some ultimates list per-pellet or per-tick values.

## Known gaps

- Domina has no DPS: the wiki gives no fire rate for Photon Magnum.
- Roadhog's Trash Compactor and Freja's Take Aim show per-hit damage only.
- Max DPS counts the wiki's DPS text for weapons the script could not compute (marked `wiki text only` in the CSV review column).
- Anran's Fan the Flames shows 140 when burning: 120 from the shots plus 20 burn damage, which cannot be separated.

## Healing (Support heroes only)

- `heals.slots` are the heals, weapons first. `value` is the healing per second when the wiki gives a rate (null for burst heals).
  A weapon's `heal` line saying "N per second" wins over the separate `hps` field (Mercy: 55, not 60). With neither, per-hit
  healing x fire rate is used (Jetpack Cat: 24 per volley x 4.48 volleys/s = 107.52).
- `heals.max` is Max healing per second: the per-second heals added together, minus `HPS_EXCLUDE` in `build.py`, with no
  ultimates and no perks. `HPS_MULTIPLIER` applies Ana's +50% from Biotic Grenade. `HPS_REPLACES` stops Amp It Up stacking on Crossfade.
- Burst heals (Flash Heal, Suzu, Repair Pack ...) are shown but never added.

## Damaging abilities

- `abilities` lists cooldown abilities that deal damage (up to 4). The page shows them in the same row as the weapons, after them, in orange. `text` is the wiki's stated total when it gives one,
  otherwise the biggest single hit (per-second lines show as `N/s`); `detail` has every part. They never count toward Max DPS.
- `ABILITY_TEXT` in `build.py` holds hand-written combined figures (Domina's Sonic Repulsors and Crystal Charge).
- This is a first draft: abilities with several unrelated parts (Reaper's Dire Triggers, Doomfist's Rocket Punch) show one figure.

## Sombra and Mauga (numbers not from the wiki)

Sombra's Season 5 rework is not on the wiki, so her Hotfix and Cyberspace are written by hand in `build.py` from Blizzard's patch
notes (Oct 6, Oct 13 and Nov 2026). The wiki's Virus entry is skipped. Mauga's burn is 20 per second per the November 2026
patch notes; the wiki's own prose still says 15.
