"""The games we sell.

The catalog is stored in the database and seeded from SEED_GAMES on first run.
An administrator edits prices through /admin/games; the server remains the
authority on price because orders are priced from this catalog, never from
the request body.

Put the official image URLs in `cover`, `icon`, `banner` (and `image` on a
product). When a URL is missing the templates draw a gradient fallback, which
is why an empty string is a valid value.

Product kinds: diamond, pass, coin, crystal.
"""

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Product:
    title: str
    price: float
    kind: str = "diamond"
    image: str = ""


@dataclass(frozen=True)
class Game:
    id: str
    name: str
    logo: tuple[str, ...]          # logo text, one entry per line
    grad: str                      # CSS background used as fallback art
    color: str                     # accent colour for product icons
    unit: str
    products: tuple[Product, ...]
    server: str | None = None      # None | "text" (zone id input) | "select"
    servers: tuple[str, ...] = ()
    flag: bool = False             # show Cambodian flag badge
    cover: str = ""
    icon: str = ""
    banner: str = ""

    def to_dict(self):
        return asdict(self)

    def product(self, index):
        """The product at `index`, or None if the client sent nonsense."""
        try:
            index = int(index)
        except (TypeError, ValueError):
            return None
        if 0 <= index < len(self.products):
            return self.products[index]
        return None


def _products(*rows):
    return tuple(Product(*row) for row in rows)


MLBB_PRODUCTS = _products(
    ("86 Diamonds", 1.20), ("172 Diamonds", 2.40), ("257 Diamonds", 3.55),
    ("344 Diamonds", 4.70), ("429 Diamonds", 5.85), ("514 Diamonds", 7.00),
    ("706 Diamonds", 9.40), ("Weekly Diamond Pass", 1.45, "pass"), ("Twilight Pass", 7.90, "pass"),
)
MLBB_GRAD = "linear-gradient(135deg,#1b2a6b,#e8a12b 70%,#3b6fd8)"
MLBB_LOGO = ("MOBILE", "LEGENDS")


def _mlbb(id, name):
    """The regional Mobile Legends stores share one catalog."""
    return Game(id, name, MLBB_LOGO, MLBB_GRAD, "#3b82f6", "Diamonds", MLBB_PRODUCTS, server="text")


SEED_GAMES = (
    _mlbb("mlbb", "Mobile Legends"),
    Game("freefire", "Free Fire", ("FREE FIRE",), "linear-gradient(135deg,#2b1748,#5c3ea8 60%,#1a1a2e)", "#f59e0b", "Diamonds",
         _products(("100 Diamonds", 0.95), ("310 Diamonds", 2.85), ("520 Diamonds", 4.75), ("1060 Diamonds", 9.50),
                   ("2180 Diamonds", 19.00), ("Weekly Membership", 1.60, "pass"), ("Monthly Membership", 8.00, "pass")),
         flag=True),
    Game("bloodstrike", "Blood Strike", ("BLOOD STRIKE",), "linear-gradient(135deg,#1a1a2e,#c2185b 60%,#4a1d96)", "#ef4444", "Gold",
         _products(("100 Gold", 0.99, "coin"), ("310 Gold", 2.99, "coin"), ("520 Gold", 4.99, "coin"),
                   ("1050 Gold", 9.99, "coin"), ("2180 Gold", 19.99, "coin"), ("Weekly Pass", 1.99, "pass"))),
    Game("pubg", "PUBG Mobile", ("PUBG", "MOBILE"), "linear-gradient(180deg,#5a4a3a,#1c1610)", "#f59e0b", "UC",
         _products(("60 UC", 0.99, "coin"), ("325 UC", 4.99, "coin"), ("660 UC", 9.99, "coin"),
                   ("1800 UC", 24.99, "coin"), ("3850 UC", 49.99, "coin"), ("8100 UC", 99.99, "coin"))),
    _mlbb("mlbb-ph", "MLBB PH"),
    _mlbb("mlbb-my", "MLBB MY"),
    _mlbb("mlbb-id", "MLBB ID"),
    Game("genshin", "Genshin Impact", ("GENSHIN", "IMPACT"), "linear-gradient(135deg,#7fc4e8,#2b5f8c 70%,#1a2c48)", "#8b5cf6",
         "Genesis Crystals",
         _products(("60 Genesis Crystals", 0.99, "crystal"), ("300+30 Genesis Crystals", 4.99, "crystal"),
                   ("980+110 Genesis Crystals", 14.99, "crystal"), ("1980+260 Genesis Crystals", 29.99, "crystal"),
                   ("3280+600 Genesis Crystals", 49.99, "crystal"), ("6480+1600 Genesis Crystals", 99.99, "crystal"),
                   ("Blessing of the Welkin Moon", 4.99, "pass")),
         server="select", servers=("Asia", "America", "Europe", "TW, HK, MO")),
    Game("hok", "Honor Of Kings", ("HONOR", "OF KINGS"), "linear-gradient(135deg,#d94a4a,#3b6fb0 70%,#1c2a45)", "#f59e0b", "Tokens",
         _products(("16 Tokens", 0.25, "coin"), ("80 Tokens", 1.20, "coin"), ("240 Tokens", 3.60, "coin"),
                   ("400 Tokens", 6.00, "coin"), ("800 Tokens", 12.00, "coin"), ("1200 Tokens", 18.00, "coin"))),
    Game("magicchess", "Magic Chess", ("MAGIC CHESS", "GO GO"), "linear-gradient(135deg,#f0c9a0,#7a8db8 60%,#232a44)", "#3b82f6",
         "Diamonds",
         _products(("86 Diamonds", 1.20), ("172 Diamonds", 2.40), ("257 Diamonds", 3.55), ("344 Diamonds", 4.70),
                   ("706 Diamonds", 9.40), ("Weekly Pass", 1.45, "pass")),
         server="text"),
)

