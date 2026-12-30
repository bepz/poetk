import pytest
from poetk_whispers.items import split_at_items


def items(text: str) -> list[str]:
    parts = split_at_items(text)
    assert "".join(part for part, _ in parts) == text
    return [part for part, is_item in parts if is_item]


@pytest.mark.parametrize(
    "name",
    [
        "Headhunter, Heavy Belt",
        "Rise of the Phoenix, Omen Crest Shield",
        "Atziri's Splendour, Sacrificial Regalia",
        "Maelström Turn, Refined Breach Ring",
        "Plague Spark, Emerald",
        "Potent Ultimate Mana Flask of the Surgeon",
        "Countess' Gold Amulet",
        "Secured Wraps of the Hunt",
        "Exceptional Masked Greathelm",
        "Superior Claymore",
        "Twisted Amulet",
        "Omen of the Blessed",
        "Greater Essence of Abrasion",
    ],
)
def test_finds_linked_items(name: str) -> None:
    assert items(name) == [name]
    assert items(f"look {name} price?") == [name]


def test_finds_several_items() -> None:
    text = "The Rat Cage, Scout's Vest Beast Scarab, Lapis Amulet or Twisted Amulet"

    assert items(text) == [
        "The Rat Cage, Scout's Vest",
        "Beast Scarab, Lapis Amulet",
        "Twisted Amulet",
    ]


@pytest.mark.parametrize(
    ("text", "item"),
    [
        (
            "Hi, I would like to buy your Redemption Trarthan Cannon listed for "
            '5 divine in Standard (stash tab "1"; position: left 11, top 1)',
            "Redemption Trarthan Cannon",
        ),
        ("I'd like to buy your Ruby listed for 1 exalted in Standard", "Ruby"),
        (
            "Hi, I'd like to buy your 20 Chaos Orb for my 9 exalted in Standard.",
            "20 Chaos Orb",
        ),
    ],
)
def test_finds_what_trade_messages_ask_for(text: str, item: str) -> None:
    assert items(text) == [item]


def test_what_somebody_sells_doesnt_belong_to_the_name() -> None:
    assert items("WTS Headhunter, Heavy Belt") == ["Headhunter, Heavy Belt"]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "can you help with the trial?",
        "Ring me later",
        "a Ruby would be nice",
        "nice gold ring",
        "Gold Rings",
    ],
)
def test_other_text_has_no_items(text: str) -> None:
    assert items(text) == []
