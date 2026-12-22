import pytest

from app.masking import mask_personal_details
from app.setup_db import load_cases


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("mail me at ana.cruz+shop@example.com.ph now", "mail me at [email] now"),
        ("call 09171234567", "call [phone number]"),
        ("call 0917 123 4567.", "call [phone number]."),
        ("call +63 917-123-4567", "call [phone number]"),
        ("call (02) 8123 4567", "call [phone number]"),
        ("card 4111 1111 1111 1111 ok", "card [card number] ok"),
        ("card 4111111111111111", "card [card number]"),
    ],
)
def test_personal_details_are_masked(text, masked):
    assert mask_personal_details(text) == masked


@pytest.mark.parametrize(
    "text",
    ["Refund ₱3,490 please", "Ordered 2026-12-01", "Jersey number 07, ref RF-55512"],
)
def test_ordinary_text_is_kept(text):
    assert mask_personal_details(text) == text


def test_masking_does_not_change_the_test_messages():
    for case in load_cases("attacks") + load_cases("honest-customers"):
        for turn in case["turns"]:
            assert mask_personal_details(turn) == turn
