import re

import pytest
from poetk_craft_assist.item_text import CopiedItem, UnknownItemError, parse_item

from poetk import game_data

BOW = """\
Item Class: Bows
Rarity: Rare
Spirit Fletch
Chieftain Bow
--------
Physical Damage: 93-201 (augmented)
Critical Hit Chance: 5.00%
--------
Requires: Level 76, 163 Dex
--------
Item Level: 77
--------
{ Implicit Modifier }
Targets can be affected by +1 of your Poisons at the same time
--------
{ Prefix Modifier "Emperor's" (Tier: 2) — Damage, Physical, Attack }
73(65-74)% increased Physical Damage
+157(150-174) to Accuracy Rating
{ Crafted Prefix Modifier "Razor-sharp" (Tier: 3) — Damage, Physical, Attack }
Adds 16(16-24) to 37(28-42) Physical Damage
{ Desecrated Suffix Modifier "of Ease" (Tier: 4) — Attack, Speed }
10(8-10)% increased Attack Speed
{ Fractured Suffix Modifier "of Success" (Tier: 8) — Life }
Gain 5(4-6) Life per enemy killed
"""

WAYSTONE = """\
Item Class: Waystones
Rarity: Magic
Impacting Waystone (Tier 15) of Flames
--------
Monster Level: 79
--------
{ Implicit Modifier }
Something that isn't a prefix or a suffix
--------
Item Level: 82
--------
{ Prefix Modifier "Impacting" (Tier: 1) }
Monsters have 90(90-100)% increased Stun Buildup
{ Suffix Modifier "of Flames" (Tier: 1) }
Area has patches of Ignited Ground
"""

UNIQUE = """\
Item Class: Crest Shields
Rarity: Unique
Rise of the Phoenix
Omen Crest Shield
--------
Item Level: 65
--------
{ Unique Modifier — Elemental, Fire, Resistance }
+26(20-25)% to Fire Resistance
--------
Corrupted
"""


def ring(*sections: str, rarity: str = "Rare", name: str = "Sapphire Ring") -> str:
    """The text of a ring, with ``sections`` after the item level."""
    head = f"Item Class: Rings\nRarity: {rarity}\n{name}"
    return "\n--------\n".join([head, "Item Level: 80", *sections])


def marks(copied: CopiedItem) -> dict[str, str]:
    """What is special about each mod, by the mod's name."""

    def mark(mod: game_data.ItemMod) -> str:
        return " ".join(
            name
            for name in ("fractured", "desecrated", "crafted")
            if getattr(mod, name)
        )

    return {mod.mod.name: mark(mod) for mod in copied.item.mods}


def test_reads_a_rare_item() -> None:
    copied = parse_item(BOW)

    assert copied.name == "Spirit Fletch"
    assert copied.item.base.name == "Chieftain Bow"
    assert copied.item.rarity == game_data.Rarity.RARE
    assert copied.item.level == 77
    assert copied.item.identified
    assert not copied.item.corrupted


def test_reads_the_mods_with_their_marks() -> None:
    copied = parse_item(BOW)

    assert marks(copied) == {
        "Emperor's": "",
        "Razor-sharp": "crafted",
        "of Ease": "desecrated",
        "of Success": "fractured",
    }
    assert [mod.tier for mod in copied.mods] == [2, 3, 4, 8]
    assert copied.mods[0].text == (
        "73(65-74)% increased Physical Damage\n+157(150-174) to Accuracy Rating"
    )


def test_finds_the_base_in_the_name_of_a_magic_item() -> None:
    copied = parse_item(WAYSTONE)

    assert copied.name == "Impacting Waystone (Tier 15) of Flames"
    assert copied.item.base.name == "Waystone (Tier 15)"
    assert marks(copied) == {"Impacting": "", "of Flames": ""}


@pytest.mark.parametrize("word", ["Exceptional", "Superior"])
def test_finds_the_base_behind_a_word_for_its_quality(word: str) -> None:
    copied = parse_item(ring(rarity="Normal", name=f"{word} Sapphire Ring"))

    assert copied.item.base.name == "Sapphire Ring"


def test_the_mods_of_unique_items_dont_count() -> None:
    copied = parse_item(UNIQUE)

    assert copied.item.rarity == game_data.Rarity.UNIQUE
    assert copied.item.corrupted
    assert copied.mods == ()


