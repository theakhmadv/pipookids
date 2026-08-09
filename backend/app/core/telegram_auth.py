import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

MAX_INIT_DATA_AGE_SECONDS = 24 * 60 * 60


def verify_telegram_init_data(init_data: str, *, bot_token: str) -> dict | None:
    """Telegram Web App initData imzosini tekshiradi.

    https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
    """
    try:
        pairs = dict(parse_qsl(init_data, strict_parsing=True))
    except ValueError:
        return None

    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{key}={pairs[key]}" for key in sorted(pairs))

    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(computed_hash, received_hash):
        return None

    # Imzo to'g'ri bo'lsa ham ma'lumot buzuq bo'lishi mumkin. Bunga faqat
    # tokenni bilgan tomon yetib kela oladi, ya'ni bu hujum yo'li emas —
    # lekin ushlanmasa javob 500 bo'lardi va adminga bekorga ogohlantirish
    # ketardi. Buzuq ma'lumot oddiygina rad etiladi.
    try:
        auth_date = int(pairs["auth_date"])
    except (KeyError, ValueError):
        return None

    if time.time() - auth_date > MAX_INIT_DATA_AGE_SECONDS:
        return None

    if "user" in pairs:
        try:
            pairs["user"] = json.loads(pairs["user"])
        except json.JSONDecodeError:
            return None

    return pairs
