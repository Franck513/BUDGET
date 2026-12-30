import csv
from core.database import get_connection


def export_transactions_to_excel(
    filepath: str,
    year: str | None = None,
    month: str | None = None,
    search: str = "",
) -> bool:
    """Exporte les transactions filtrées (année, mois, recherche) dans un CSV compatible Excel."""
    try:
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

        query += " ORDER BY date DESC, id DESC"

        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            rows = cursor.fetchall()

        # Encodage utf-8-sig pour assurer la prise en charge des accents dans Excel
        with open(filepath, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["Date", "Type", "Catégorie", "Montant (€)", "Description"])
            for row in rows:
                amount_val = float(row[3] or 0.0)
                writer.writerow([
                    row[0],
                    row[1],
                    row[2],
                    f"{amount_val:.2f}".replace(".", ","),
                    row[4] or "",
                ])
        return True
    except Exception as e:
        print(f"Erreur d'exportation Excel: {e}")
        return False
