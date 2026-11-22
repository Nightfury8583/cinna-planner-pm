"""Step 3: turn components_raw.json into src/data/overwatch/heroes.json for the Overwatch page.

One entry per hero:
  slots     up to MAX_SLOTS damage cells, in column order (primary fire, secondary fire, then other forms / burn / perks)
  ultimate  one cell (or null)
  maxDps    best sustained DPS from the base kit (no ultimate, no perks, no cooldown abilities)

Corrections go in the tables below, not in the JSON, so they survive a rebuild.
Run:  python3 scripts/overwatch/fetch.py && python3 scripts/overwatch/extract.py && python3 scripts/overwatch/build.py
"""
import json
import os
import re
import sys
import unicodedata

CACHE = os.environ.get("OW_CACHE", "/tmp/overwatch-cache")
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "src", "data", "overwatch", "heroes.json")
MAX_SLOTS = 4
ROLE_ORDER = {"Tank": 0, "Damage": 1, "Support": 2}
NUM = r"\d+(?:\.\d+)?"

# ------------------------------------------------------------------------------ corrections
RENAME_HERO = {"Cassidy": "McCree"}
RENAME_COMPONENT = {("Anran", "Ignition"): "Burning"}
# Rows to ignore completely: (hero, component)
SKIP = {("Doomfist", "Hand Cannon (old)"), ("Doomfist", "Meteor Strike (old)"),
        ("Sombra", "Virus"),  # replaced by Cyberspace in Season 5; the wiki still lists the old kit
        ("D.Mon", "Fusion Repeater")}  # the mech's powered-up gun; the page shows D.Mon's single Portable Fusion Repeater
# Weapons that show in a column but are not sustained DPS, so they do not count toward Max DPS.
NOT_IN_MAX = {("Sojourn", "Charged Shot"), ("McCree", "Fan the Hammer"),
              ("D.Mon", "Portable Fusion Repeater")}  # her Max DPS is the primary weapon, the Plasma Saber
# Weapons whose boosted (enhanced) DPS is shown in the cell but left out of Max DPS.
ENHANCED_NOT_IN_MAX = {("Doctrine", "Eternal Scepter")}  # infused shots need a condition, so Max DPS uses the base shots
# Ultimates that deal no damage (buffs, utility): shown blank.
NO_DAMAGE_ULT = {"Supercharger", "Valkyrie", "EMP"}
# Weapon rows to copy from another row of the same hero when the wiki has no figures for them.
COPY_FROM = {("Emre", "Synthetic Burst Rifle (ADS)"): "Synthetic Burst Rifle"}
# Weapon rows whose DPS cannot be computed: shown as per-hit damage only. (hero, component) -> text
PER_HIT_ONLY = {
    ("Roadhog", "Trash Compactor"): ("85-210 /hit", "direct hit 85 (min charge) to 210 (max charge); area of effect 75-23 at min charge, 200-60 at max charge"),
    ("Freja", "Take Aim"): ("115 /shot", "35 direct hit + 75 explosion at the centre (falls to 30 at range) = 110 from the listed parts; "
                                          "the wiki states 115 total, which is the figure shown"),
}
# Boosted DPS that replaces the computed one: (hero, component) -> (label, dps, note).
# Anran's burn damage cannot be separated from Fan the Flames, so its burning figure is the 120 from the shots plus 20 burn.
ENHANCED_OVERRIDE = {("Anran", "Fan the Flames"): ("burning", 140, "140 on a burning target: 120 from the shots + 20 burn damage, which cannot be separated")}
# DPS that replaces the computed one where the wiki is behind the patch notes: (hero, component) -> (dps, note)
DPS_OVERRIDE = {
    # wiki: "16 -> 45" per bullet at 3.25 shots/s. Sept 17, 2026 hotfix: 45 -> 36 per bullet.
    ("D.Mon", "Focused Fusion"): (117.0, "36 per bullet x 3.25 shots/s (Blizzard hotfix notes, Sept 17 2026; the wiki still says 45)"),
}
# Extra cells for a hero, appended after its automatic cells: hero -> [cell dict]
EXTRA_SLOTS = {}
# Whole-hero layout overrides (replace the automatic slots): hero -> {"slots": [...], "maxDps": {...}}
HERO_OVERRIDE = {
    "Mauga": {
        "slots": [
            {"label": "Incendiary Chaingun", "dps": 69.44, "enhanced": [], "hit": "4 /hit"},
            {"label": "Volatile Chaingun", "dps": 69.44, "enhanced": [], "hit": "4 /hit"},
            {"label": "Both guns", "dps": 138.88, "enhanced": [{"label": "burning", "dps": 208.32}],
             "hit": "wiki: 138.88, 208.32 on a burning target"},
            {"label": "Burn damage", "dps": 20, "enhanced": [], "hit": "20 per second (raised from 15 in the November 2026 patch)"},
        ],
        "maxDps": {"value": 228.32, "label": "Both guns on a burning target + burn",
                   "note": "208.32 from the wiki's both-guns figure + 20 burn (burn raised from 15 to 20 in the November 2026 patch; the wiki's 223.32 still uses 15)"},
    },
}

