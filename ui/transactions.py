import flet as ft
from datetime import datetime
import os
from core.database import get_connection
from core.utils import get_icon, create_option, get_export_directory
from core.export_excel import export_transactions_to_excel
from core.export_pdf import export_transactions_to_pdf

CATEGORIES = {
    "Dépense": [
        "Alimentation & Courses",
        "Logement & Loyer",
        "Factures Eau",
        "Factures EDF",
        "Factures Gaz",
        "Abonnements & Services",
        "Telephonie",
        "Assurances",
        "Transports & Carburant",
        "Santé & Médical",
        "Loisirs & Sorties",
        "Achats & Shopping",
        "Restaurants & Cafés",
        "Voyages & Vacances",
        "Épargne & Investissements",
        "Impôts & Taxes",
        "Frais bancaires",
        "Remboursement Pret",
        "Autre dépense",
    ],
    "Revenu": [
        "Salaire & Revenus pro",
        "Prime & Gratification",
        "Vente d'objets & Remboursement",
        "Allocations & Aides publiques",
        "Rentes & Dividendes",
        "Cadeau & Étrennes",
        "Revenus locatifs",
        "Autre revenu",
    ],
}

MONTHS = [
    ("00", "Tous les mois"),
    ("01", "Janvier"), ("02", "Février"), ("03", "Mars"),
    ("04", "Avril"), ("05", "Mai"), ("06", "Juin"),
    ("07", "Juillet"), ("08", "Août"), ("09", "Septembre"),
    ("10", "Octobre"), ("11", "Novembre"), ("12", "Décembre")
]


def _get_available_years(current_year: int) -> list[str]:
    years = set(str(y) for y in range(current_year - 5, current_year + 2))
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT strftime('%Y', date) FROM transactions WHERE date IS NOT NULL")
            for (y,) in cursor.fetchall():
                if y and str(y).isdigit():
                    years.add(str(y))
    except Exception as e:
        print(f"Erreur lecture années transactions: {e}")
    return sorted(years, reverse=True)


