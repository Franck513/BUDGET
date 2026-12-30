import flet as ft
from datetime import datetime
from core.database import get_connection
from core.utils import get_icon

class GoalsView(ft.Column):
    def __init__(self):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=15)
        self.goals_container = ft.Column(spacing=10)

        self.controls = [
            ft.Row(
                [
                    ft.Text("🎯 Objectifs d'Épargne", size=22, weight=ft.FontWeight.BOLD),
                    ft.IconButton(
                        icon=get_icon("ADD"),
                        icon_color="white",
                        bgcolor="blue",
                        tooltip="Créer un objectif",
                        on_click=self.open_add_dialog
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Divider(),
            self.goals_container,
        ]
        self.load_goals()

    def load_goals(self):
        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id, title, target_amount, current_amount FROM goals")
                rows = cursor.fetchall()

            cards = []
            for g_id, title, target, current in rows:
                progress = min(current / target, 1.0) if target > 0 else 0.0
                cards.append(
                    ft.Card(
                        content=ft.Container(
                            content=ft.Column(
                                [
                                    ft.Row(
                                        [
                                            ft.Text(title, size=16, weight=ft.FontWeight.BOLD, expand=True, overflow=ft.TextOverflow.ELLIPSIS),
                                            ft.Text(f"{current:.2f} € / {target:.2f} €", size=13, weight=ft.FontWeight.W_500),
                                        ],
                                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    ),
                                    ft.ProgressBar(value=progress, color="green"),
                                    ft.Row(
                                        [
                                            ft.TextButton(
                                                "+ Versement",
                                                icon=get_icon("ADD_CARD"),
                                                on_click=lambda e, goal_id=g_id, cur=current, t_title=title: self.open_deposit_dialog(goal_id, cur, t_title)
                                            ),
                                            ft.TextButton(
                                                "- Retrait",
                                                icon=get_icon("REMOVE_CIRCLE_OUTLINE"),
                                                icon_color="orange",
                                                on_click=lambda e, goal_id=g_id, cur=current, t_title=title: self.open_withdraw_dialog(goal_id, cur, t_title)
                                            ),
                                            ft.IconButton(
                                                icon=get_icon("DELETE"),
                                                icon_color="red",
                                                icon_size=18,
                                                on_click=lambda e, goal_id=g_id: self.delete_goal(goal_id)
                                            )
                                        ],
                                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN
                                    )
                                ],
                                spacing=8,
                            ),
                            padding=12,
                        )
                    )
                )

            self.goals_container.controls = cards if cards else [ft.Text("Aucun objectif d'épargne.")]
        except Exception as e:
            print(f"Erreur objectifs: {e}")

    def delete_goal(self, goal_id):
        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM goals WHERE id = ?", (goal_id,))
        except Exception as e:
            print(f"Erreur suppression objectif: {e}")

        self.load_goals()
        self.update()

    def open_deposit_dialog(self, goal_id, current_amount, goal_title):
        add_amount_input = ft.TextField(label="Montant à ajouter (€)", keyboard_type=ft.KeyboardType.NUMBER)

        def close_dlg(e_close=None):
            dialog.open = False
            self.page.update()

        def save_deposit(e):
            try:
                amt = float(add_amount_input.value.replace(",", "."))
                if amt <= 0:
                    return
            except (ValueError, AttributeError):
                return

            new_total = current_amount + amt
            today_str = datetime.now().strftime("%Y-%m-%d")

            try:
                with get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("UPDATE goals SET current_amount = ? WHERE id = ?", (new_total, goal_id))
                    cursor.execute(
                        "INSERT INTO transactions (date, type, category, amount, description) VALUES (?, ?, ?, ?, ?)",
                        (today_str, "Dépense", "Épargne & Investissements", amt, f"Versement cagnotte : {goal_title}")
                    )
            except Exception as ex:
                print(f"Erreur versement cagnotte: {ex}")

            close_dlg()
            self.load_goals()
            self.update()

        dialog = ft.AlertDialog(
            title=ft.Text(f"Versement : {goal_title}"),
            content=add_amount_input,
            actions=[
                ft.TextButton("Annuler", on_click=close_dlg),
                ft.ElevatedButton("Ajouter", on_click=save_deposit),
            ],
        )
        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()

    def open_withdraw_dialog(self, goal_id, current_amount, goal_title):
        withdraw_amount_input = ft.TextField(label="Montant à retirer (€)", keyboard_type=ft.KeyboardType.NUMBER)

        def close_dlg(e_close=None):
            dialog.open = False
            self.page.update()

        def save_withdraw(e):
            try:
                amt = float(withdraw_amount_input.value.replace(",", "."))
                if amt <= 0 or amt > current_amount:
                    return
            except (ValueError, AttributeError):
                return

            new_total = current_amount - amt
            today_str = datetime.now().strftime("%Y-%m-%d")

            try:
                with get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("UPDATE goals SET current_amount = ? WHERE id = ?", (new_total, goal_id))
                    cursor.execute(
                        "INSERT INTO transactions (date, type, category, amount, description) VALUES (?, ?, ?, ?, ?)",
                        (today_str, "Revenu", "Vente d'objets & Remboursement", amt, f"Retour d'épargne : {goal_title}")
                    )
            except Exception as ex:
                print(f"Erreur retrait cagnotte: {ex}")

            close_dlg()
            self.load_goals()
            self.update()

        dialog = ft.AlertDialog(
            title=ft.Text(f"Retrait : {goal_title}"),
            content=withdraw_amount_input,
            actions=[
                ft.TextButton("Annuler", on_click=close_dlg),
                ft.ElevatedButton("Retirer", on_click=save_withdraw),
            ],
        )
        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()

    def open_add_dialog(self, e):
        title_input = ft.TextField(label="Titre de l'objectif")
        target_input = ft.TextField(label="Montant cible (€)", keyboard_type=ft.KeyboardType.NUMBER)
        current_input = ft.TextField(label="Déjà épargné (€)", value="0", keyboard_type=ft.KeyboardType.NUMBER)

        def close_dlg(e_close=None):
            dialog.open = False
            self.page.update()

        def save_goal(e_save):
            try:
                target = float(target_input.value.replace(",", "."))
                current = float(current_input.value.replace(",", "."))
            except (ValueError, AttributeError):
                return

            today_str = datetime.now().strftime("%Y-%m-%d")

            try:
                with get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO goals (title, target_amount, current_amount) VALUES (?, ?, ?)",
                        (title_input.value, target, current)
                    )
                    if current > 0:
                        cursor.execute(
                            "INSERT INTO transactions (date, type, category, amount, description) VALUES (?, ?, ?, ?, ?)",
                            (today_str, "Dépense", "Épargne & Investissements", current, f"Versement cagnotte : {title_input.value}")
                        )
            except Exception as ex:
                print(f"Erreur création objectif: {ex}")

            close_dlg()
            self.load_goals()
            self.update()

        dialog = ft.AlertDialog(
            title=ft.Text("Nouveau Projet"),
            content=ft.Container(
                content=ft.Column([title_input, target_input, current_input], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
                width=300
            ),
            actions=[
                ft.TextButton("Annuler", on_click=close_dlg),
                ft.ElevatedButton("Créer", on_click=save_goal),
            ],
        )

        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()