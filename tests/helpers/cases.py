"""Shared public character filtering contracts."""

from pygame_widget_kit import ALLOW_ALL_CHARS, BINARY_ONLY, HEX_ONLY, NUMBER_ONLY, OCTAL_ONLY, TEXT_ONLY


FILTER_CASES = [
    (ALLOW_ALL_CHARS, "aF01978!", "aF01978!"),
    (TEXT_ONLY, "aF01978!", "aF!"),
    (NUMBER_ONLY, "aF01978!", "01978"),
    (HEX_ONLY, "aF01978!", "aF01978"),
    (BINARY_ONLY, "aF01978!", "01"),
    (OCTAL_ONLY, "aF01978!", "017"),
]
