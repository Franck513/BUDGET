import flet as ft
from datetime import datetime
import calendar
from core.database import get_connection
from core.utils import get_icon

class ForecastView(ft.Column):
    def __init__(self):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=15)
        self.forecast_container = ft.Column(spacing=10)

        self.controls = [
            ft.Row(
                [
                    ft.Icon(get_icon("TIMELINE"), size=24),
                    ft.Text("📈 Prévisions de Solde", size=22, weight=ft.FontWeight.BOLD),
                ]
            ),
            ft.Divider(),
            self.forecast_container,
        ]
        self.load_forecast()

    def load_forecast(self):
        try:
            today = datetime.now()
            today_str = today.strftime("%Y-%m-%d")

            with get_connection() as conn:
                cursor = conn.cursor()
                
                # 1. Solde réel actuel (uniquement les transactions passées ou du jour)
                cursor.execute("SELECT type, amount FROM transactions WHERE date <= ?", (today_str,))
                t_rows = cursor.fetchall()
                real_balance = 0.0
                for t_type, amt in t_rows:
                    val = float(amt or 0.0)
                    if str(t_type).lower() in ["revenu", "income"]:
                        real_balance += val
                    else:
                        real_balance -= val

                # 2. Récurrences mensuelles
                cursor.execute("SELECT type, amount, last_processed FROM recurring")
                r_rows = cursor.fetchall()

            items = []

            for month_offset in range(0, 6):
                # Calcul de l'année et du mois cible
                target_month = (today.month - 1 + month_offset) % 12 + 1
                target_year = today.year + ((today.month - 1 + month_offset) // 12)
                target_month_str = f"{target_year:04d}-{target_month:02d}"
                
                _, max_days = calendar.monthrange(target_year, target_month)
                end_of_month_str = f"{target_month_str}-{max_days:02d}"

                # Impact des récurrences du mois cible
                recurring_impact = 0.0
                for r_type, r_amt, last_processed in r_rows:
                    val = float(r_amt or 0.0)
                    signed_val = val if str(r_type).lower() in ["revenu", "income"] else -val
                    
                    if month_offset == 0:
                        # Mois en cours : on ne compte que ce qui n'est pas encore passé
                        is_processed = last_processed and str(last_processed).startswith(target_month_str)
                        if not is_processed:
                            recurring_impact += signed_val
                    else:
                        recurring_impact += signed_val

                # Transactions déjà saisies à date ultérieure sur ce mois
                future_tx_impact = 0.0
                with get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "SELECT type, amount FROM transactions WHERE date > ? AND strftime('%Y-%m', date) = ?",
                        (today_str, target_month_str)
                    )
                    for f_type, f_amt in cursor.fetchall():
                        val = float(f_amt or 0.0)
                        future_tx_impact += val if str(f_type).lower() in ["revenu", "income"] else -val

                # Solde théorique spécifique au mois (Solde réel + récurrences restantes + transactions futures du mois)
                theoretical_end_balance = real_balance + recurring_impact + future_tx_impact

                theoretical_color = "blue" if theoretical_end_balance >= 0 else "orange"
                balance_color = "green" if theoretical_end_balance >= 0 else "red"

                label_month = "Mois en cours" if month_offset == 0 else f"Mois +{month_offset}"

                items.append(
                    ft.Card(
                        content=ft.Container(
                            content=ft.Row(
                                [
                                    ft.Column(
                                        [
                                            ft.Text(f"{label_month} ({target_month_str})", weight=ft.FontWeight.BOLD, size=15),
                                            ft.Text(f"Récurrences & Différés : {recurring_impact + future_tx_impact:+.2f} €", size=12, color="grey"),
                                            ft.Row(
                                                [
                                                    ft.Text("Théorique fin de mois :", size=12, color="grey"),
                                                    ft.Text(
                                                        f"{theoretical_end_balance:.2f} €", 
                                                        size=13, 
                                                        weight=ft.FontWeight.BOLD, 
                                                        color=theoretical_color
                                                    ),
                                                ],
                                                spacing=5
                                            )
                                        ],
                                        spacing=2,
                                        expand=True
                                    ),
                                    ft.Column(
                                        [
                                            ft.Text("Solde estimé", size=10, color="grey"),
                                            ft.Text(f"{theoretical_end_balance:.2f} €", size=16, weight=ft.FontWeight.BOLD, color=balance_color),
                                        ],
                                        horizontal_alignment=ft.CrossAxisAlignment.END,
                                        spacing=2
                                    )
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                            padding=12
                        )
                    )
                )

            self.forecast_container.controls = items
        except Exception as e:
            print(f"Erreur Prévisions: {e}")
            self.forecast_container.controls = [ft.Text(f"Erreur lors du calcul : {e}")]