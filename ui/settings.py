import flet as ft
import os
import shutil
from datetime import datetime
from core.database import get_setting, set_setting, DB_PATH
from core.utils import get_icon, create_option, get_export_directory

class SettingsView(ft.Column):
    def __init__(self):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=15)

        current_theme = get_setting("appearance", "System")

        self.theme_dropdown = ft.Dropdown(
            label="Thème de l'application",
            value=current_theme,
            options=[
                create_option("System", "Système"),
                create_option("Dark", "Sombre"),
                create_option("Light", "Clair"),
            ],
        )
        self.theme_dropdown.on_change = self.change_theme

        self.status_text = ft.Text("", color="green", weight=ft.FontWeight.BOLD)
        
        self.save_file_picker = ft.FilePicker(on_result=self.on_save_file_result)
        self.pick_file_picker = ft.FilePicker(on_result=self.on_restore_file_result)

        self.controls = [
            ft.Row(
                [
                    ft.Icon(get_icon("SETTINGS"), size=24),
                    ft.Text("⚙️ Paramètres", size=22, weight=ft.FontWeight.BOLD),
                ]
            ),
            ft.Divider(),
            ft.Card(
                content=ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("Apparence", size=16, weight=ft.FontWeight.BOLD),
                            self.theme_dropdown,
                            self.status_text,
                        ],
                        spacing=10
                    ),
                    padding=15
                )
            ),
            ft.Card(
                content=ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("Sauvegarde & Restauration", size=16, weight=ft.FontWeight.BOLD),
                            ft.Text("Exporter ou restaurer votre base de données SQLite.", size=12, color="grey"),
                            ft.Column(
                                [
                                    ft.ElevatedButton("Sauvegarder BDD", icon=get_icon("SAVE"), on_click=self.backup_database),
                                    ft.OutlinedButton("Restaurer via Explorateur", icon=get_icon("RESTORE"), on_click=self.restore_database),
                                    ft.TextButton("Restaurer depuis les sauvegardes", icon=get_icon("FOLDER"), on_click=self.open_local_restore_dialog),
                                ],
                                spacing=8
                            )
                        ],
                        spacing=10
                    ),
                    padding=15
                )
            ),
            ft.Card(
                content=ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("Informations", size=16, weight=ft.FontWeight.BOLD),
                            ft.Text("Application BUDGET v1.0", size=13),
                            ft.Text("Développé avec Flet & Python", size=12, color="grey"),
                        ],
                        spacing=5
                    ),
                    padding=15
                )
            )
        ]

    def did_mount(self):
        if self.page:
            self.page.overlay.extend([self.save_file_picker, self.pick_file_picker])
            self.page.update()

    def backup_database(self, e):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"budget_backup_{timestamp}.db"
        
        target_dir = get_export_directory()
        target_path = os.path.join(target_dir, filename)

        try:
            self._safe_copy(DB_PATH, target_path)
            self.show_toast(f"Sauvegarde réussie : BUDGET_Exports/{filename}")
        except Exception as ex:
            self.show_toast(f"Erreur de sauvegarde : {ex}")

    def on_save_file_result(self, e: ft.FilePickerResultEvent):
        if e.path:
            try:
                self._safe_copy(DB_PATH, e.path)
                self.show_toast("Sauvegarde enregistrée avec succès !")
            except Exception as ex:
                self.show_toast(f"Erreur : {ex}")

    def restore_database(self, e):
        try:
            self.pick_file_picker.pick_files(
                dialog_title="Sélectionner la sauvegarde à restaurer"
            )
        except Exception:
            self.open_local_restore_dialog(e)

    def open_local_restore_dialog(self, e):
        """Recherche les sauvegardes dans BUDGET_Exports ET dans le dossier Downloads d'origine."""
        export_path = get_export_directory()
        parent_downloads = os.path.dirname(export_path)

        all_files = []
        for folder in [export_path, parent_downloads]:
            if os.path.exists(folder):
                for f in os.listdir(folder):
                    if (f.endswith(".db") or f.endswith(".txt")) and "budget" in f.lower():
                        full_p = os.path.join(folder, f)
                        all_files.append((f, full_p))

        if not all_files:
            self.show_toast("Aucune sauvegarde (.db) trouvée.")
            return

        files_listview = ft.ListView(spacing=5, height=220)

        def close_dlg(e_close=None):
            dialog.open = False
            self.page.update()

        def select_file(path_to_restore):
            if self._apply_restore(path_to_restore):
                close_dlg()

        all_files.sort(key=lambda x: os.path.getmtime(x[1]), reverse=True)

        for fname, fpath in all_files:
            folder_name = os.path.basename(os.path.dirname(fpath))
            files_listview.controls.append(
                ft.ListTile(
                    title=ft.Text(fname, size=13, weight=ft.FontWeight.BOLD),
                    subtitle=ft.Text(f"Dossier : {folder_name}", size=10, color="grey"),
                    leading=ft.Icon(get_icon("STORAGE")),
                    on_click=lambda e, p=fpath: select_file(p)
                )
            )

        dialog = ft.AlertDialog(
            title=ft.Text("Choisir une sauvegarde"),
            content=files_listview,
            actions=[ft.TextButton("Annuler", on_click=close_dlg)]
        )

        self.page.overlay.append(dialog)
        dialog.open = True
        self.page.update()

    def on_restore_file_result(self, e: ft.FilePickerResultEvent):
        if e.files and len(e.files) > 0:
            selected_file = e.files[0].path
            if selected_file:
                self._apply_restore(selected_file)

    def _apply_restore(self, file_path):
        """Valide l'en-tête SQLite et restaure le fichier."""
        if not self._is_valid_sqlite(file_path):
            self.show_toast("Fichier invalide : Pas une base de données SQLite.")
            return False

        try:
            self._safe_copy(file_path, DB_PATH)
            self.show_toast("BDD restaurée avec succès ! Relancez l'application.")
            return True
        except Exception as ex:
            self.show_toast(f"Erreur de restauration : {ex}")
            return False

    def _is_valid_sqlite(self, file_path):
        """Vérifie si les 16 premiers octets correspondent au header SQLite."""
        try:
            with open(file_path, 'rb') as f:
                header = f.read(16)
                return header.startswith(b"SQLite format 3")
        except Exception:
            return False

    def _safe_copy(self, src, dst):
        """Copie binaire par flux pour éviter les erreurs d'autorisations (Errno 13) sous Android."""
        with open(src, 'rb') as fsrc:
            with open(dst, 'wb') as fdst:
                shutil.copyfileobj(fsrc, fdst)

    def show_toast(self, msg):
        snack = ft.SnackBar(ft.Text(msg))
        self.page.overlay.append(snack)
        snack.open = True
        self.page.update()

    def change_theme(self, e):
        selected = self.theme_dropdown.value
        set_setting("appearance", selected)

        if self.page:
            if selected.lower() == "dark":
                self.page.theme_mode = ft.ThemeMode.DARK
            elif selected.lower() == "light":
                self.page.theme_mode = ft.ThemeMode.LIGHT
            else:
                self.page.theme_mode = ft.ThemeMode.SYSTEM
            
            self.status_text.value = "Paramètres enregistrés !"
            self.page.update()