import re

CATEGORY_KEYWORDS = {
    "Food": (
        "food", "restaurant", "zomato", "swiggy", "chai", "tea", "coffee",
        "samosa", "biryani", "lunch", "dinner", "breakfast", "grocery",
        "groceries", "pizza", "burger", "snack", "cafe", "bakery",
    ),
    "Travel": (
        "uber", "ola", "metro", "bus", "train", "flight", "taxi", "cab",
        "petrol", "fuel", "parking", "travel", "rapido", "auto",
    ),
    "Bills": (
        "bill", "electricity", "water", "internet", "wifi", "recharge",
        "mobile", "phone", "gas", "broadband", "subscription",
    ),
    "Shopping": (
        "shopping", "amazon", "flipkart", "clothes", "clothing", "shoes",
        "mall", "purchase",
    ),
    "Entertainment": (
        "movie", "cinema", "netflix", "spotify", "concert", "game",
        "entertainment", "prime video",
    ),
    "Health": (
        "doctor", "hospital", "medicine", "medical", "pharmacy", "health",
        "clinic", "dentist", "gym",
    ),
}

PAYMENT_KEYWORDS = {
    "UPI": ("upi", "gpay", "google pay", "phonepe", "paytm", "bhim"),
    "Cash": ("cash", "cash payment"),
    "Card": ("card", "credit card", "debit card"),
    "NetBanking": ("netbanking", "net banking", "online banking"),
}


def parse_expense_text(text: str) -> dict[str, str | float]:
    """Extract basic expense fields from a short natural-language purchase."""
    normalized = re.sub(r"\s+", " ", text.strip())
    if not normalized:
        raise ValueError("Expense text cannot be empty.")

    amount_match = re.search(r"(?<![\w.])(?:₹\s*)?(\d+(?:,\d{3})*(?:\.\d{1,2})?)(?!\w)", normalized)
    if not amount_match:
        raise ValueError("Please include an amount, for example: 'Chai 60'.")
    amount = float(amount_match.group(1).replace(",", ""))
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    category = "Other"
    lowered = normalized.lower()
    for candidate, keywords in CATEGORY_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(keyword)}\b", lowered) for keyword in keywords):
            category = candidate
            break

    payment_mode = "UPI"
    for candidate, keywords in PAYMENT_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(keyword)}\b", lowered) for keyword in keywords):
            payment_mode = candidate
            break

    title = re.sub(r"₹?\s*" + re.escape(amount_match.group(1)), " ", normalized, count=1)
    for keywords in PAYMENT_KEYWORDS.values():
        for keyword in sorted(keywords, key=len, reverse=True):
            title = re.sub(rf"\b{re.escape(keyword)}\b", " ", title, flags=re.IGNORECASE)
    title = re.sub(r"\s+", " ", title).strip(" -,:")
    if not title:
        title = category

    return {
        "title": title[:200],
        "amount": amount,
        "category": category,
        "payment_mode": payment_mode,
    }