# Sombra's Season 5 rework is not on the wiki yet, so her new kit is written by hand from Blizzard's patch notes:
# October 6, 2026 (the rework), October 13 (Cyberspace explosion 40 -> 20, cooldown 12 -> 13), November (Hotfix 12 -> 10 s, Weaken 50% -> 40%).
SOMBRA_SRC = "Blizzard patch notes, Oct 6 / Oct 13 / Nov 2026"
HEALS_OVERRIDE = {
    "Sombra": {
        "slots": [
            {"label": "Hotfix", "text": "65 + 25/s", "value": 25.0,
             "detail": f"65 instant + 25 per second on one ally, until 175 total healing or 10 seconds. 17 m range, 2 charges, 8 s cooldown ({SOMBRA_SRC})"},
            {"label": "Cyberspace", "text": "40 + 30/s", "value": 30.0,
             "detail": f"40 instant healing, then 30 per second to allies in a 5 m zone for 3 s. 13 s cooldown ({SOMBRA_SRC})"},
        ],
    },
}
# Damaging abilities written by hand: hero -> [cell]. Replaces whatever the wiki lists for that hero.
ABILITIES_OVERRIDE = {
    "Sombra": [
        {"label": "Cyberspace (13s cd)", "text": "20 + 25/s",
         "detail": f"20 explosion damage, then 25 per second to enemies in the zone for 3 s; enemies are Weakened (-40% damage and healing dealt) ({SOMBRA_SRC})"},
    ],
}
# Combined figures for abilities whose parts add up: (hero, component) -> (text, detail)
ABILITY_TEXT = {
    ("Domina", "Sonic Repulsors"): ("80", "40 base + 40 when the target hits a wall = 80"),
    ("Domina", "Crystal Charge"): ("150", "50 over time + 100 explosion at the centre (falls to 50 at range) = 150"),
}

# ------------------------------------------------------------------------------ helpers
def akey(name):
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", akey(name)).strip("-")


def first_num(text):
    m = re.search(NUM, text or "")
    return float(m.group()) if m else None


def rate_of(text):
    t = text or ""
    m = re.search(r"(" + NUM + r")\s*[a-z]*\s*(?:/|per)\s*s(?:ec|econds?)?\b", t)
    if m:
        return float(m.group(1))
    m = re.search(r"1\s*[a-z]*\s*(?:every|per)\s*(" + NUM + r")\s*s", t)
    return 1 / float(m.group(1)) if m else None


def num_out(value):
    return None if value in (None, "") else round(float(value), 2)


def split_lines(damage):
    return [x.strip(" *") for x in (damage or "").split(" ; ") if x.strip(" *")]