# The live catalog. `load_from_db()` replaces it with whatever the database
# holds; until then (and outside an app context) the seed above is used.
GAMES = SEED_GAMES

_BY_ID = {game.id: game for game in GAMES}


def all_games():
    return GAMES


def get_game(game_id):
    return _BY_ID.get(game_id)


def search_games(query):
    """Case-insensitive name search; an empty query returns the whole catalog."""
    q = (query or "").strip().lower()
    return [game for game in GAMES if q in game.name.lower()]


def seed():
    """Fill an empty catalog from SEED_GAMES. Safe to call on every startup."""
    from .db import get_db

    db = get_db()
    if db.execute("SELECT COUNT(*) FROM games").fetchone()[0]:
        return

    for order, game in enumerate(SEED_GAMES):
        db.execute(
            """INSERT INTO games (id, name, logo, grad, color, unit, server, servers, flag,
                                  cover, icon, banner, active, sort_order)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
            (game.id, game.name, json.dumps(list(game.logo)), game.grad, game.color,
             game.unit, game.server, json.dumps(list(game.servers)),
             1 if game.flag else 0, game.cover, game.icon, game.banner, order),
        )
        for position, product in enumerate(game.products):
            db.execute(
                """INSERT INTO products (game_id, title, price, kind, image, sort_order, active)
                   VALUES (?, ?, ?, ?, ?, ?, 1)""",
                (game.id, product.title, product.price, product.kind, product.image, position),
            )
    db.commit()


def load_from_db():
    """Rebuild the module catalog from the database.

    The admin panel calls this after an edit. With more than one worker each
    process has its own copy, so an edit reaches the others on restart - fine
    for the single-server deployment in the proposal, worth revisiting if the
    store ever runs behind a load balancer.
    """
    global GAMES, _BY_ID

    from .db import get_db

    db = get_db()
    game_rows = db.execute(
        "SELECT * FROM games WHERE active = 1 ORDER BY sort_order, id"
    ).fetchall()

    if not game_rows:
        GAMES = SEED_GAMES
        _BY_ID = {game.id: game for game in GAMES}
        return

    by_game = {}
    for row in db.execute(
        "SELECT * FROM products WHERE active = 1 ORDER BY sort_order, id"
    ).fetchall():
        by_game.setdefault(row["game_id"], []).append(
            Product(row["title"], row["price"], row["kind"], row["image"] or "")
        )

    loaded = tuple(
        Game(
            id=row["id"],
            name=row["name"],
            logo=tuple(json.loads(row["logo"])),
            grad=row["grad"],
            color=row["color"],
            unit=row["unit"],
            products=tuple(by_game.get(row["id"], [])),
            server=row["server"],
            servers=tuple(json.loads(row["servers"])),
            flag=bool(row["flag"]),
            cover=row["cover"] or "",
            icon=row["icon"] or "",
            # Fall back to the generated placeholder so a fresh database still
            # shows artwork; an administrator can override the URL per game.
            banner=row["banner"] or f"/static/img/banners/{row['id']}.svg",
        )
        for row in game_rows
    )

    GAMES = loaded
    _BY_ID = {game.id: game for game in GAMES}


def admin_games():
    """Every game, active or not, with product counts - the admin list."""
    from .db import get_db

    rows = get_db().execute(
        """SELECT g.*, COUNT(p.id) AS product_count,
                  MIN(CASE WHEN p.active = 1 THEN p.price END) AS min_price,
                  MAX(CASE WHEN p.active = 1 THEN p.price END) AS max_price
             FROM games g
             LEFT JOIN products p ON p.game_id = g.id
            GROUP BY g.id
            ORDER BY g.active DESC, g.sort_order, g.id"""
    ).fetchall()
    return [dict(row) for row in rows]


def admin_products(game_id):
    from .db import get_db

    rows = get_db().execute(
        "SELECT * FROM products WHERE game_id = ? ORDER BY sort_order, id", (game_id,)
    ).fetchall()
    return [dict(row) for row in rows]


def admin_game(game_id):
    from .db import get_db

    row = get_db().execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    return dict(row) if row else None


def update_product(product_id, price, active):
    from .db import get_db

    db = get_db()
    db.execute("UPDATE products SET price = ?, active = ? WHERE id = ?",
               (price, 1 if active else 0, product_id))
    db.commit()


def set_game_active(game_id, active):
    from .db import get_db

    db = get_db()
    db.execute("UPDATE games SET active = ? WHERE id = ?", (1 if active else 0, game_id))
    db.commit()
