import os
import flet as ft


def get_icon(name: str):
    if not name:
        return getattr(ft.Icons, "HELP_OUTLINE", "help_outline")

    name_upper = name.upper()
    if hasattr(ft, "Icons") and hasattr(ft.Icons, name_upper):
        return getattr(ft.Icons, name_upper)
    if hasattr(ft, "icons") and hasattr(ft.icons, name_upper):
        return getattr(ft.icons, name_upper)

    return getattr(ft.Icons, "HELP_OUTLINE", "help_outline")


def create_option(key: str, text: str = None):
    label = text if text is not None else key
    if hasattr(ft, "Option"):
        return ft.Option(key=key, text=label)
    if hasattr(ft, "dropdown") and hasattr(ft.dropdown, "Option"):
        return ft.dropdown.Option(key=key, text=label)
    return ft.Option(key=key, text=label)


def get_export_directory() -> str:
    """
    Renvoie le dossier unique 'BUDGET_Exports' dans Downloads.
    Crée le dossier s'il n'existe pas et repli sur Downloads si la création échoue.
    """
    android_downloads = "/storage/emulated/0/Download"
    if os.path.exists(android_downloads):
        base_dir = android_downloads
    else:
        user_downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        base_dir = user_downloads if os.path.exists(user_downloads) else os.getcwd()

    export_dir = os.path.join(base_dir, "BUDGET_Exports")

    try:
        os.makedirs(export_dir, exist_ok=True)
        return export_dir
    except Exception as e:
        print(f"Erreur création dossier BUDGET_Exports, utilisation de {base_dir} : {e}")
        return base_dir