def enhanced_lines(damage):
    """(base_hit, [(label, hit)]) when the damage text labels a base value and an enhanced one."""
    base, enh = None, []
    for line in split_lines(damage):
        m = re.match(r"^(" + NUM + r")\s*(?:-\s*" + NUM + r")?\s*\(([^)]*)\)", line)
        if not m:
            continue
        val, label = float(m.group(1)), m.group(2).lower()
        if "base" in label:
            base = val
        elif any(w in label for w in ("burning", "infused")):
            enh.append((label.split(",")[0].strip(), val))
    return (base, enh) if base and enh else (None, [])


def hit_text(damage, base, enh):
    if base and enh:
        return f"{base:g} " + " ".join(f"({v:g} {l})" for l, v in enh) + " /hit"
    lines = split_lines(damage)
    return (lines[0] if lines else "")[:60]


def weapon_priority(row):
    t = row["type"].lower()
    if "secondary" in t or "ads" in t:
        return 1
    if "primary" in t or "hip" in t or t == "weapon":
        return 0
    return 2  # alternate forms (mech, recon, assault, nemesis ...)


# ------------------------------------------------------------------------------ cells
def weapon_cell(row, rows_by_name):
    hero, name = row["hero"], row["component"]
    cell = {"label": RENAME_COMPONENT.get((hero, name), name), "dps": num_out(row["dps_firing"]),
            "dpsReload": num_out(row["dps_with_reload"]), "enhanced": [], "estimated": False,
            "hit": hit_text(row["damage"], None, []), "review": row["review"],
            # every damage line on hover when the weapon has several parts (Domina: 60 over time + 60 hitscan shot)
            "detail": " | ".join(split_lines(row["damage"])) if len(split_lines(row["damage"])) > 1 else ""}
    base, enh = enhanced_lines(row["damage"])
    rate = rate_of(row["fire_rate"])
    if cell["dps"] is None and (hero, name) in COPY_FROM:
        src = rows_by_name.get((hero, COPY_FROM[(hero, name)]))
        if src and src["dps_firing"] != "":
            cell.update(dps=num_out(src["dps_firing"]), dpsReload=num_out(src["dps_with_reload"]),
                        estimated=True, hit=f"same as {COPY_FROM[(hero, name)]}")
    if cell["dps"] is None and rate:
        hit = base or first_num((split_lines(row["damage"]) or [""])[0])
        if hit and not any(w in row["damage"].lower() for w in ("charge", "per second")):
            cell["dps"] = round(hit * rate, 2)
            cell["estimated"] = True
    if cell["dps"] is None and (hero, name) in PER_HIT_ONLY:
        cell["hit"], cell["detail"] = PER_HIT_ONLY[(hero, name)]
    if cell["dps"] is None and hero == "Sojourn" and name == "Charged Shot":
        # Full charge, one shot per 0.64 s recovery. Energy-limited, so not in Max DPS.
        cell.update(dps=round(120 / 0.64, 2), estimated=True, hit="120 at full energy, 0.64 s recovery (energy-limited)")
    if cell["dps"] is not None and base and enh and rate:
        ratio = cell["dps"] / base if row["dps_firing"] != "" else rate
        cell["enhanced"] = [{"label": l, "dps": round(v * ratio, 2)} for l, v in enh]
        cell["hit"] = hit_text(row["damage"], base, enh)
    if (hero, name) in DPS_OVERRIDE:
        cell["dps"], note = DPS_OVERRIDE[(hero, name)]
        cell["dpsReload"], cell["estimated"] = None, False
        cell["hit"], cell["detail"] = note, note
    if (hero, name) in ENHANCED_OVERRIDE:
        label, dps, note = ENHANCED_OVERRIDE[(hero, name)]
        cell["enhanced"] = [{"label": label, "dps": dps}]
        cell["detail"] = f'{cell["detail"] or cell["hit"]}; {note}'
        cell["hit"] = f'{cell["hit"]}; {note}'
    if cell["dps"] is None and not cell["hit"]:
        cell["hit"] = "no data"
    return cell


