"""Player ID validation, plus a stand-in for the provider's lookup API."""

import re

from . import ValidationError

# Game IDs are numeric and at least 5 digits; zone/server ids at least 2.
UID_RE = re.compile(r"^\d{5,}$")
SERVER_RE = re.compile(r"^\d{2,}$")

DEMO_NAMES = ("ShadowNinja_99", "PRO_Gamer_KH", "DragonSlayer_X", "NightWolf_07",
              "KhmerKing_88", "StormRider_23", "PhantomAce", "SkyHunter_KH")


def validate(game, uid, server):
    """Return normalised (uid, server) for this game, or raise ValidationError."""
    uid = str(uid or "").strip()
    server = str(server or "").strip()

    if not uid:
        raise ValidationError("Please enter your Game ID")
    if not UID_RE.match(uid):
        raise ValidationError("Enter a valid Game ID (digits only, 5+)")
    if game.server == "text" and not SERVER_RE.match(server):
        raise ValidationError("Enter a valid Server ID")
    if game.server == "select" and server not in game.servers:
        raise ValidationError("Choose a valid server")

    # Games without a server concept store NULL rather than an empty string.
    return uid, (server if game.server else None)


def lookup_name(uid):
    """Deterministic fake name so demo orders look real.

    Replace the body with the provider's API call; the signature is the whole
    contract the rest of the app depends on.
    """
    total = 0
    for digit in uid:
        total = (total * 31 + int(digit)) % 997
    return DEMO_NAMES[total % len(DEMO_NAMES)]
