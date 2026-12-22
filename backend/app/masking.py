"""Hide personal details before text reaches the model, the database or the logs."""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# 13 to 19 digits, with optional single spaces or hyphens between them
CARD = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")
# Starts with + or 0 and has at least 9 digits, such as 0917 123 4567 or +63 917 123 4567
PHONE = re.compile(r"(?<![\w+])(?:\+\d|\(?0)(?:[ ().-]{0,2}\d){8,13}(?!\d)")


def mask_personal_details(text: str) -> str:
    text = EMAIL.sub("[email]", text)
    text = CARD.sub("[card number]", text)
    return PHONE.sub("[phone number]", text)