def ultimate_cell(rows):
    for row in rows:
        if row["kind"] != "ultimate" or (row["hero"], row["component"]) in SKIP:
            continue
        if any(n in row["component"] for n in NO_DAMAGE_ULT):
            continue
        lines = split_lines(row["damage"])
        # Prefer the wiki's own DPS figure when the ultimate has one (Whole Hog lists 7 per pellet but 768 per second).
        m = re.search(r"(" + NUM + r")\s*(?:per second|while)", row.get("wiki_dps", ""))
        if m:
            return {"label": row["component"], "value": float(m.group(1)), "text": f"{float(m.group(1)):g}/s",
                    "detail": row["wiki_dps"]}
        values = [(float(n), line) for line in lines for n in re.findall(NUM, line.split("(")[0])]
        if not values or "%" in (lines[0] if lines else ""):
            continue
        best, line = max(values, key=lambda v: v[0])
        per_sec = bool(re.search(r"per second|/s", line))
        return {"label": row["component"], "value": best,
                "text": f"{best:g}" + ("/s" if per_sec else ""), "detail": " | ".join(lines)}
    return None


# ------------------------------------------------------------------------------ abilities
def ability_cell(row):
    """One damaging ability: the wiki's stated total when it has one, otherwise its biggest single hit.
    Every part is in `detail` for the hover text. Returns None when there is no usable number."""
    key = (row["hero"], row["component"])
    cd = re.search(NUM, row.get("cooldown", "") or "")
    label = row["component"] + (f" ({float(cd.group()):g}s cd)" if cd else "")
    lines = split_lines(row["damage"])
    detail = " | ".join(lines)
    if key in ABILITY_TEXT:
        text, note = ABILITY_TEXT[key]
        return {"label": label, "text": text, "detail": f"{note} | {detail}"}
    if row.get("damage_total") not in ("", None):
        return {"label": label, "text": f'{float(row["damage_total"]):g}', "detail": f"{detail} (wiki total)"}
    keep = [l for l in lines if not re.search(r"self|%|^\+|^-", l)]
    # per-pellet / per-shot / follow-up lines only matter when there is no main line
    main = [l for l in keep if not re.search(r"per pellet|per shot|per projectile|subsequent|maximum", l)] or keep
    flat, rate = [], []
    for l in main:
        nums = [float(n) for n in re.findall(NUM, l.split("(")[0])]
        if not nums:
            continue
        if re.search(r"per second|/s", l):
            rate.append(nums[0])  # "60 per second, up to 250": the rate, not the cap
        else:
            flat.append(max(nums))  # "25 - 75" style ranges: the larger end
    if flat:
        text = f"{max(flat):g}" + (f" + {rate[0]:g}/s" if rate else "")
    elif rate:
        text = f"{rate[0]:g}/s"
    else:
        return None
    return {"label": label, "text": text, "detail": detail}


def ability_cells(rs):
    cells = []
    for r in rs:
        if r["kind"] == "ability" and r["damage"]:
            c = ability_cell(r)
            if c:
                cells.append(c)
    return cells


# ------------------------------------------------------------------------------ healing
# Heals that are never added into Max HPS (burst or conditional). Ultimates and perks are never added either.
HPS_EXCLUDE = {
    ("Kiriko", "Protection Suzu"), ("Ana", "Biotic Grenade"), ("Jetpack Cat", "Lifeline"),
    ("Juno", "Pulsar Torpedoes"), ("Mercy", "Flash Heal"),
    ("Lifeweaver", "Rejuvenating Dash"), ("Lifeweaver", "Life Grip"),  # the rest of Lifeweaver's kit is burst healing
}
# Multiplier applied to a hero's whole Max HPS: Ana's Biotic Grenade gives allies +50% healing received.
HPS_MULTIPLIER = {
    "Ana": (1.5, "Biotic Grenade: allies receive +50% healing"),
    "Wuyang": (1.5, "Guardian Wave: allies, and Wuyang, receive +50% healing"),
}
# Heals whose text and value are set by hand: (hero, component) -> (text, per-second value, note)
HEAL_OVERRIDE = {
    ("Wuyang", "Restorative Stream"): ("20/s (75 manual)", 75.0, "20 passive + 55 manual healing stack to 75 per second (wiki)"),
}
# Heals counted as one source, not two: the later one replaces the earlier one in the Max HPS sum.
HPS_REPLACES = {("Lúcio", "Amp It Up"): ("Lúcio", "Crossfade")}  # Amp It Up strengthens the Crossfade aura it is played over


