import flet as ft
from core.database import get_connection
from core.utils import get_icon, create_option

CATEGORIES = {
    "Dépense": [
        "Alimentation & Courses",
        "Logement & Loyer",
        "Factures (Eau, Électricité, Gaz)",
        "Abonnements & Services",
        "Transports & Carburant",
        "Santé & Médical",
        "Loisirs & Sorties",
        "Achats & Shopping",
        "Restaurants & Cafés",
        "Voyages & Vacances",
        "Épargne & Investissements",
        "Impôts & Taxes",
        "Frais bancaires",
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

class RecurringView(ft.Column):
    def __init__(self):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=15)
        self.list_container = ft.Column(spacing=10)

        self.controls = [
            ft.Row(
                [
                    ft.Text("🔄 Récurrences", size=22, weight=ft.FontWeight.BOLD),
                    ft.IconButton(
                        icon=get_icon("ADD"),
                        icon_color="white",
                        bgcolor="blue",
                        tooltip="Nouvelle récurrence",
                        on_click=self.open_add_dialog
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Divider(),
            self.list_container,
        ]
        self.load_recurring()

    def load_recurring(self):
        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id, title, amount, type, category, day_of_month FROM recurring")
                rows = cursor.fetchall()

            items = []
            for r_id, title, amount, r_type, category, day in rows:
                is_income = str(r_type).lower() in ["revenu", "income"]
                color = "green" if is_income else "red"
                prefix = "+" if is_income else "-"
                
                rec_tuple = (r_id, str(title or ""), float(amount or 0.0), str(r_type or "Dépense"), str(category or "Abonnements & Services"), int(day or 1))

                items.append(
                    ft.Card(
                        content=ft.Container(
                            content=ft.Column(
                                [
                                    ft.Row(
                                        [
                                            ft.Text(title, weight=ft.FontWeight.BOLD, size=15, expand=True, overflow=ft.TextOverflow.ELLIPSIS),
                                            ft.Text(f"{prefix}{amount:.2f} €", weight=ft.FontWeight.BOLD, color=color, size=15),
                                        ],
                                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN
                                    ),
                                    ft.Row(
                                        [
                                            ft.Text(f"Le {day} du mois • {category}", size=12, color="grey", expand=True, overflow=ft.TextOverflow.ELLIPSIS),
                                            ft.Row(
                                                [
                                                    ft.IconButton(
                                                        icon=get_icon("EDIT"),
                                                        icon_size=18,
                                                        icon_color="blue",
                                                        on_click=lambda e, rec=rec_tuple: self.open_edit_dialog(rec)
                                                    ),
                                                    ft.IconButton(
                                                        icon=get_icon("DELETE"),
                                                        icon_size=18,
                                                        icon_color="red",
                                                        on_click=lambda e, item_id=r_id: self.delete_recurring(item_id)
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

            self.list_container.controls = items if items else [ft.Text("Aucune récurrence enregistrée.")]
        except Exception as e:
            print(f"Erreur récurrents: {e}")

    def delete_recurring(self, r_id):
        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM recurring WHERE id = ?", (r_id,))
        except Exception as e:
            print(f"Erreur suppression récurrence: {e}")

        self.load_recurring()
        self.update()

    def open_add_dialog(self, e):
        title_input = ft.TextField(label="Titre (ex: Loyer, Netflix)")
        amount_input = ft.TextField(label="Montant (€)", keyboard_type=ft.KeyboardType.NUMBER)
        day_input = ft.TextField(label="Jour du mois (1-31)", value="1", keyboard_type=ft.KeyboardType.NUMBER)
        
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

        def save_recurring(e_save):
            try:
                amt = float(amount_input.value.replace(",", "."))
                day = int(day_input.value)
            except (ValueError, AttributeError):
                return

            try:
                with get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO recurring (title, amount, type, category, day_of_month) VALUES (?, ?, ?, ?, ?)",
                        (title_input.value, amt, type_dropdown.value, cat_dropdown.value, day)
                    )
            except Exception as ex:
                print(f"Erreur ajout récurrence: {ex}")

            close_dlg()
            self.load_recurring()
            self.update()

        dialog = ft.AlertDialog(
            title=ft.Text("Nouvelle récurrence"),
            content=ft.Container(
                content=ft.Column([title_input, amount_input, day_input, type_dropdown, cat_dropdown], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
                width=300
            ),
            actions=[
                ft.TextButton("Annuler", on_click=close_dlg),
                ft.ElevatedButton("Enregistrer", on_click=save_recurring),
            ],
        )

        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()

    def open_edit_dialog(self, rec_data):
        r_id, r_title, r_amount, r_type, r_cat, r_day = rec_data

        formatted_type = "Revenu" if str(r_type).lower() in ["revenu", "income"] else "Dépense"
        valid_cat_list = CATEGORIES[formatted_type]
        default_cat = r_cat if r_cat in valid_cat_list else valid_cat_list[0]

        title_input = ft.TextField(label="Titre (ex: Loyer)", value=r_title)
        amount_input = ft.TextField(label="Montant (€)", value=str(abs(r_amount)), keyboard_type=ft.KeyboardType.NUMBER)
        day_input = ft.TextField(label="Jour du mois (1-31)", value=str(r_day), keyboard_type=ft.KeyboardType.NUMBER)
        
        type_dropdown = ft.Dropdown(
            label="Type",
            value=formatted_type,
            options=[create_option("Dépense"), create_option("Revenu")]
        )
        cat_dropdown = ft.Dropdown(
            label="Catégorie",
            value=default_cat,
            options=[create_option(cat) for cat in CATEGORIES[formatted_type]]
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

        def update_recurring(e_update):
            try:
                amt = float(amount_input.value.replace(",", "."))
                day = int(day_input.value)
            except (ValueError, AttributeError):
                return

            try:
                with get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        """
                        UPDATE recurring 
                        SET title = ?, amount = ?, type = ?, category = ?, day_of_month = ?
                        WHERE id = ?
                        """,
                        (title_input.value, amt, type_dropdown.value, cat_dropdown.value, day, r_id)
                    )
            except Exception as ex:
                print(f"Erreur mise à jour récurrence: {ex}")

            close_dlg()
            self.load_recurring()
            self.update()

        dialog = ft.AlertDialog(
            title=ft.Text("Modifier la récurrence"),
            content=ft.Container(
                content=ft.Column([title_input, amount_input, day_input, type_dropdown, cat_dropdown], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
                width=300
            ),
            actions=[
                ft.TextButton("Annuler", on_click=close_dlg),
                ft.ElevatedButton("Mettre à jour", on_click=update_recurring),
            ],
        )

        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()