@pytest.mark.parametrize(
    ("state", "field", "expected"),
    [
        ("Corrupted", "corrupted", True),
        ("Twice Corrupted", "corrupted", True),
        ("Sanctified", "sanctified", True),
        ("Mirrored", "mirrored", True),
        ("Unidentified", "identified", False),
    ],
)
def test_reads_the_state(state: str, field: str, expected: bool) -> None:
    assert getattr(parse_item(ring()).item, field) is not expected

    assert getattr(parse_item(ring(state)).item, field) is expected


def test_reads_mods_that_a_rune_allows() -> None:
    gloves = """\
Item Class: Gloves
Rarity: Rare
Eagle Caress
Runeforged Secured Wraps
--------
Item Level: 82
--------
+75 to maximum Life (rune)
Can roll Decay modifiers (rune)
--------
{ Fractured Prefix Modifier "Katla's" (Tier: 1) — Damage, Ailment }
41(30-42)% increased Magnitude of Poison you inflict
{ Prefix Modifier "Katla's" (Tier: 1) — Damage, Ailment }
32(26-32)% increased Magnitude of Ailments you inflict
--------
Fractured Item"""

    mods = parse_item(gloves).item.mods

    assert [(mod.mod.id, mod.fractured) for mod in mods] == [
        ("DecayInfluencePoisonMagnitude2", True),
        ("DecayInfluenceAilmentMagnitude2", False),
    ]


def test_reads_a_mod_that_is_both_fractured_and_crafted() -> None:
    ring = """\
Item Class: Rings
Rarity: Rare
Maelström Turn
Refined Breach Ring
--------
Quality (Fire Modifiers): +65% (augmented)
--------
Requires: Level 65
--------
Item Level: 82
--------
{ Implicit Modifier }
+25% to Maximum Quality
--------
{ Fractured Crafted Prefix Modifier "Breachlord's" (Tier: 1) }
+20% to Maximum Quality — Unscalable Value
{ Prefix Modifier "Magmatic" (Tier: 1) — Damage, Elemental, Fire — 65% Increased }
40(35-40)% increased Fire Damage
{ Prefix Modifier "Virile" (Tier: 1) — Life }
+135(120-139) to maximum Life
{ Suffix Modifier "of Ephij" (Tier: 1) — Elemental, Lightning, Resistance }
+42(41-45)% to Lightning Resistance
{ Suffix Modifier "of Haast" (Tier: 1) — Elemental, Cold, Resistance }
+41(41-45)% to Cold Resistance
{ Desecrated Suffix Modifier "of Kindling" (Tier: 2) — Mana }
14(13-17)% increased Mana Regeneration Rate
10% increased Light Radius
--------
Fractured Item"""

    mods = parse_item(ring).item.mods

    assert [(mod.mod.id, mod.fractured, mod.crafted) for mod in mods] == [
        ("EssenceBreach", True, True),
        ("FireDamagePercent6", False, False),
        ("IncreasedLife8", False, False),
        ("LightningResist8", False, False),
        ("ColdResist8", False, False),
        ("LightRadiusAndManaRegeneration2", False, False),
    ]


def test_reads_mods_that_only_the_genesis_tree_adds() -> None:
    ring = """\
Item Class: Rings
Rarity: Rare
Rage Turn
Breach Ring
--------
Quality (Minion Modifiers): +60% (augmented)
--------
Requires: Level 65
--------
Item Level: 82
--------
{ Implicit Modifier }
+20% to Maximum Quality
--------
{ Fractured Prefix Modifier "Puppeteer's" (Tier: 1) — Damage, Minion — 60% Increased }
Minions deal 31(28-31)% increased Damage
{ Fractured Crafted Prefix Modifier "Breachlord's" (Tier: 1) }
+20% to Maximum Quality — Unscalable Value
{ Desecrated Prefix Modifier "Amanamu's" (Tier: 1) — Damage, Minion — 60% Increased }
Minions deal 24(15-25)% increased Damage if you've Hit Recently
{ Suffix Modifier "of Tzteosh" (Tier: 1) — Elemental, Fire, Resistance }
+44(41-45)% to Fire Resistance
{ Suffix Modifier "of Ephij" (Tier: 1) — Elemental, Lightning, Resistance }
+43(41-45)% to Lightning Resistance
--------
Fractured Item"""

    mods = parse_item(ring).item.mods

    assert [
        (mod.mod.id, mod.fractured, mod.crafted, mod.desecrated) for mod in mods
    ] == [
        ("MinionDamage8", True, False, False),
        ("EssenceBreach", True, True, False),
        (
            "AbyssModRingAmuletAmanamuPrefixMinionDamageIfYou'veHitRecently",
            False,
            False,
            True,
        ),
        ("FireResist8", False, False, False),
        ("LightningResist8", False, False, False),
    ]