def heal_info(row):
    """Headline healing for one box: {text, detail, value} or None. Only ally healing counts.
    value is the healing per second when the wiki gives a rate, otherwise None (burst heals)."""
    key = (row["hero"], row["component"])
    lines = split_lines(row.get("heal", ""))
    if key in HEAL_OVERRIDE:
        text, value, note = HEAL_OVERRIDE[key]
        return {"text": text, "detail": " | ".join(lines + [note]), "value": value}
    if not lines or not re.match(NUM, lines[0]):
        if row["kind"] in ("weapon", "perk") and row.get("hps") not in ("", None):
            pass  # a weapon (or weapon perk) that only lists hps: handled below
        else:
            return None  # "Revives ally", "+50% received" and similar are not numbers
    elif all("(self)" in l for l in lines):
        return None  # self-healing only
    ally = [l for l in lines if re.search(r"ally|allies", l)]
    ordered = ally + [l for l in lines if l not in ally and "(self)" not in l] if ally \
        else [l for l in lines if "(self)" not in l] or lines
    head = ordered[0] if ordered else ""
    rate = rate_of(row.get("fire_rate", ""))
    detail = " | ".join(lines)
    num = float(re.match(NUM, head).group()) if re.match(NUM, head) else None
    # 1. the wiki says "N per second" outright (Mercy's 55 wins over her 60 in the separate hps field)
    if num is not None and row["kind"] != "ultimate" and re.search(r"per second|/s", head):
        text, value = f"{num:g}/s", num
    # 2. a weapon with the wiki's own healing-per-second figure
    elif row["kind"] in ("weapon", "perk") and row.get("hps") not in ("", None):
        value = float(row["hps"])
        text = f"{value:g}/s"
        rng = re.match(r"^(" + NUM + r")\s*-\s*(" + NUM + r")", row.get("hps_text", ""))
        if rng:
            text, value = f"{float(rng.group(1)):g}-{float(rng.group(2)):g}/s", float(rng.group(2))
        detail = " | ".join(lines) or row.get("hps_text", "")
    # 3. a per-hit heal and a fire rate: heal x rate (Jetpack Cat 24 per volley x 4.48 volleys/s)
    elif num is not None and rate and row["kind"] in ("weapon", "ability"):
        value = round(num * rate, 2)
        text = f"{value:g}/s"
        for l in ordered[1:]:
            m = re.match(NUM, l)
            if m and "infused" in l:
                text += f" ({round(float(m.group()) * rate, 2):g} infused)"
        detail = f"{num:g} per hit x {rate:g}/s = {value:g}/s | " + detail
    else:
        if num is None:
            return None
        value, text = None, f"{num:g}"
        per = re.search(r"\(per ([^)]+)\)", head)
        if per:
            text += f" per {per.group(1).split(',')[0]}"
        else:
            over = re.search(r"over (" + NUM + r") seconds", head)
            if over:
                text += f" over {float(over.group(1)):g}s"
        for l in ordered[1:]:
            m = re.match(NUM, l)
            if not m:
                continue
            v = f"{float(m.group()):g}"
            if "low health" in l or "<50%" in l:
                text += f" ({v} low health)"
            elif "infused" in l:
                text += f" ({v} infused)"
            elif re.search(r"per second|/s", l):
                text += f" + {v}/s"
                value = float(v)  # a continuous part exists (Brigitte's Inspire)
            elif re.search(r"over (" + NUM + r") seconds", l):
                text += f" + {v} over {float(re.search(NUM, l.split('over')[1]).group()):g}s"
    return {"text": text, "detail": detail, "value": value}


