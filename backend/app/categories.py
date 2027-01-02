"""Word the eleven decisions for the kind of project in front of you.

The checklist in ``extract_stub.DECISION_CHECKLIST`` is fixed on purpose: the same
eleven decisions every time, so a reader learns the list and can check it. What
changes is how they are asked. "Which pages or screens do you want?" is the right
question for a portfolio and a useless one for a shop, where the pages are home,
listing, product, cart and checkout.

So this module reads the message, decides which of four project kinds it looks
like, and swaps the wording of the questions that kind makes specific. The
decision list, the priorities and the reasons do not change, and neither does
anything the quote gate decided. With no clear kind, the generic wording stands.
"""

from __future__ import annotations

import re

CATEGORIES = ("e-commerce", "event", "saas", "portfolio")

CATEGORY_LABEL = {
    "e-commerce": "an online shop",
    "event": "an event page",
    "saas": "a software product",
    "portfolio": "a portfolio",
}

CATEGORY_NOTE = {
    "e-commerce": (
        "Read as an online shop: the questions below ask about products, stock and "
        "checkout, which is where a shop brief usually goes quiet."
    ),
    "event": (
        "Read as an event page: the questions below ask about the event date, the "
        "schedule and tickets, which is where an event brief usually goes quiet."
    ),
    "saas": (
        "Read as a software product: the questions below ask about screens, accounts "
        "and billing, which is where a product brief usually goes quiet."
    ),
    "portfolio": (
        "Read as a portfolio: the questions below ask about the work on show and who "
        "supplies it, which is where a portfolio brief usually goes quiet."
    ),
}

# Words that make a project one kind rather than another. A category needs two
# distinct words from its list, so one stray "shop" does not decide anything.
SIGNALS: dict[str, tuple[str, ...]] = {
    "e-commerce": (
        "shop", "store", "ecommerce", "e-commerce", "cart", "checkout", "product",
        "products", "catalogue", "catalog", "inventory", "stock", "shipping",
        "delivery", "order", "orders", "sell", "selling", "merchandise",
        "payment gateway", "discount code", "variants", "returns", "buy",
    ),
    "event": (
        "conference", "wedding", "event", "events", "tickets", "ticket", "schedule",
        "speakers", "speaker", "agenda", "venue", "rsvp", "festival", "meetup",
        "hackathon", "seminar", "ceremony", "attendees", "registration",
    ),
    "saas": (
        "saas", "dashboard", "users", "accounts", "subscription", "subscriptions",
        "sign up", "signup", "log in", "login", "billing", "api", "platform",
        "trial", "workspace", "onboarding", "teams", "roles", "integrations",
        "app for", "tool for", "web app",
    ),
    "portfolio": (
        "portfolio", "my work", "our work", "case study", "case studies", "resume",
        "cv", "personal site", "gallery", "showcase", "freelance", "photographer",
        "illustrator", "about me", "selected work", "projects",
    ),
}