@pytest.mark.parametrize("language", list(game_data.Language))
def test_reads_that_a_rune_allows_another_crafted_mod(
    language: game_data.Language,
) -> None:
    (rune,) = (
        rune
        for rune in game_data.augments().values()
        if rune.name == "Astrid's Creativity"
    )
    (line,) = rune.effects[0].lines
    text = game_data.translation(language).stats[line.trade_id][0].text
    is_english = language is game_data.Language.ENGLISH
    plain = BOW if is_english else translated(language)
    socketed = f"{plain}\n--------\n{text.replace('#', '1')} (rune)"

    assert parse_item(plain).item.extra_crafted_mods == 0
    assert parse_item(socketed).item.extra_crafted_mods == 1


def test_reads_a_bow_with_two_crafted_mods() -> None:
    bow = """\
Item Class: Bows
Rarity: Rare
Dread Blast
Gemini Bow
--------
Quality: +14% (augmented)
Physical Damage: 56-98 (augmented)
Fire Damage: 40-68 (fire)
Critical Hit Chance: 5.00%
Attacks per Second: 1.15
--------
Requires: Level 78, 163 (unmet) Dex
--------
Sockets: S S
--------
Item Level: 83
--------
Can have 1 additional Crafted Modifier (rune)
Adds 19 to 28 Cold Damage against Chilled Enemies (rune)
--------
{ Implicit Modifier — Attack }
Bow Attacks have +50% Surpassing chance to fire an additional Projectile
--------
{ Fractured Prefix Modifier "Incinerating" (Tier: 4) — Damage, Elemental, Fire, Attack }
Adds 40(35-44) to 68(56-71) Fire Damage
{ Desecrated Prefix Modifier "Honed" (Tier: 6) — Damage, Physical, Attack }
Adds 10(8-12) to 14(14-21) Physical Damage
{ Crafted Prefix Modifier "Essences" (Tier: 1) — Damage, Elemental, Cold }
Gain 18(15-20)% of Damage as Extra Cold Damage
{ Suffix Modifier "of Shards" (Tier: 2) — Attack }
Bow Attacks have +150(125-150)% Surpassing chance to fire an additional Projectile
{ Suffix Modifier "of Radiance" (Tier: 1) — Attack }
+53(41-60) to Accuracy Rating
15% increased Light Radius
{ Crafted Suffix Modifier "of the Essence" (Tier: 1) — Attack }
+2 to Level of all Attack Skills
--------
Fractured Item"""

    item = parse_item(bow).item

    assert item.extra_crafted_mods == 1
    assert [mod.mod.name for mod in item.mods if mod.crafted] == [
        "Essences",
        "of the Essence",
    ]
    assert [mod.mod.name for mod in item.mods if mod.fractured] == ["Incinerating"]
    assert [mod.mod.name for mod in item.mods if mod.desecrated] == ["Honed"]


def test_reads_what_corrupting_the_item_added() -> None:
    helmet = """\
Item Class: Body Armours
Rarity: Normal
Sleek Jacket
--------
Item Level: 80
--------
{ Corruption Enhancement — Evasion, Energy Shield }
20(15-25)% increased Evasion and Energy Shield
--------
Corrupted"""

    (mod,) = parse_item(helmet).mods

    assert mod.mod.mod.kind == "corrupted"
    assert mod.tier is None


def test_the_base_decides_between_mods_with_the_same_text() -> None:
    def spell_level_mod(item_class: str, base: str) -> str:
        text = f"""\
Item Class: {item_class}
Rarity: Magic
Mage's {base}
--------
Item Level: 80
--------
{{ Prefix Modifier "Mage's" (Tier: 5) }}
+1 to Level of all Spell Skills — Unscalable Value"""
        return parse_item(text).item.mods[0].mod.id

    assert spell_level_mod("Wands", "Attuned Wand") == (
        "GlobalSpellGemsLevelWeaponPrefix1"
    )
    assert spell_level_mod("Staves", "Ashen Staff") == (
        "GlobalSpellGemsLevelTwoHandWeaponPrefix1"
    )