def heal_cells(rs):
    """Supports only. Weapon heals first, then abilities; the ultimate heal is returned apart."""
    cells, ult, seen = [], None, set()
    # Perks count only when they change the weapon's healing rate (Juno's Faster Blaster), like the damage side.
    ordered = sorted([r for r in rs if r["kind"] in ("weapon", "ability", "passive", "ultimate")
                      or (r["kind"] == "perk" and r.get("hps") not in ("", None) and r["fire_rate"])],
                     key=lambda r: (r["kind"] not in ("weapon",), r["kind"] == "perk", weapon_priority(r) if r["kind"] == "weapon" else 0))
    for r in ordered:
        if not (r.get("heal") or r.get("hps")):
            continue
        info = heal_info(r)
        if not info or (info["text"] in seen and r["kind"] == "weapon"):
            continue
        cell = {"label": RENAME_COMPONENT.get((r["hero"], r["component"]), r["component"]), **info}
        if r["kind"] == "perk":
            cell["label"] += " (perk)"
            cell["perk"] = True
        if r["kind"] == "ultimate":
            cell.pop("value")
            ult = ult or cell
        else:
            cells.append(cell)
            seen.add(info["text"])
    return cells, ult


def max_hps(hero, cells):
    """Sum the sustained (per-second) heals that can overlap. Returns None when the hero has none."""
    parts = [c for c in cells if c.get("value") and not c.get("perk") and (hero, c["label"]) not in HPS_EXCLUDE]
    for (h, replacer), (_, replaced) in [(k, v) for k, v in HPS_REPLACES.items() if k[0] == hero]:
        if any(p["label"] == replacer for p in parts):
            parts = [p for p in parts if p["label"] != replaced]
    if not parts:
        return None
    total = sum(p["value"] for p in parts)
    notes = [f'{p["label"]} {p["value"]:g}' for p in parts]
    mult = HPS_MULTIPLIER.get(hero)
    if mult:
        total *= mult[0]
        notes.append(f"x{mult[0]:g} ({mult[1]})")
    detail = " + ".join(notes[: len(parts)]) + (f" {notes[-1]}" if mult else "") + f" = {round(total, 2):g}/s"
    return {"value": round(total, 2), "label": " + ".join(p["label"] for p in parts), "detail": detail}


