import re


def normalize_phone(phone: str) -> str:
    """Faqat raqamlarni qoldiradi, taqqoslash uchun izchil format beradi."""
    return re.sub(r"\D", "", phone)