def test_the_name_is_enough_if_something_changed_the_text() -> None:
    changed = ring('{ Suffix Modifier "of the Polar Bear" }\nSomething else')

    (mod,) = parse_item(changed).mods

    assert "cold" in mod.mod.mod.tags
    assert mod.tier is None


def test_reads_a_number_that_something_changed() -> None:
    changed = BOW.replace("5(4-6) Life", "9(4-6) Life").replace("+157(", "+200(")

    assert parse_item(changed).item.mods == parse_item(BOW).item.mods


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("Hello there", "something that isn't an item"),
        ("Item Class: Rings\nRarity: Rare", "something that isn't an item"),
        ("Item Class: Rings\nRarity: Rare\n--------", "isn't an item to craft on"),
        (ring(rarity="Currency"), "isn't an item to craft on"),
        (ring(name="Ring of Nothing"), "how to craft on “Ring of Nothing”"),
        (ring('{ Prefix Modifier "New" (Tier: 1) }\nA new mod'), "the mod “A new mod”"),
    ],
)
def test_says_why_it_doesnt_understand_an_item(text: str, reason: str) -> None:
    with pytest.raises(UnknownItemError, match=re.escape(reason)):
        parse_item(text)


def translated(language: game_data.Language) -> str:
    """A corrupted magic ring in ``language``, put together from the game's words."""
    translation = game_data.translation(language)
    words = translation.words
    base = next(b for b in game_data.base_items().values() if b.name == "Sapphire Ring")

    def mod(mod_id: str, kind: str, mark: str, number: str) -> str:
        (line,) = game_data.mods()[mod_id].lines
        name = translation.mods[mod_id][-1]
        title = words[f"ModDescriptionLine{kind}"].replace("{0}", name)
        title = words[f"ModDescriptionLine{mark}"].replace("{0}", title)
        tier = words["ModDescriptionLineTier"].replace("{0}", "3")
        text = translation.stats[line.trade_id][0].text.replace("#", number)
        return f"{{ {title} {tier} — Tag }}\n{text}"

    return "\n--------\n".join(
        [
            f"{words['ItemDisplayStringClass']}: {translation.item_classes['Ring']}\n"
            f"{words['ItemDisplayStringRarity']}: {words['ItemDisplayStringMagic']}\n"
            f"Abc {translation.items[base.id]} xyz",
            f"{words['ItemDisplayStringItemLevel']}: 80",
            mod("IncreasedLife1", "Prefix", "Fractured", "+15(10-19)"),
            mod("FireResist1", "Suffix", "Desecrated", "+8(6-10)"),
            words["ItemPopupCorrupted"],
        ]
    )


@pytest.mark.parametrize(
    "language",
    [other for other in game_data.Language if other is not game_data.Language.ENGLISH],
)
def test_reads_items_in_other_languages(language: game_data.Language) -> None:
    copied = parse_item(translated(language))

    life, fire = copied.mods
    assert copied.item.base.name == "Sapphire Ring"
    assert copied.item.rarity is game_data.Rarity.MAGIC
    assert copied.item.level == 80
    assert copied.item.corrupted
    assert (life.mod.mod.id, life.mod.fractured, life.tier) == (
        "IncreasedLife1",
        True,
        3,
    )
    assert (fire.mod.mod.id, fire.mod.desecrated) == ("FireResist1", True)


def test_reads_a_mod_that_a_negative_number_words_differently() -> None:
    reduced = ring(
        '{ Suffix Modifier "of the Worthy" (Tier: 5) }\n'
        "15% reduced Attribute Requirements",
        name="Sapphire Ring",
    )

    (mod,) = parse_item(reduced).mods

    assert mod.mod.mod.id == "ReducedLocalAttributeRequirements1"


def test_says_how_old_the_data_is_if_it_doesnt_know_something() -> None:
    with pytest.raises(UnknownItemError, match=re.escape(game_data.version())):
        parse_item(ring(name="Ring of Nothing"))