# ------------------------------------------------------------------------------ main
def build():
    rows = json.load(open(os.path.join(CACHE, "components_raw.json")))
    # Reuse the typing rules from the CSV pipeline: weapon / perk / passive / ultimate / ability.
    for r in rows:
        t = r["type"]
        r["hero"] = RENAME_HERO.get(r["hero"], r["hero"])
        r["kind"] = ("weapon" if t.startswith("Weapon") else "perk" if "Perk" in t else
                     "ultimate" if "Ultimate" in t else "passive" if "Passive" in t else "ability")
    heroes = {}
    for r in rows:
        heroes.setdefault(r["hero"], {"role": r["role"], "rows": []})["rows"].append(r)
    out = []
    for name, info in heroes.items():
        rs = [r for r in info["rows"] if (name, r["component"]) not in SKIP]
        by_name = {(name, r["component"]): r for r in rs}
        weapons = [r for r in rs if r["kind"] == "weapon" and (r["damage"] or r["wiki_dps"])]
        # A second plain "Weapon" (melee such as Forge Hammer) goes after the secondary fire, not before it.
        prio = {}
        seen_primary = False
        for r in weapons:
            p = weapon_priority(r)
            if p == 0 and seen_primary:
                p = 2
            seen_primary = seen_primary or p == 0
            prio[id(r)] = p
        weapons.sort(key=lambda r: prio[id(r)])  # stable
        cells = [weapon_cell(r, by_name) for r in weapons]
        in_max = [c for r, c in zip(weapons, cells) if (name, r["component"]) not in NOT_IN_MAX]
        extras = []
        for r in rs:  # burn / passive damage over time
            if r["kind"] == "passive" and r["dps_firing"] != "":
                extras.append(weapon_cell(r, by_name))
        for r in rs:  # weapon-changing perks
            if r["kind"] == "perk" and r["dps_firing"] != "" and r["fire_rate"]:
                c = weapon_cell(r, by_name)
                c["perk"] = True
                c["label"] = f'{c["label"]} (perk)'
                extras.append(c)
        slots = cells + extras
        override = HERO_OVERRIDE.get(name, {})
        if "slots" in override:
            slots = override["slots"]
        slots = slots[:MAX_SLOTS]
        candidates = []
        for r, c in zip([w for w in weapons if (name, w["component"]) not in NOT_IN_MAX], in_max):
            candidates.append((c["dps"], c["label"]))
            if (name, r["component"]) in ENHANCED_NOT_IN_MAX:
                continue
            for e in c["enhanced"]:
                candidates.append((e["dps"], f'{c["label"]} ({e["label"]})'))
        candidates = [(v, l) for v, l in candidates if v is not None]
        best = max(candidates) if candidates else None
        max_dps = {"value": best[0], "label": best[1], "note": ""} if best else None
        if "maxDps" in override:
            max_dps = override["maxDps"]
        perk_best = max([c["dps"] for c in extras if c.get("perk") and c["dps"]] or [0])
        if max_dps and perk_best > max_dps["value"]:
            max_dps = {**max_dps, "withPerk": perk_best}
        review = sorted({c["review"] for c in cells if c.get("review")} - {""})
        for c in slots:
            c.pop("review", None)
        heals = None
        abilities = ABILITIES_OVERRIDE.get(name) or ability_cells(rs)
        if info["role"] == "Support":
            hc, hu = heal_cells(rs)
            if name in HEALS_OVERRIDE:
                hc, hu = HEALS_OVERRIDE[name]["slots"], None
            if hc or hu:
                heals = {"slots": hc[:MAX_SLOTS], "ultimate": hu, "dropped": max(0, len(hc) - MAX_SLOTS),
                         "max": max_hps(name, hc)}
        out.append({"id": slug(name), "name": name, "role": info["role"], "slots": slots, "abilities": abilities[:MAX_SLOTS] or None,
                    "abilitiesDropped": max(0, len(abilities) - MAX_SLOTS), "heals": heals,
                    "ultimate": ultimate_cell(rs), "maxDps": max_dps,
                    "dropped": max(0, len(cells) + len(extras) - MAX_SLOTS) if "slots" not in override else 0})
    out.sort(key=lambda h: (ROLE_ORDER[h["role"]], akey(h["name"])))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
    return out


if __name__ == "__main__":
    data = build()
    problems = []
    for h in data:
        if not h["maxDps"]:
            problems.append(f'{h["name"]}: no Max DPS')
        if h["dropped"]:
            problems.append(f'{h["name"]}: {h["dropped"]} cell(s) did not fit in {MAX_SLOTS} slots')
        if h["abilitiesDropped"]:
            problems.append(f'{h["name"]}: {h["abilitiesDropped"]} ability cell(s) did not fit in {MAX_SLOTS} slots')
        if h["heals"] and h["heals"]["dropped"]:
            problems.append(f'{h["name"]}: {h["heals"]["dropped"]} heal(s) did not fit in {MAX_SLOTS} slots')
        for c in h["slots"]:
            if c.get("dps") is None:
                problems.append(f'{h["name"]}: {c["label"]} has no DPS (shown as: {c.get("hit")})')
    print(f"{len(data)} heroes written")
    print("\n".join(problems) or "no problems")
