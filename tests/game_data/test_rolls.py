from poetk import game_data
from poetk.game_data import BaseItem, Mod, rollable_mods


def base(name: str) -> BaseItem:
    return next(base for base in game_data.base_items().values() if base.name == name)


RING = base("Sapphire Ring")


def test_only_affixes_of_the_items_domain_can_roll() -> None:
    mods = rollable_mods(RING, 80)

    assert mods
    assert {mod.kind for mod in mods} == {"prefix", "suffix"}
    assert {mod.domain for mod in mods} == {"item"}


def test_mods_need_the_item_level() -> None:
    assert max(mod.level for mod in rollable_mods(RING, 20)) <= 20


def test_better_currency_leaves_low_mods_out() -> None:
    mods = rollable_mods(RING, 80, min_mod_level=50)

    assert min(mod.level for mod in mods) >= 50


def test_mods_of_a_group_on_the_item_cant_roll() -> None:
    present = rollable_mods(RING, 80)[0]

    others = rollable_mods(RING, 80, [present])

    assert all(set(present.groups).isdisjoint(mod.groups) for mod in others)
    assert others


def test_mods_on_the_item_can_rule_out_others_with_their_tags() -> None:
    def rules_out(present: Mod, wand: BaseItem) -> bool:
        blocked = set(rollable_mods(wand, 80)) - set(rollable_mods(wand, 80, [present]))
        return any(set(mod.groups).isdisjoint(present.groups) for mod in blocked)

    wand = base("Attuned Wand")

    tagging = [mod for mod in rollable_mods(wand, 80) if mod.adds_tags]
    assert any(rules_out(mod, wand) for mod in tagging)


def test_desecrated_mods_ignore_the_item_level() -> None:
    mods = rollable_mods(RING, 1, domain="desecrated")

    assert mods
    assert {mod.domain for mod in mods} == {"desecrated"}


def test_the_tag_of_a_bone_allows_more_mods() -> None:
    altered = next(
        used for used in game_data.currency().values() if used.item_tag is not None
    )

    without = rollable_mods(RING, 80, domain="desecrated")
    with_tag = rollable_mods(RING, 80, domain="desecrated", item_tag=altered.item_tag)

    assert set(with_tag) > set(without)


def test_mods_of_the_genesis_tree_only_roll_with_its_tag() -> None:
    minion_damage = game_data.mods()["MinionDamage8"]

    assert minion_damage not in rollable_mods(RING, 100)
    assert minion_damage in rollable_mods(RING, 100, item_tag="genesis_tree_minion")


def test_corrupting_adds_enchantments_for_the_base() -> None:
    amulet = game_data.corruption_mods(base("Gold Amulet"))
    ruby = game_data.corruption_mods(base("Ruby"))

    assert {mod.kind for mod in (*amulet, *ruby)} == {"corrupted"}
    assert "CorruptionLifeLeech1" in {mod.id for mod in amulet}
    assert "CorruptionJewelStrength1" in {mod.id for mod in ruby}
    assert {mod.id for mod in amulet}.isdisjoint(mod.id for mod in ruby)