class TransactionsView(ft.ListView):
    def __init__(self):
        super().__init__(expand=True, spacing=15, padding=10)

        now = datetime.now()
        self.current_year = str(now.year)
        current_month = f"{now.month:02d}"

        self.month_dropdown = ft.Dropdown(
            label="Mois",
            value=current_month,
            expand=True,
            options=[create_option(key, label) for key, label in MONTHS]
        )
        self.month_dropdown.on_change = self.on_filter_change

        years_list = _get_available_years(now.year)
        self.year_dropdown = ft.Dropdown(
            label="Année",
            value=self.current_year,
            expand=True,
            options=[create_option(y) for y in years_list]
        )
        self.year_dropdown.on_change = self.on_filter_change

        self.search_field = ft.TextField(
            hint_text="Rechercher...",
            prefix_icon=get_icon("SEARCH"),
            expand=True
        )
        self.search_field.on_change = self.on_filter_change

        self.reset_button = ft.IconButton(
            icon=get_icon("FILTER_ALT_OFF"),
            tooltip="Réinitialiser filtres (Année complète, sans recherche)",
            on_click=self.reset_filters,
        )

        self.summary_bar = ft.Row(spacing=8)
        self.list_container = ft.Column(spacing=10)

        self.controls = [
            ft.Row(
                [
                    ft.Text("💳 Transactions", size=22, weight=ft.FontWeight.BOLD),
                    ft.IconButton(
                        icon=get_icon("ADD"),
                        icon_color="white",
                        bgcolor="blue",
                        tooltip="Ajouter",
                        on_click=self.open_add_dialog
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Divider(),
            ft.Container(
                content=ft.Column(
                    [
                        ft.Row([self.search_field, self.reset_button], spacing=6),
                        ft.Row([self.month_dropdown, self.year_dropdown], spacing=10),
                        ft.Row(
                            [
                                ft.ElevatedButton("CSV", icon=get_icon("GRID_ON"), on_click=self.trigger_export_xls, expand=True),
                                ft.ElevatedButton("PDF", icon=get_icon("PICTURE_AS_PDF"), on_click=self.trigger_export_pdf, expand=True),
                            ],
                            spacing=10
                        )
                    ],
                    spacing=10
                ),
                padding=10,
                border_radius=8,
            ),
            self.summary_bar,
            ft.Divider(),
            self.list_container,
        ]
        self.load_transactions()

    def _refresh_years_dropdown(self):
        selected_year = self.year_dropdown.value or self.current_year
        years_list = _get_available_years(datetime.now().year)
        if selected_year not in years_list:
            years_list.append(selected_year)
            years_list = sorted(years_list, reverse=True)
        self.year_dropdown.options = [create_option(y) for y in years_list]
        self.year_dropdown.value = selected_year

    def reset_filters(self, e):
        self.search_field.value = ""
        self.month_dropdown.value = "00"
        if not self.year_dropdown.value:
            self.year_dropdown.value = self.current_year
        self.load_transactions()
        self.update()

    def _build_summary_bar(self, rows):
        income = 0.0
        expense = 0.0
        for _, _, t_type, _, amount, _ in rows:
            val = abs(float(amount or 0.0))
            if str(t_type).lower() in ["revenu", "income"]:
                income += val
            else:
                expense += val
        balance = income - expense
        balance_color = "green" if balance >= 0 else "red"

        def chip(label, text_val, color):
            return ft.Container(
                expand=True,
                padding=8,
                border_radius=8,
                border=ft.border.all(1, color),
                content=ft.Column(
                    [
                        ft.Text(label, size=11, color="grey"),
                        ft.Text(text_val, size=13, weight=ft.FontWeight.BOLD, color=color, overflow=ft.TextOverflow.ELLIPSIS),
                    ],
                    spacing=2,
                    tight=True,
                ),
            )

        self.summary_bar.controls = [
            chip("Revenus", f"+{income:.2f} €", "green"),
            chip("Dépenses", f"-{expense:.2f} €", "red"),
            chip("Solde", f"{balance:+.2f} €", balance_color),
        ]

    def get_filtered_rows(self):
        month_val = self.month_dropdown.value
        year_val = self.year_dropdown.value
        search_val = self.search_field.value or ""

        query = "SELECT id, date, type, category, amount, description FROM transactions WHERE 1=1"
        params = []

        if year_val:
            if month_val and month_val != "00":
                query += " AND strftime('%Y-%m', date) = ?"
                params.append(f"{year_val}-{month_val}")
            else:
                query += " AND strftime('%Y', date) = ?"
                params.append(year_val)

        if search_val:
            query += " AND (description LIKE ? OR category LIKE ?)"
            params.extend([f"%{search_val}%", f"%{search_val}%"])

        query += " ORDER BY date DESC, id DESC"

        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                return cursor.fetchall()
        except Exception as e:
            print(f"Erreur lecture transactions: {e}")
            return []

    def load_transactions(self):
        rows = self.get_filtered_rows()
        self._build_summary_bar(rows)
        cards = []

        for t_id, date, t_type, category, amount, desc in rows:
            is_income = str(t_type).lower() in ["revenu", "income"]
            amount_color = "green" if is_income else "red"
            prefix = "+" if is_income else "-"

            data_tuple = (t_id, str(date or ""), str(t_type or "Dépense"), str(category or "Autre dépense"), float(amount or 0.0), str(desc or ""))

            cards.append(
                ft.Card(
                    content=ft.Container(
                        content=ft.Column(
                            [
                                ft.Row(
                                    [
                                        ft.Text(desc or category, weight=ft.FontWeight.BOLD, size=15, overflow=ft.TextOverflow.ELLIPSIS, expand=True),
                                        ft.Text(f"{prefix}{abs(amount):.2f} €", color=amount_color, weight=ft.FontWeight.BOLD, size=15),
                                    ],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN
                                ),
                                ft.Row(
                                    [
                                        ft.Text(f"{date} • {category}", size=12, color="grey", overflow=ft.TextOverflow.ELLIPSIS, expand=True),
                                        ft.Row(
                                            [
                                                ft.IconButton(
                                                    icon=get_icon("EDIT"),
                                                    icon_size=18,
                                                    icon_color="blue",
                                                    on_click=lambda e, trans=data_tuple: self.open_edit_dialog(trans)
                                                ),
                                                ft.IconButton(
                                                    icon=get_icon("DELETE"),
                                                    icon_size=18,
                                                    icon_color="red",
                                                    on_click=lambda e, trans_id=t_id: self.delete_transaction(trans_id)
                                                )
                                            ],
                                            tight=True,
                                            spacing=0
                                        )
                                    ],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN
                                )
                            ],
                            spacing=5
                        ),
                        padding=12
                    )
                )
            )

        self.list_container.controls = cards if cards else [ft.Text("Aucune transaction enregistrée.")]

    def on_filter_change(self, e):
        self.load_transactions()
        self.update()

    def delete_transaction(self, trans_id):
        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM transactions WHERE id = ?", (trans_id,))
        except Exception as e:
            print(f"Erreur suppression transaction: {e}")

        self._refresh_years_dropdown()
        self.load_transactions()
        self.update()

    def show_toast(self, message):
        snack = ft.SnackBar(ft.Text(message))
        self.page.overlay.append(snack)
        snack.open = True
        self.page.update()

    def trigger_export_xls(self, e):
        year = self.year_dropdown.value
        month = self.month_dropdown.value
        search = self.search_field.value or ""
        file_name = f"export_transactions_{year}_{month}.csv"
        self._handle_export(
            file_name,
            lambda path: export_transactions_to_excel(path, year=year, month=month, search=search),
            "CSV",
        )

    def trigger_export_pdf(self, e):
        year = self.year_dropdown.value
        month = self.month_dropdown.value
        search = self.search_field.value or ""
        file_name = f"export_transactions_{year}_{month}.pdf"
        self._handle_export(
            file_name,
            lambda path: export_transactions_to_pdf(path, year=year, month=month, search=search),
            "PDF",
        )

    def _handle_export(self, file_name, export_func, file_type):
        target_path = os.path.join(get_export_directory(), file_name)
        try:
            if export_func(target_path):
                self.show_toast(f"Export {file_type} enregistré dans BUDGET_Exports")
            else:
                self.show_toast(f"Erreur d'exportation {file_type}.")
        except Exception as ex:
            self.show_toast(f"Erreur : {ex}")

    def open_add_dialog(self, e):
        date_input = ft.TextField(label="Date (AAAA-MM-JJ)", value=datetime.now().strftime("%Y-%m-%d"))
        desc_input = ft.TextField(label="Description")
        amount_input = ft.TextField(label="Montant (€)", keyboard_type=ft.KeyboardType.NUMBER)

        type_dropdown = ft.Dropdown(
            label="Type",
            value="Dépense",
            options=[create_option("Dépense"), create_option("Revenu")]
        )
        cat_dropdown = ft.Dropdown(
            label="Catégorie",
            value=CATEGORIES["Dépense"][0],
            options=[create_option(cat) for cat in CATEGORIES["Dépense"]]
        )

        def on_type_change(e_type):
            selected = type_dropdown.value
            cat_dropdown.options = [create_option(cat) for cat in CATEGORIES[selected]]
            cat_dropdown.value = CATEGORIES[selected][0]
            cat_dropdown.update()

        type_dropdown.on_change = on_type_change

        def close_dlg(e_close=None):
            dialog.open = False
            self.page.update()

        def save_transaction(e_save):
            try:
                amt = float(amount_input.value.replace(",", "."))
            except (ValueError, AttributeError):
                return

            try:
                with get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO transactions (date, type, category, amount, description) VALUES (?, ?, ?, ?, ?)",
                        (date_input.value, type_dropdown.value, cat_dropdown.value, amt, desc_input.value)
                    )
            except Exception as ex:
                print(f"Erreur ajout transaction: {ex}")

            close_dlg()
            self._refresh_years_dropdown()
            self.load_transactions()
            self.update()

        dialog = ft.AlertDialog(
            title=ft.Text("Nouvelle Transaction"),
            content=ft.Container(
                content=ft.Column([date_input, desc_input, amount_input, type_dropdown, cat_dropdown], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
                width=300
            ),
            actions=[
                ft.TextButton("Annuler", on_click=close_dlg),
                ft.ElevatedButton("Enregistrer", on_click=save_transaction),
            ],
        )

        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()

    def open_edit_dialog(self, trans_data):
        t_id, t_date, t_type, t_cat, t_amount, t_desc = trans_data

        formatted_type = "Revenu" if str(t_type).lower() in ["revenu", "income"] else "Dépense"
        valid_cat_list = CATEGORIES[formatted_type]
        default_cat = t_cat if t_cat in valid_cat_list else valid_cat_list[0]

        date_input = ft.TextField(label="Date (AAAA-MM-JJ)", value=t_date)
        desc_input = ft.TextField(label="Description", value=t_desc)
        amount_input = ft.TextField(label="Montant (€)", value=str(abs(t_amount)), keyboard_type=ft.KeyboardType.NUMBER)

        type_dropdown = ft.Dropdown(
            label="Type",
            value=formatted_type,
            options=[create_option("Dépense"), create_option("Revenu")]
        )
        cat_dropdown = ft.Dropdown(
            label="Catégorie",
            value=default_cat,
            options=[create_option(cat) for cat in valid_cat_list]
        )

        def on_type_change(e_type):
            selected = type_dropdown.value
            cat_dropdown.options = [create_option(cat) for cat in CATEGORIES[selected]]
            cat_dropdown.value = CATEGORIES[selected][0]
            cat_dropdown.update()

        type_dropdown.on_change = on_type_change

        def close_dlg(e_close=None):
            dialog.open = False
            self.page.update()

        def update_transaction(e_update):
            try:
                amt = float(amount_input.value.replace(",", "."))
            except (ValueError, AttributeError):
                return

            try:
                with get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        """
                        UPDATE transactions 
                        SET date = ?, type = ?, category = ?, amount = ?, description = ?
                        WHERE id = ?
                        """,
                        (date_input.value, type_dropdown.value, cat_dropdown.value, amt, desc_input.value, t_id)
                    )
            except Exception as ex:
                print(f"Erreur mise à jour transaction: {ex}")

            close_dlg()
            self._refresh_years_dropdown()
            self.load_transactions()
            self.update()

        dialog = ft.AlertDialog(
            title=ft.Text("Modifier la Transaction"),
            content=ft.Container(
                content=ft.Column([date_input, desc_input, amount_input, type_dropdown, cat_dropdown], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
                width=300
            ),
            actions=[
                ft.TextButton("Annuler", on_click=close_dlg),
                ft.ElevatedButton("Mettre à jour", on_click=update_transaction),
            ],
        )

        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()
