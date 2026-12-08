"""Storefront translations.

Every string the customer sees on the shared pages lives here. Missing Khmer
keys fall back to English, so a page is never blank while the copy is being
written. Khmer wording should be reviewed by a native speaker before the final
report - it is all in one place for exactly that reason.
"""

LANGS = ("en", "km")
DEFAULT_LANG = "en"

STRINGS = {
    "en": {
        "nav.search": "Search games...",
        "nav.menu": "Games menu",
        "nav.home": "Home",
        "nav.login": "Log in",
        "nav.signup": "Sign up",
        "nav.orders": "My orders",
        "nav.logout": "Log out",

        "a11y.skip": "Skip to content",
        "nav.games": "Games",

        "home.eyebrow": "Instant top-up",
        "home.title": "Top up your favourite game in seconds.",
        "home.lede": "Pay with ABA KHQR. Delivered straight to your player ID.",
        "home.games": "Games",
        "home.results": 'Results for "{query}"',
        "home.available": "{count} available",
        "home.topup": "Top up",
        "home.favourite": "Favourite {name}",
        "home.why": "Why choose us",
        "home.empty": 'No games match "{query}".',
        "home.clear": "Clear search",

        "footer.track": "Track",
        "footer.track_placeholder": "Order # e.g. 4F2A9C7B1D3E",
        "footer.order_label": "Order number",
        "footer.email_placeholder": "Enter your email",
        "footer.subscribe": "Subscribe",
        "footer.rights": "All rights reserved.",
        "footer.secure": "Secure payment.",

        "lang.switch": "ខ្មែរ",
        "lang.switch_label": "Switch to Khmer",
    },
    "km": {
        "nav.search": "ស្វែងរកហ្គេម...",
        "nav.menu": "ម៉ឺនុយហ្គេម",
        "nav.home": "ទំព័រដើម",
        "nav.login": "ចូល",
        "nav.signup": "ចុះឈ្មោះ",
        "nav.orders": "ការបញ្ជាទិញរបស់ខ្ញុំ",
        "nav.logout": "ចាកចេញ",

        "a11y.skip": "រំលងទៅខ្លឹមសារ",
        "nav.games": "ហ្គេម",

        "home.eyebrow": "បញ្ចូលទឹកប្រាក់ភ្លាមៗ",
        "home.title": "បញ្ចូលទឹកប្រាក់ហ្គេមដែលអ្នកចូលចិត្ត ក្នុងរយៈពេលប៉ុន្មានវិនាទី។",
        "home.lede": "បង់ប្រាក់ជាមួយ ABA KHQR។ ដឹកជញ្ជូនត្រង់ទៅ Player ID របស់អ្នក។",
        "home.games": "ហ្គេម",
        "home.results": 'លទ្ធផលសម្រាប់ "{query}"',
        "home.available": "មាន {count}",
        "home.topup": "បញ្ចូលទឹកប្រាក់",
        "home.favourite": "ចូលចិត្ត {name}",
        "home.why": "ហេតុអ្វីជ្រើសរើសយើង",
        "home.empty": 'រកមិនឃើញហ្គេម "{query}"។',
        "home.clear": "សម្អាតការស្វែងរក",

        "footer.track": "តាមដាន",
        "footer.track_placeholder": "លេខបញ្ជាទិញ ឧ. 4F2A9C7B1D3E",
        "footer.order_label": "លេខបញ្ជាទិញ",
        "footer.email_placeholder": "បញ្ចូលអ៊ីមែលរបស់អ្នក",
        "footer.subscribe": "ជាវព័ត៌មាន",
        "footer.rights": "រក្សាសិទ្ធិគ្រប់បែបយ៉ាង។",
        "footer.secure": "ការទូទាត់មានសុវត្ថិភាព។",

        "lang.switch": "English",
        "lang.switch_label": "Switch to English",
    },
}


def normalise(code):
    """Only a supported language code survives."""
    code = (code or "").strip().lower()[:2]
    return code if code in LANGS else DEFAULT_LANG


def translator(lang):
    """A `t(key, **vars)` callable bound to one language, with en fallback."""
    lang = normalise(lang)
    catalog = STRINGS.get(lang, {})
    fallback = STRINGS[DEFAULT_LANG]

    def t(key, **variables):
        text = catalog.get(key) or fallback.get(key) or key
        try:
            return text.format(**variables) if variables else text
        except (KeyError, IndexError):
            return text

    return t
