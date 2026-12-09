"""Site copy and static content used by the templates."""

STORE = {
    "name": "Ella Store",
    "tagline": "Ella Store - Official Partner",
    "blurb": "Reliable game top-ups. Fast delivery.",
    "year": 2026,
    "developer": "MorganRapidAPI",
    "top_products": ("mlbb", "freefire", "bloodstrike", "magicchess"),
    "about_links": ("About Us", "Visions", "Polices"),
    "socials": ("discord", "twitter", "facebook", "youtube"),
}

# Announcement strip above the header. `active=False` hides it everywhere;
# bump `version` after changing the text so visitors who dismissed the old one
# see the new one.
BANNER = {
    "active": True,
    "version": "2026-12",
    "text": "First top-up? Use coupon ELLA10 for 10% off.",
    "text_km": "បញ្ចូលទឹកប្រាក់លើកដំបូង? ប្រើគូប៉ុង ELLA10 បញ្ចុះតម្លៃ ១០%។",
    "href": "/game/mlbb",
    "label": "Top up MLBB",
    "label_km": "បញ្ចូល MLBB",
}

# Home carousel. `theme` maps to a .promo-* CSS class, `lang` sets the
# document language for that slide so Khmer gets the right font and voice.
SLIDES = (
    {"theme": "a", "lang": "km", "title": "បង្កើនពេលវេលា", "highlight": "ELLAST4RE.COM",
     "lines": ("អ្នកលក់ទុកចិត្តបាន ទូទាត់រហ័ស ១០០%", "សេវាកម្មពិសេស តម្លៃសមរម្យ")},
    {"theme": "b", "lang": "en", "title": "TOP UP", "highlight": "INSTANTLY",
     "lines": ("Direct to your Player ID in seconds", "Pay with ABA KHQR")},
    {"theme": "c", "lang": "en", "title": "BEST PRICES", "highlight": "EVERY DAY",
     "lines": ("Lowest rates for popular games", "24/7 customer support")},
)

FEATURES = (
    {"icon": "bolt", "title": "Instant Delivery", "text": "Direct to Player ID immediately.",
     "title_km": "ដឹកជញ្ជូនភ្លាមៗ", "text_km": "ចូលទៅ Player ID ភ្លាមៗ។"},
    {"icon": "shield-badge", "title": "Secure Payment", "text": "100% safe & protected.",
     "title_km": "ការទូទាត់មានសុវត្ថិភាព", "text_km": "មានសុវត្ថិភាព ១០០%។"},
    {"icon": "headset", "title": "24/7 Support", "text": "Always here to help you.",
     "title_km": "គាំទ្រ ២៤/៧", "text_km": "យើងខ្ញុំនៅទីនេះជានិច្ចដើម្បីជួយ។"},
    {"icon": "tag", "title": "Best Prices", "text": "Lowest rates for games.",
     "title_km": "តម្លៃល្អបំផុត", "text_km": "អត្រាទាបបំផុតសម្រាប់ហ្គេម។"},
)

PAYMENT_METHODS = (
    {"id": "khqr", "title": "ABA KHQR", "text": "Scan with any Bakong-supported app"},
)
