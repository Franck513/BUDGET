import flet as ft

from core.database import (
    initialize_database,
    check_recurring_transactions,
    get_setting,
)
from core.theme_manager import get_theme_colors
from core.utils import get_icon

from ui.dashboard import DashboardView
from ui.transactions import TransactionsView
from ui.recurring import RecurringView
from ui.goals import GoalsView
from ui.forecast import ForecastView
from ui.statistics import StatisticsView
from ui.settings import SettingsView


def build_nav_bar_destination(icon_name: str, label: str):
    icon = get_icon(icon_name)
    cls = (
        getattr(ft, "NavigationBarDestination", None)
        or getattr(ft, "NavigationDestination", None)
        or getattr(ft, "NavigationRailDestination", None)
    )
    return cls(icon=icon, label=label)


def build_nav_rail_destination(icon_name: str, label: str):
    icon = get_icon(icon_name)
    cls = getattr(ft, "NavigationRailDestination", None) or getattr(
        ft, "NavigationDestination", None
    )
    return cls(icon=icon, label=label)


def apply_theme_to_page(page: ft.Page):
    appearance = (get_setting("appearance", "System") or "System").lower()
    if appearance == "dark":
        page.theme_mode = ft.ThemeMode.DARK
    elif appearance == "light":
        page.theme_mode = ft.ThemeMode.LIGHT
    else:
        page.theme_mode = ft.ThemeMode.SYSTEM

    theme = get_theme_colors()
    page.bgcolor = theme.get("bg")


def main(page: ft.Page):
    try:
        initialize_database()
        check_recurring_transactions()
    except Exception as err:
        print(f"Erreur DB init: {err}")

    page.title = "BUDGET"
    page.padding = 0
    page.spacing = 0
    apply_theme_to_page(page)

    content_area = ft.Container(expand=True, padding=12)
    current_bottom_sheet: ft.BottomSheet | None = None

    views = {
        0: ("Dashboard", "DASHBOARD", DashboardView),
        1: ("Transactions", "CREDIT_CARD", TransactionsView),
        2: ("Récurrents", "AUTORENEW", RecurringView),
        3: ("Épargne", "SAVINGS", GoalsView),
        4: ("Statistiques", "BAR_CHART", StatisticsView),
        5: ("Prévisions", "TIMELINE", ForecastView),
        6: ("Paramètres", "SETTINGS", SettingsView),
    }

    def close_full_menu():
        nonlocal current_bottom_sheet
        if current_bottom_sheet is not None:
            sheet = current_bottom_sheet
            current_bottom_sheet = None
            sheet.open = False
            if hasattr(page, "close"):
                try:
                    page.close(sheet)
                except Exception:
                    pass
            elif sheet in page.overlay:
                page.overlay.remove(sheet)

    def navigate(index: int):
        close_full_menu()
        apply_theme_to_page(page)

        title, _, view_class = views.get(index, views[0])
        try:
            content_area.content = view_class()
        except Exception as err:
            content_area.content = ft.Text(f"Erreur dans {title} : {err}", color="red")

        nav_rail.selected_index = index
        nav_bar.selected_index = index if index < 4 else 4

        page.update()

    def open_full_menu(e):
        nonlocal current_bottom_sheet
        close_full_menu()

        menu_items = []
        for idx, (label, icon_name, _) in views.items():
            menu_items.append(
                ft.ListTile(
                    leading=ft.Icon(get_icon(icon_name)),
                    title=ft.Text(label, weight=ft.FontWeight.BOLD),
                    on_click=lambda e, i=idx: navigate(i),
                )
            )

        bs = ft.BottomSheet(
            content=ft.Container(
                padding=15,
                content=ft.Column(
                    controls=[
                        ft.Text("📍 Menu de Navigation", size=18, weight=ft.FontWeight.BOLD),
                        ft.Divider(),
                        *menu_items,
                    ],
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
            ),
            on_dismiss=lambda e: close_full_menu(),
        )
        current_bottom_sheet = bs
        if hasattr(page, "open"):
            page.open(bs)
        else:
            bs.open = True
            page.overlay.append(bs)
            page.update()

    nav_rail_destinations = [
        build_nav_rail_destination(icon_name, label)
        for _, (label, icon_name, _) in views.items()
    ]

    nav_rail = ft.NavigationRail(
        selected_index=0,
        label_type=ft.NavigationRailLabelType.ALL,
        on_change=lambda e: navigate(e.control.selected_index),
        leading=ft.Container(
            content=ft.Text("BUDGET", size=18, weight=ft.FontWeight.BOLD),
            padding=15,
        ),
        destinations=nav_rail_destinations,
    )

    nav_bar = ft.NavigationBar(
        selected_index=0,
        on_change=lambda e: open_full_menu(e)
        if e.control.selected_index == 4
        else navigate(e.control.selected_index),
        destinations=[
            build_nav_bar_destination("DASHBOARD", "Accueil"),
            build_nav_bar_destination("CREDIT_CARD", "Opérations"),
            build_nav_bar_destination("AUTORENEW", "Récurrents"),
            build_nav_bar_destination("SAVINGS", "Épargne"),
            build_nav_bar_destination("MENU", "Plus..."),
        ],
    )

    desktop_layout = ft.Row(
        [
            nav_rail,
            ft.VerticalDivider(width=1),
            content_area,
        ],
        expand=True,
    )

    content_area.content = views[0][2]()

    def update_responsive_layout(e=None):
        is_mobile = (page.width or 0) < 700
        if is_mobile:
            page.navigation_bar = nav_bar
            page.controls = [content_area]
        else:
            page.navigation_bar = None
            page.controls = [desktop_layout]
        page.update()

    page.on_resized = update_responsive_layout
    update_responsive_layout()


if __name__ == "__main__":
    ft.app(target=main)
