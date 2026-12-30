from datetime import datetime
import flet as ft
from core.database import get_connection
from core.utils import create_option, get_icon

PALETTE = [
    "blue",
    "red",
    "green",
    "orange",
    "purple",
    "teal",
    "amber",
    "pink",
    "indigo",
    "cyan",
    "lime",
    "brown",
]

MONTHS = [
    ("00", "Tous les mois"),
    ("01", "Janvier"), ("02", "Février"), ("03", "Mars"),
    ("04", "Avril"), ("05", "Mai"), ("06", "Juin"),
    ("07", "Juillet"), ("08", "Août"), ("09", "Septembre"),
    ("10", "Octobre"), ("11", "Novembre"), ("12", "Décembre"),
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
        print(f"Erreur lecture années statistiques: {e}")
    return sorted(years, reverse=True)


class StatisticsView(ft.Column):
    def __init__(self):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=15)

        now = datetime.now()
        self.current_year = str(now.year)
        current_month = f"{now.month:02d}"

        self.month_dropdown = ft.Dropdown(
            label="Mois",
            value=current_month,
            expand=True,
            options=[create_option(key, label) for key, label in MONTHS],
        )
        self.month_dropdown.on_change = self.on_filter_change

        years_list = _get_available_years(now.year)
        self.year_dropdown = ft.Dropdown(
            label="Année",
            value=self.current_year,
            expand=True,
            options=[create_option(y) for y in years_list],
        )
        self.year_dropdown.on_change = self.on_filter_change

        self.reset_button = ft.IconButton(
            icon=get_icon("FILTER_ALT_OFF"),
            tooltip="Afficher toute l'année en cours",
            on_click=self.reset_filters,
        )

        self.chart_container = ft.Container()
        self.stats_container = ft.Column(spacing=10)

        self.controls = [
            ft.Row(
                [
                    ft.Icon(get_icon("BAR_CHART"), size=24),
                    ft.Text("📊 Statistiques des Dépenses", size=22, weight=ft.FontWeight.BOLD),
                ]
            ),
            ft.Row([self.month_dropdown, self.year_dropdown, self.reset_button], spacing=6),
            ft.Divider(),
            self.chart_container,
            ft.Divider(),
            self.stats_container,
        ]
        self.load_stats()

    def reset_filters(self, e):
        self.month_dropdown.value = "00"
        if not self.year_dropdown.value:
            self.year_dropdown.value = self.current_year
        self.load_stats()
        self.update()

    def on_filter_change(self, e):
        self.load_stats()
        self.update()

    def load_stats(self):
        try:
            year_val = self.year_dropdown.value
            month_val = self.month_dropdown.value

            query = """
                SELECT category, SUM(amount)
                FROM transactions
                WHERE LOWER(type) NOT IN ('revenu', 'income')
            """
            params = []

            if year_val:
                if month_val and month_val != "00":
                    query += " AND strftime('%Y-%m', date) = ?"
                    params.append(f"{year_val}-{month_val}")
                else:
                    query += " AND strftime('%Y', date) = ?"
                    params.append(year_val)

            query += " GROUP BY category ORDER BY SUM(amount) DESC"

            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                rows = cursor.fetchall()

            total_expenses = sum(float(amt or 0.0) for _, amt in rows) if rows else 0.0

            month_label = dict(MONTHS).get(month_val or "00", "Tous les mois")
            period_label = f"{month_label} {year_val}" if year_val else "Toutes périodes"

            if total_expenses > 0:
                pie_sections = []
                cards = []

                for idx, (category, amount) in enumerate(rows):
                    amt = float(amount or 0.0)
                    pct = (amt / total_expenses) * 100
                    cat_name = category or "Autre"
                    cat_color = PALETTE[idx % len(PALETTE)]

                    pie_sections.append(
                        ft.PieChartSection(
                            value=amt,
                            title=f"{pct:.1f}%",
                            color=cat_color,
                            radius=50,
                            title_style=ft.TextStyle(
                                size=11,
                                weight=ft.FontWeight.BOLD,
                                color="white",
                            ),
                        )
                    )

                    cards.append(
                        ft.Card(
                            content=ft.Container(
                                content=ft.Column(
                                    [
                                        ft.Row(
                                            [
                                                ft.Row(
                                                    [
                                                        ft.Container(
                                                            width=12,
                                                            height=12,
                                                            bgcolor=cat_color,
                                                            border_radius=3,
                                                        ),
                                                        ft.Text(
                                                            cat_name,
                                                            weight=ft.FontWeight.BOLD,
                                                            size=14,
                                                            overflow=ft.TextOverflow.ELLIPSIS,
                                                        ),
                                                    ],
                                                    spacing=8,
                                                    expand=True,
                                                ),
                                                ft.Text(
                                                    f"{amt:.2f} € ({pct:.1f}%)",
                                                    weight=ft.FontWeight.BOLD,
                                                    size=13,
                                                ),
                                            ],
                                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                        ),
                                        ft.ProgressBar(
                                            value=pct / 100.0,
                                            color=cat_color,
                                            bgcolor="grey200",
                                        ),
                                    ],
                                    spacing=5,
                                ),
                                padding=12,
                            )
                        )
                    )

                self.chart_container.content = ft.Card(
                    content=ft.Container(
                        content=ft.Column(
                            [
                                ft.Container(
                                    content=ft.Text(
                                        f"Total des Dépenses ({period_label}) : {total_expenses:.2f} €",
                                        size=15,
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                    alignment=ft.alignment.center,
                                ),
                                ft.Container(
                                    content=ft.PieChart(
                                        sections=pie_sections,
                                        sections_space=2,
                                        center_space_radius=40,
                                        expand=True,
                                    ),
                                    height=200,
                                ),
                            ],
                            spacing=10,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        padding=15,
                    )
                )

                self.stats_container.controls = cards
            else:
                self.chart_container.content = None
                self.stats_container.controls = [
                    ft.Text(f"Aucune donnée de dépense pour {period_label}.")
                ]

        except Exception as e:
            print(f"Erreur Statistiques: {e}")
            self.chart_container.content = None
            self.stats_container.controls = [ft.Text(f"Erreur lors du chargement : {e}")]
