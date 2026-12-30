import flet as ft
from core.database import get_setting


def get_theme_colors() -> dict:
    appearance = (get_setting("appearance", "System") or "System").lower()

    if appearance == "dark":
        return {
            "bg": "bluegrey900",
            "card": "bluegrey800",
            "text": "white",
            "accent": "blue400",
        }
    if appearance == "light":
        return {
            "bg": "grey100",
            "card": "white",
            "text": "black",
            "accent": "blue600",
        }
    return {
        "bg": None,
        "card": None,
        "text": None,
        "accent": "blue",
    }