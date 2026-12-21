from __future__ import annotations

INTEREST_POOL: dict[str, list[str]] = {
    "tech": [
        "best laptop under 1000", "iphone 15 vs pixel 8", "how to fix slow wifi",
        "chatgpt tips", "windows 11 update stuck", "apple watch series 9 review",
        "best wireless earbuds 2025", "how to speed up chrome", "linux mint vs ubuntu",
        "mechanical keyboard reddit", "best vpn 2025", "samsung galaxy s24 release",
        "nvidia rtx 5080 price", "steam deck oled worth it", "macbook air m3 review",
    ],
    "fitness": [
        "home workout no equipment", "push up form", "best protein powder",
        "how long to see abs", "intermittent fasting results", "running shoes for flat feet",
        "creatine side effects", "beginner gym routine", "best cardio for fat loss",
        "yoga for back pain", "pre workout timing", "bulking vs cutting",
    ],
    "finance": [
        "best high yield savings", "roth ira vs 401k", "sp500 etf comparison",
        "bitcoin price prediction 2025", "how to pay off credit card debt",
        "cheap stocks to buy", "investing for beginners", "mortgage rates today",
        "tax deductions 2025", "robinhood vs fidelity", "dividend stocks monthly",
    ],
    "food": [
        "easy dinner recipes", "air fryer chicken", "best pizza near me",
        "how long does cooked rice last", "sourdough starter recipe", "keto meal prep",
        "instant pot recipes", "healthy breakfast ideas", "pasta sauce from scratch",
        "best coffee beans amazon", "slow cooker pot roast",
    ],
    "travel": [
        "cheap flights europe", "best time to visit japan", "bali travel tips",
        "tsa precheck worth it", "carry on only packing list", "airbnb vs hotel",
        "best credit card for travel", "visa on arrival countries", "digital nomad cities",
        "hiking trails near me", "all inclusive resorts mexico",
    ],
    "entertainment": [
        "best netflix shows 2025", "marvel movies in order", "anime like jujutsu kaisen",
        "spotify wrapped 2024", "ps5 games coming soon", "gta 6 release date",
        "oscar nominations 2025", "taylor swift tour dates", "best fantasy books",
        "elden ring dlc guide", "youtube premium worth it",
    ],
    "gaming": [
        "best gaming laptop 2025", "fortnite new season", "valorant tier list",
        "best rpg games 2024", "cyberpunk 2077 phantom liberty worth it",
        "steam summer sale", "best keyboard for gaming", "ps5 pro specs",
        "elden ring build guide", "minecraft mods 2025",
    ],
    "cars": [
        "best suv 2025", "tesla model y review", "oil change cost", "used car prices 2025",
        "ev charging stations near me", "car insurance cheapest", "bmw vs audi reliability",
        "how to jump start a car", "tire pressure light", "ford f150 lightning review",
    ],
    "fashion": [
        "winter outfit ideas", "best sneakers 2025", "capsule wardrobe men",
        "linen pants outfit", "how to style sweaters", "cheap workwear brands",
        "best running shoes women", "nike vs adidas", "sustainable fashion brands",
    ],
    "health": [
        "symptoms of low iron", "how much water to drink", "best sleep apps",
        "vitamin d deficiency", "ozempic side effects", "snoring remedies",
        "best mattress 2025", "cold vs flu symptoms", "stretches for lower back pain",
    ],
}


CHRONOTYPES = ("early_bird", "night_owl", "balanced")


ACTIVE_HOURS_BY_CHRONO: dict[str, list[int]] = {
    "early_bird": [6, 7, 8, 9, 10, 11, 12, 13, 17, 18, 19, 20, 21],
    "night_owl":  [11, 12, 13, 17, 18, 19, 20, 21, 22, 23, 0, 1, 2],
    "balanced":   [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22],
}