# The wording for the decisions each kind makes specific. Anything not listed
# keeps the generic question from DECISION_CHECKLIST.
QUESTION_OVERRIDES: dict[str, dict[str, str]] = {
    "e-commerce": {
        "pages and screens": (
            "Which pages does the shop need: home, category listing, product page, "
            "cart and checkout, order confirmation, and anything else?"
        ),
        "features": (
            "Which of these is in the first version: search, filters, reviews, "
            "wishlist, discount codes, delivery estimates, returns?"
        ),
        "content ownership": (
            "Who supplies the product photos, descriptions, prices and stock counts, "
            "and in what format?"
        ),
        "dates": (
            "What is the launch date, and does the shop have to be selling by a "
            "particular season or event?"
        ),
        "definition of done": (
            "What has to work before the shop is finished: a test order, real "
            "payments, stock that matches the warehouse?"
        ),
        "budget": (
            "What is the budget, and does it cover the payment gateway's fees and the "
            "product photography?"
        ),
        "hosting and domain": (
            "Who owns the domain and the hosting, and who pays the payment gateway and "
            "the shop platform each month?"
        ),
        "revisions": (
            "How many rounds of changes to the shop design are included before extra "
            "work is charged?"
        ),
        "who signs off": (
            "Who signs off on the design, and who signs off on the product copy and "
            "prices before they go live?"
        ),
        "analytics": (
            "Which numbers do you want to see: sales by product, traffic sources, "
            "conversion rate, abandoned carts?"
        ),
    },
    "event": {
        "pages and screens": (
            "Which pages does the event need: a landing page, the schedule, speakers, "
            "venue and travel, tickets, a contact?"
        ),
        "features": (
            "Which of these is in the first version: ticket sales, a schedule that can "
            "be updated, speaker profiles, an RSVP or sign-up form, a map?"
        ),
        "dates": (
            "What is the event date, and how long before it does the page have to be "
            "live and selling?"
        ),
        "definition of done": (
            "What has to be true on the day: tickets sold, the schedule final, the page "
            "holding up when everyone arrives at once?"
        ),
        "budget": (
            "What is the budget, and does it include the ticketing platform's fee per "
            "ticket?"
        ),
        "content ownership": (
            "Who supplies the speaker bios, photos, schedule and venue details, and by "
            "when?"
        ),
        "who signs off": (
            "Who signs off on the page, and who signs off on the schedule before it goes "
            "public?"
        ),
        "hosting and domain": (
            "Who owns the domain and the hosting, and is the ticketing platform already "
            "chosen and paid for?"
        ),
        "analytics": (
            "Which numbers matter: ticket clicks, traffic sources, how many people opened "
            "the schedule?"
        ),
    },
    "saas": {
        "pages and screens": (
            "Which screens are in the first version: sign-up, onboarding, the main "
            "screen, settings, billing?"
        ),
        "features": (
            "Which features are in the first version: sign-in, teams and roles, billing, "
            "notifications, an API, exports?"
        ),
        "dates": (
            "What is the launch date, and is there a private beta before it that has to "
            "be working first?"
        ),
        "definition of done": (
            "What has to be true at launch: a paying customer, an onboarding flow that "
            "works without you, a support inbox?"
        ),
        "budget": (
            "What is the budget, and does it cover hosting and the auth or billing "
            "provider's monthly fee?"
        ),
        "content ownership": (
            "Who writes the product copy, the onboarding emails and the help pages?"
        ),
        "hosting and domain": (
            "Who owns the cloud account, the domain and the billing for third-party "
            "services?"
        ),
        "who signs off": (
            "Who signs off on a release, and does anyone else have to approve a change "
            "to pricing?"
        ),
        "analytics": (
            "Which product events have to be tracked: sign-ups, activation, upgrades, "
            "churn?"
        ),
    },
    "portfolio": {
        "pages and screens": (
            "Which pages: a landing page, one page per project, an about page, a contact "
            "page?"
        ),
        "features": (
            "Does the first version need a contact form, a downloadable CV, testimonials, "
            "or a blog?"
        ),
        "content ownership": (
            "Who chooses and supplies the project images and the written case studies, "
            "and are they ready?"
        ),
        "dates": (
            "What is the date, and is it tied to a job application, a grant or an event?"
        ),
        "definition of done": (
            "What has to be true to call it finished: every project in, the copy final, "
            "the domain pointing at it?"
        ),
        "budget": (
            "What is the budget, and does it include photography or copywriting if the "
            "work on show is not ready?"
        ),
        "hosting and domain": (
            "Who owns the domain and the hosting, and is the domain the one you want to "
            "keep?"
        ),
        "who signs off": (
            "Who signs off on the final selection of work that goes on the site?"
        ),
    },
}

_WORD_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    category: [
        re.compile(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", re.IGNORECASE)
        for word in words
    ]
    for category, words in SIGNALS.items()
}


def detect_category(text: str) -> str:
    """The kind of project the message reads like, or "" when it is not clear."""
    scores: dict[str, int] = {}
    for category, patterns in _WORD_PATTERNS.items():
        scores[category] = sum(1 for pattern in patterns if pattern.search(text))
    best = max(scores.values()) if scores else 0
    if best < 2:
        return ""
    # Ties go to the category listed first, so the answer is stable.
    for category in CATEGORIES:
        if scores.get(category, 0) == best:
            return category
    return ""


def category_question(category: str, label: str, default: str) -> str:
    """The question for one decision, worded for this kind of project."""
    return QUESTION_OVERRIDES.get(category, {}).get(label, default)
