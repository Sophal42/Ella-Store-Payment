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
        # chrome
        "nav.search": "Search games...",
        "nav.menu": "Games menu",
        "nav.home": "Home",
        "nav.login": "Log in",
        "nav.signup": "Sign up",
        "nav.orders": "My orders",
        "nav.logout": "Log out",
        "nav.games": "Games",
        "a11y.skip": "Skip to content",

        # home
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

        # checkout
        "topup.back": "All games",
        "topup.options": "{unit} · {count} options",
        "topup.step1": "Your account",
        "topup.step2": "Choose a product",
        "topup.step3": "Payment",
        "topup.game_id": "Game ID",
        "topup.zone": "Server / Zone ID",
        "topup.server": "Server",
        "topup.check": "Check player",
        "topup.not_checked": "Not checked yet.",
        "topup.scan": "Scan with any Bakong app",
        "topup.coupon": "Coupon",
        "topup.apply": "Apply",
        "topup.subtotal": "Subtotal",
        "topup.discount": "Discount",
        "topup.total": "Total",
        "topup.pay": "Pay now",
        "topup.terms": "By paying you agree to the store terms. The payment gateway is not connected yet.",

        # receipt
        "receipt.created": "Order created",
        "receipt.keep": "Keep this order number in case you need support.",
        "receipt.order": "Order",
        "receipt.product": "Product",
        "receipt.total": "Total",
        "receipt.status": "Status",
        "receipt.open": "Open the full receipt",
        "receipt.again": "Top up again",
        "receipt.back": "Back to games",

        # payment panel
        "pay.lead": "Scan this code with any Bakong-supported app.",
        "pay.amount": "Amount due",
        "pay.demo": "I have paid (demo)",
        "pay.demo_note": "Demo mode: the button fakes the bank's confirmation.",
        "pay.waiting": "Waiting for the bank to confirm your payment.",
        "pay.done": "Payment received. We are delivering your top-up.",

        # order page
        "order.title": "Order",
        "order.created": "Created {date} UTC",
        "order.game": "Game",
        "order.product": "Product",
        "order.player": "Player ID",
        "order.subtotal": "Subtotal",
        "order.coupon": "Coupon",
        "order.total": "Total",
        "order.status": "Status",
        "order.waiting": "Waiting for payment.",
        "order.open_topup": "Open the top-up page",
        "order.waiting_hint": "This page refreshes itself when the payment arrives.",
        "order.paid": "Payment received. The store is checking availability before we deliver.",
        "order.processing": "Accepted - we are preparing your top-up for delivery.",
        "order.delivered": "Delivered to your player ID.",
        "order.delivery_failed": "The supplier could not fill this order automatically. Support will retry it or refund you.",
        "order.cancelled": "This order was cancelled, so nothing was charged.",
        "order.refunded": "This order was refunded. The money may take a few days to show on your statement.",
        "order.expired": "The payment window closed before the money arrived, so nothing was charged. Start a new order if you still want the top-up.",
        "order.paid_on": "Paid on {date} UTC.",
        "order.pay_heading": "Pay for this order",
        "order.pay_hint": "This page refreshes itself once the payment is confirmed.",
        "order.show_qr": "Show payment QR",

        # account
        "account.login_title": "Log in",
        "account.login_lede": "Sign in to see your orders. Guest checkout still works without an account.",
        "account.email": "Email",
        "account.password": "Password",
        "account.name": "Name",
        "account.optional": "(optional)",
        "account.login_btn": "Log in",
        "account.no_account": "New here?",
        "account.create": "Create an account",
        "account.register_title": "Create an account",
        "account.register_lede": "Your orders will be listed here. You do not need an account to buy.",
        "account.register_btn": "Create account",
        "account.password_hint": "At least 8 characters.",
        "account.have_account": "Already have one?",
        "account.orders_title": "My orders",
        "account.order": "Order",
        "account.item": "Item",
        "account.total": "Total",
        "account.status": "Status",
        "account.date": "Date",
        "account.empty": "No orders yet.",
        "account.pick": "Pick a game",
        "account.empty_hint": "to start.",

        # statuses
        "status.pending_payment": "Pending payment",
        "status.paid": "Paid",
        "status.processing": "Processing",
        "status.delivered": "Delivered",
        "status.delivery_failed": "Delivery failed",
        "status.cancelled": "Cancelled",
        "status.refunded": "Refunded",
        "status.expired": "Expired",

        # errors
        "error.not_found": "Page not found",
        "error.not_found_text": "That game or page does not exist.",
        "error.back_home": "Back to home",
        "error.code_text": "Something went wrong on our side.",

        # footer
        "footer.track": "Track",
        "footer.track_placeholder": "Order # e.g. 4F2A9C7B1D3E",
        "footer.order_label": "Order number",
        "footer.email_placeholder": "Enter your email",
        "footer.subscribe": "Subscribe",
        "footer.rights": "All rights reserved.",
        "footer.secure": "Secure payment.",

        "banner.label": "Announcement",
        "banner.close": "Dismiss",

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
        "nav.games": "ហ្គេម",
        "a11y.skip": "រំលងទៅខ្លឹមសារ",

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

        "topup.back": "ហ្គេមទាំងអស់",
        "topup.options": "{unit} · ជម្រើស {count}",
        "topup.step1": "គណនីរបស់អ្នក",
        "topup.step2": "ជ្រើសរើសផលិតផល",
        "topup.step3": "ការទូទាត់",
        "topup.game_id": "លេខសម្គាល់ហ្គេម",
        "topup.zone": "ម៉ាស៊ីនមេ / តំបន់",
        "topup.server": "ម៉ាស៊ីនមេ",
        "topup.check": "ពិនិត្យអ្នកលេង",
        "topup.not_checked": "មិនទាន់ពិនិត្យ។",
        "topup.scan": "ស្កេនជាមួយកម្មវិធី Bakong",
        "topup.coupon": "គូប៉ុង",
        "topup.apply": "អនុវត្ត",
        "topup.subtotal": "សរុបរង",
        "topup.discount": "បញ្ចុះតម្លៃ",
        "topup.total": "សរុប",
        "topup.pay": "បង់ប្រាក់ឥឡូវ",
        "topup.terms": "ការបង់ប្រាក់មានន័យថាអ្នកយល់ព្រមលក្ខខណ្ឌហាង។ ច្រកទូទាត់មិនទាន់ភ្ជាប់នៅឡើយ។",

        "receipt.created": "បានបង្កើតការបញ្ជាទិញ",
        "receipt.keep": "រក្សាលេខបញ្ជាទិញនេះ ប្រសិនបើអ្នកត្រូវការជំនួយ។",
        "receipt.order": "ការបញ្ជាទិញ",
        "receipt.product": "ផលិតផល",
        "receipt.total": "សរុប",
        "receipt.status": "ស្ថានភាព",
        "receipt.open": "បើកបង្កាន់ដៃពេញ",
        "receipt.again": "បញ្ចូលម្តងទៀត",
        "receipt.back": "ត្រឡប់ទៅហ្គេម",

        "pay.lead": "ស្កេនកូដនេះជាមួយកម្មវិធីដែលគាំទ្រ Bakong។",
        "pay.amount": "ចំនួនត្រូវបង់",
        "pay.demo": "ខ្ញុំបានបង់ប្រាក់ (demo)",
        "pay.demo_note": "របៀប demo៖ ប៊ូតុងនេះក្លែងបន្លំការបញ្ជាក់ពីធនាគារ។",
        "pay.waiting": "កំពុងរង់ចាំធនាគារបញ្ជាក់ការបង់ប្រាក់។",
        "pay.done": "បានទទួលប្រាក់។ យើងកំពុងដឹកជញ្ជូនទឹកប្រាក់របស់អ្នក។",

        "order.title": "ការបញ្ជាទិញ",
        "order.created": "បង្កើត {date} UTC",
        "order.game": "ហ្គេម",
        "order.product": "ផលិតផល",
        "order.player": "លេខអ្នកលេង",
        "order.subtotal": "សរុបរង",
        "order.coupon": "គូប៉ុង",
        "order.total": "សរុប",
        "order.status": "ស្ថានភាព",
        "order.waiting": "កំពុងរង់ចាំការបង់ប្រាក់។",
        "order.open_topup": "បើកទំព័របញ្ចូលទឹកប្រាក់",
        "order.waiting_hint": "ទំព័រនេះនឹងផ្ទុកឡើងវិញពេលបានបង់ប្រាក់។",
        "order.paid": "បានទទួលប្រាក់។ ហាងកំពុងពិនិត្យស្តុកមុនដឹកជញ្ជូន។",
        "order.processing": "បានទទួលយក - យើងកំពុងរៀបចំទឹកប្រាក់របស់អ្នក។",
        "order.delivered": "បានដឹកជញ្ជូនទៅ Player ID របស់អ្នក។",
        "order.delivery_failed": "អ្នកផ្គត់ផ្គង់មិនអាចបំពេញការបញ្ជាទិញនេះបានទេ។ ក្រុមការងារនឹងព្យាយាមម្តងទៀត ឬបង្វិលប្រាក់។",
        "order.cancelled": "ការបញ្ជាទិញនេះត្រូវបានបោះបង់ ដូច្នេះមិនមានការគិតថ្លៃទេ។",
        "order.refunded": "ការបញ្ជាទិញនេះត្រូវបានបង្វិលប្រាក់។ អាចចំណាយពេលពីរបីថ្ងៃ។",
        "order.expired": "ផុតពេលកំណត់បង់ប្រាក់ ដូច្នេះមិនមានការគិតថ្លៃទេ។ សូមចាប់ផ្តើមការបញ្ជាទិញថ្មី។",
        "order.paid_on": "បានបង់នៅ {date} UTC។",
        "order.pay_heading": "បង់ប្រាក់សម្រាប់ការបញ្ជាទិញនេះ",
        "order.pay_hint": "ទំព័រនេះផ្ទុកឡើងវិញពេលការបង់ប្រាក់ត្រូវបានបញ្ជាក់។",
        "order.show_qr": "បង្ហាញ QR បង់ប្រាក់",

        "account.login_title": "ចូល",
        "account.login_lede": "ចូលដើម្បីមើលការបញ្ជាទិញរបស់អ្នក។ អ្នកអាចទិញដោយមិនចាំបាច់មានគណនី។",
        "account.email": "អ៊ីមែល",
        "account.password": "ពាក្យសម្ងាត់",
        "account.name": "ឈ្មោះ",
        "account.optional": "(ស្រេចចិត្ត)",
        "account.login_btn": "ចូល",
        "account.no_account": "ថ្មីមែនទេ?",
        "account.create": "បង្កើតគណនី",
        "account.register_title": "បង្កើតគណនី",
        "account.register_lede": "ការបញ្ជាទិញរបស់អ្នកនឹងបង្ហាញនៅទីនេះ។ អ្នកមិនចាំបាច់មានគណនីដើម្បីទិញទេ។",
        "account.register_btn": "បង្កើតគណនី",
        "account.password_hint": "យ៉ាងតិច ៨ តួអក្សរ។",
        "account.have_account": "មានគណនីរួចហើយ?",
        "account.orders_title": "ការបញ្ជាទិញរបស់ខ្ញុំ",
        "account.order": "ការបញ្ជាទិញ",
        "account.item": "ទំនិញ",
        "account.total": "សរុប",
        "account.status": "ស្ថានភាព",
        "account.date": "កាលបរិច្ឆេទ",
        "account.empty": "មិនទាន់មានការបញ្ជាទិញ។",
        "account.pick": "ជ្រើសរើសហ្គេម",
        "account.empty_hint": "ដើម្បីចាប់ផ្តើម។",

        "status.pending_payment": "រង់ចាំការបង់ប្រាក់",
        "status.paid": "បានបង់ប្រាក់",
        "status.processing": "កំពុងដំណើរការ",
        "status.delivered": "បានដឹកជញ្ជូន",
        "status.delivery_failed": "ការដឹកជញ្ជូនបរាជ័យ",
        "status.cancelled": "បានបោះបង់",
        "status.refunded": "បានបង្វិលប្រាក់",
        "status.expired": "ផុតកំណត់",

        "error.not_found": "រកមិនឃើញទំព័រ",
        "error.not_found_text": "ហ្គេម ឬទំព័រនេះមិនមានទេ។",
        "error.back_home": "ត្រឡប់ទៅទំព័រដើម",
        "error.code_text": "មានបញ្ហានៅខាងយើង។",

        "footer.track": "តាមដាន",
        "footer.track_placeholder": "លេខបញ្ជាទិញ ឧ. 4F2A9C7B1D3E",
        "footer.order_label": "លេខបញ្ជាទិញ",
        "footer.email_placeholder": "បញ្ចូលអ៊ីមែលរបស់អ្នក",
        "footer.subscribe": "ជាវព័ត៌មាន",
        "footer.rights": "រក្សាសិទ្ធិគ្រប់បែបយ៉ាង។",
        "footer.secure": "ការទូទាត់មានសុវត្ថិភាព។",

        "banner.label": "សេចក្តីជូនដំណឹង",
        "banner.close": "បិទ",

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
