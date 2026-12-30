from datetime import datetime
from core.database import get_connection

MONTH_LABELS = {
    "00": "Tous les mois",
    "01": "Janvier", "02": "Février", "03": "Mars",
    "04": "Avril", "05": "Mai", "06": "Juin",
    "07": "Juillet", "08": "Août", "09": "Septembre",
    "10": "Octobre", "11": "Novembre", "12": "Décembre",
}


def _safe_text(value: str) -> str:
    """Évite les erreurs d'encodage latin-1 avec les polices standard FPDF."""
    text = str(value or "")
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _fetch_transactions(year: str | None = None, month: str | None = None, search: str = ""):
    query = (
        "SELECT date, type, category, amount, description "
        "FROM transactions WHERE 1=1"
    )
    params = []

    if year:
        if month and month != "00":
            query += " AND strftime('%Y-%m', date) = ?"
            params.append(f"{year}-{month}")
        else:
            query += " AND strftime('%Y', date) = ?"
            params.append(year)

    if search:
        query += " AND (description LIKE ? OR category LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    query += " ORDER BY date ASC, id ASC"

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        return cursor.fetchall()


def export_transactions_to_pdf(
    filepath: str,
    year: str | None = None,
    month: str | None = None,
    search: str = "",
) -> bool:
    """Exporte les transactions filtrées (mois, année, recherche) au format PDF avec FPDF."""
    try:
        from fpdf import FPDF
    except ImportError:
        print("Erreur : le module 'fpdf2' n'est pas installé (pip install fpdf2).")
        return False

    try:
        rows = _fetch_transactions(year=year, month=month, search=search)

        month_name = MONTH_LABELS.get(month or "00", month or "Tous les mois")
        period_label = f"{month_name} {year}" if year else "Toutes périodes"
        if search:
            period_label += f' (filtre : "{search}")'

        total_income = 0.0
        total_expense = 0.0
        for _, t_type, _, amount, _ in rows:
            amt = abs(float(amount or 0.0))
            if str(t_type).lower() in ("revenu", "income"):
                total_income += amt
            else:
                total_expense += amt
        balance = total_income - total_expense

        class BudgetPDF(FPDF):
            def __init__(self):
                super().__init__(orientation="P", unit="mm", format="A4")
                self.set_auto_page_break(auto=True, margin=16)

            def header(self):
                # Bandeau supérieur
                self.set_fill_color(15, 52, 96)  # #0F3460
                self.rect(0, 0, 210, 28, "F")

                self.set_xy(12, 7)
                self.set_text_color(255, 255, 255)
                self.set_font("Helvetica", "B", 16)
                self.cell(0, 8, _safe_text("BUDGET - Relevé de transactions"), ln=1)

                self.set_xy(12, 16)
                self.set_font("Helvetica", "", 10)
                self.set_text_color(210, 224, 240)
                self.cell(0, 6, _safe_text(f"Période : {period_label}"), ln=1)

                self.ln(10)

            def footer(self):
                self.set_y(-12)
                self.set_font("Helvetica", "I", 8)
                self.set_text_color(120, 120, 120)
                now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
                self.cell(
                    0,
                    8,
                    _safe_text(f"Généré le {now_str}  •  Page {self.page_no()}/{{nb}}"),
                    align="C",
                )

        pdf = BudgetPDF()
        pdf.alias_nb_pages()
        pdf.add_page()

        # Cartes de synthèse (largeur totale = 186 mm, marge gauche = 12 mm)
        card_w = 60
        gap = 3
        y_top = pdf.get_y()
        cards = [
            ("Revenus", f"+{total_income:.2f} EUR", (22, 128, 61), (240, 253, 244)),
            ("Dépenses", f"-{total_expense:.2f} EUR", (185, 28, 28), (254, 242, 242)),
            ("Solde période", f"{balance:+.2f} EUR", (15, 52, 96), (239, 246, 255)),
        ]

        for idx, (label, val, border_rgb, bg_rgb) in enumerate(cards):
            x = 12 + idx * (card_w + gap)
            pdf.set_fill_color(*bg_rgb)
            pdf.set_draw_color(*border_rgb)
            pdf.set_line_width(0.4)
            pdf.rect(x, y_top, card_w, 18, "DF")

            pdf.set_xy(x + 3, y_top + 2.5)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.set_text_color(90, 90, 90)
            pdf.cell(card_w - 6, 4.5, _safe_text(label))

            pdf.set_xy(x + 3, y_top + 8.5)
            pdf.set_font("Helvetica", "B", 11.5)
            pdf.set_text_color(*border_rgb)
            pdf.cell(card_w - 6, 6.5, _safe_text(val))

        pdf.set_y(y_top + 25)

        if not rows:
            pdf.set_font("Helvetica", "I", 11)
            pdf.set_text_color(100, 100, 100)
            pdf.cell(0, 12, _safe_text("Aucune transaction pour cette période."), align="C")
            pdf.output(filepath)
            return True

        # En-têtes du tableau (largeur totale = 186 mm)
        col_widths = [24, 50, 78, 34]
        headers = ["Date", "Catégorie", "Description", "Montant"]

        def draw_table_header():
            pdf.set_x(12)
            pdf.set_fill_color(15, 52, 96)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", 9)
            for w, h in zip(col_widths, headers):
                align = "R" if h == "Montant" else "L"
                pdf.cell(w, 8, _safe_text(h), border=0, align=align, fill=True)
            pdf.ln()

        draw_table_header()

        for i, (date_str, t_type, category, amount, desc) in enumerate(rows):
            if pdf.get_y() > 265:
                pdf.add_page()
                draw_table_header()

            is_income = str(t_type).lower() in ("revenu", "income")
            amt = abs(float(amount or 0.0))
            amount_str = f"{'+' if is_income else '-'}{amt:.2f} EUR"
            desc_display = desc if desc else t_type

            fill = i % 2 == 1
            if fill:
                pdf.set_fill_color(248, 250, 252)

            pdf.set_x(12)
            pdf.set_draw_color(226, 232, 240)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.set_text_color(30, 41, 59)

            y_row = pdf.get_y()
            pdf.cell(col_widths[0], 7.5, _safe_text(str(date_str)[:10]), border="B", fill=fill)
            pdf.cell(col_widths[1], 7.5, _safe_text(category)[:28], border="B", fill=fill)
            pdf.cell(col_widths[2], 7.5, _safe_text(desc_display)[:46], border="B", fill=fill)

            pdf.set_font("Helvetica", "B", 8.5)
            if is_income:
                pdf.set_text_color(22, 128, 61)
            else:
                pdf.set_text_color(185, 28, 28)
            pdf.cell(col_widths[3], 7.5, _safe_text(amount_str), border="B", align="R", fill=fill)
            pdf.set_y(y_row + 7.5)

        pdf.output(filepath)
        return True
    except Exception as e:
        print(f"Erreur d'exportation PDF: {e}")
        return False
