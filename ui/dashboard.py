import flet as ft
from core.database import get_connection, get_setting, set_setting
from core.utils import get_icon
from datetime import datetime
import calendar

class DashboardView(ft.Column):
    def __init__(self):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=15)
        self.cards_column = ft.Column(spacing=10)
        self.recent_list = ft.Column(spacing=5)

        # Récupération ou valeurs par défaut des jours cibles pour les cartes custom
        self.target_day_1 = int(get_setting("custom_card_day_1", "15"))
        self.target_day_2 = int(get_setting("custom_card_day_2", "28"))

        self.controls = [
            ft.Text("🏠 Dashboard", size=22, weight=ft.FontWeight.BOLD),
            ft.Divider(),
            self.cards_column,
            ft.Card(
                content=ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("Dernières opérations", size=16, weight=ft.FontWeight.BOLD),
                            self.recent_list
                        ],
                        spacing=10
                    ),
                    padding=15,
                )
            ),
        ]
        self.load_data()

    def calculate_projected_balance(self, target_day, current_balance, recurring_rows, today_day, max_days):
        """Calcule le solde théorique projeté au jour cible du mois en cours."""
        target = min(target_day, max_days)
        pending_income = 0.0
        pending_expense = 0.0

        current_month_str = datetime.now().strftime("%Y-%m")

        for r_type, r_amt, day_of_month, last_processed in recurring_rows:
            is_processed_this_month = last_processed and last_processed.startswith(current_month_str)
            rec_day = min(day_of_month, max_days)

            # Prélèvements prévus entre aujourd'hui et le jour cible (non encore traités)
            if not is_processed_this_month and today_day <= rec_day <= target:
                if str(r_type).lower() in ["revenu", "income"]:
                    pending_income += float(r_amt or 0)
                else:
                    pending_expense += float(r_amt or 0)

        return current_balance + pending_income - pending_expense

    def load_data(self):
        total_income = 0.0
        total_expenses = 0.0
        pending_recurring_income = 0.0
        pending_recurring_expense = 0.0
        recent = []

        today = datetime.now()
        current_day = today.day
        current_month_str = today.strftime("%Y-%m")
        _, max_days = calendar.monthrange(today.year, today.month)

        rec_rows = []

        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                
                # 1. Transactions
                cursor.execute("SELECT type, amount FROM transactions")
                rows = cursor.fetchall()
                for t_type, amt in rows:
                    if str(t_type).lower() in ["revenu", "income"]:
                        total_income += float(amt or 0)
                    else:
                        total_expenses += float(amt or 0)

                # 2. Récurrences
                cursor.execute("SELECT type, amount, day_of_month, last_processed FROM recurring")
                rec_rows = cursor.fetchall()
                for r_type, r_amt, day_of_month, last_processed in rec_rows:
                    is_processed_this_month = last_processed and last_processed.startswith(current_month_str)
                    target_day = min(day_of_month, max_days)

                    if not is_processed_this_month and current_day < target_day:
                        if str(r_type).lower() in ["revenu", "income"]:
                            pending_recurring_income += float(r_amt or 0)
                        else:
                            pending_recurring_expense += float(r_amt or 0)

                # 3. Dernières opérations
                cursor.execute("SELECT date, description, category, amount, type FROM transactions ORDER BY date DESC, id DESC LIMIT 5")
                recent = cursor.fetchall()
        except Exception as e:
            print(f"Erreur DB Dashboard: {e}")

        balance = total_income - total_expenses
        balance_projected = balance + pending_recurring_income - pending_recurring_expense

        # Calcul des soldes pour les 2 cartes personnalisables
        balance_custom_1 = self.calculate_projected_balance(self.target_day_1, balance, rec_rows, current_day, max_days)
        balance_custom_2 = self.calculate_projected_balance(self.target_day_2, balance, rec_rows, current_day, max_days)

        color_1 = "green" if balance_custom_1 >= 0 else "red"
        color_2 = "green" if balance_custom_2 >= 0 else "red"
        today_color = "green" if balance_projected >= 0 else "red"

        # Affichage en 3 rangées de 2 cartes
        self.cards_column.controls = [
            ft.Row(
                [
                    self._build_card("Solde Actuel", f"{balance:.2f} €", "blue", "ACCOUNT_BALANCE_WALLET"),
                    self._build_card("Projeté (Fin de Mois)", f"{balance_projected:.2f} €", today_color, "CALENDAR_TODAY"),
                ],
                spacing=10
            ),
            ft.Row(
                [
                    self._build_card(
                        f"Solde au {self.target_day_1} du mois",
                        f"{balance_custom_1:.2f} €",
                        color_1,
                        "EVENT",
                        on_settings_click=lambda e: self.open_config_dialog(e, 1, self.target_day_1)
                    ),
                    self._build_card(
                        f"Solde au {self.target_day_2} du mois",
                        f"{balance_custom_2:.2f} €",
                        color_2,
                        "EVENT_AVAILABLE",
                        on_settings_click=lambda e: self.open_config_dialog(e, 2, self.target_day_2)
                    ),
                ],
                spacing=10
            ),
            ft.Row(
                [
                    self._build_card("Revenus Cumulés", f"+ {total_income:.2f} €", "green", "ARROW_UPWARD"),
                    self._build_card("Dépenses Cumulées", f"- {total_expenses:.2f} €", "red", "ARROW_DOWNWARD"),
                ],
                spacing=10
            )
        ]

        recent_items = []
        for date_val, desc, cat, amt, t_type in recent:
            is_inc = str(t_type).lower() in ["revenu", "income"]
            col = "green" if is_inc else "red"
            pref = "+" if is_inc else "-"
            recent_items.append(
                ft.ListTile(
                    dense=True,
                    content_padding=0,
                    title=ft.Text(desc or cat or "Opération", weight=ft.FontWeight.W_500, overflow=ft.TextOverflow.ELLIPSIS),
                    subtitle=ft.Text(f"{date_val or ''} • {cat or 'Général'}", size=11),
                    trailing=ft.Text(f"{pref}{abs(float(amt or 0)):.2f} €", color=col, weight=ft.FontWeight.BOLD, size=14)
                )
            )

        self.recent_list.controls = recent_items if recent_items else [ft.Text("Aucune opération récente.")]

    def open_config_dialog(self, e, card_index: int, current_day_val: int):
        page = e.page if e and hasattr(e, "page") and e.page else self.page
        if not page:
            return

        day_input = ft.TextField(
            label="Jour du mois (1 à 31)",
            value=str(current_day_val),
            keyboard_type=ft.KeyboardType.NUMBER
        )

        def close_dlg(e_close=None):
            dialog.open = False
            page.update()

        def save_config(e_save):
            try:
                val = int(day_input.value)
                val = max(1, min(31, val))
                
                if card_index == 1:
                    self.target_day_1 = val
                    set_setting("custom_card_day_1", str(val))
                else:
                    self.target_day_2 = val
                    set_setting("custom_card_day_2", str(val))

                close_dlg()
                self.load_data()
                self.update()
            except ValueError:
                pass

        dialog = ft.AlertDialog(
            title=ft.Text(f"Configurer Carte #{card_index}"),
            content=day_input,
            actions=[
                ft.TextButton("Annuler", on_click=close_dlg),
                ft.ElevatedButton("Valider", on_click=save_config),
            ]
        )

        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    def _build_card(self, title: str, value: str, color: str, icon_name: str, on_settings_click=None):
        header_controls = [
            ft.Icon(get_icon(icon_name), color=color, size=20),
            ft.Text(title, size=12, color="grey", overflow=ft.TextOverflow.ELLIPSIS, expand=True),
        ]

        if on_settings_click:
            header_controls.append(
                ft.IconButton(
                    icon=get_icon("SETTINGS"),
                    icon_size=16,
                    icon_color="grey",
                    tooltip="Modifier la date",
                    on_click=on_settings_click
                )
            )

        return ft.Card(
            expand=True,
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Row(header_controls, alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        ft.Text(value, size=16, weight=ft.FontWeight.BOLD, color=color, overflow=ft.TextOverflow.ELLIPSIS),
                    ],
                    spacing=5,
                ),
                padding=12,
            )
        )