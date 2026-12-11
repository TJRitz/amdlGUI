"""
setup_dialog.py
First-run setup and sign-in modal:
- Apple ID login and password entry
- Region (storefront) selection
- Interactive wrapper-lite sign-in with 2FA code submission
"""

import subprocess
import threading
from typing import Callable

import customtkinter as ctk
from components import ensure_executable
from config import CREATE_NO_WINDOW, IS_WIN, WRAPPER_DIR, WRAPPER_EXE
from services import cleanup_wrapper_processes, kill_process_tree

from config import (
    ACCENT_COLOR,
    ACCENT_HOVER,
    BG_COLOR,
    CARD_2_COLOR,
    CARD_COLOR,
    GREEN_COLOR,
    MUTED_TEXT,
    RED_COLOR,
    STOREFRONTS,
    TEXT_COLOR,
    WRAPPER_DIR,
    WRAPPER_EXE,
    YELLOW_COLOR,
    CREATE_NO_WINDOW,
    IS_WIN
)
from settings_manager import load_settings, save_settings


class SetupDialog(ctk.CTkToplevel):
    """Setup modal: Apple ID, region and sign-in with 2FA."""

    def __init__(
        self,
        parent,
        current_settings: dict,
        on_complete_callback: Callable[[], None],
    ):
        super().__init__(parent)
        self.parent_app = parent
        self.on_complete = on_complete_callback
        self.login_process: subprocess.Popen | None = None

        self.title("Apple Music Downloader Setup")
        self.geometry("520x590")
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)

        # Делаем окно модальным поверх главного
        self.transient(parent)
        self.after(50, self._safe_grab)

        self.build_ui(current_settings)
        self.protocol("WM_DELETE_WINDOW", self.on_close_dialog)

    def _safe_grab(self):
        try:
            self.grab_set()
        except Exception:
            pass

    def destroy(self):
        kill_process_tree(self.login_process)
        self.login_process = None
        cleanup_wrapper_processes()
        super().destroy()
    def build_ui(self, settings: dict):
        container = ctk.CTkFrame(self, fg_color=CARD_COLOR, corner_radius=18)
        container.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(
            container,
            text="Account setup",
            font=("Segoe UI", 20, "bold"),
            text_color=TEXT_COLOR,
        ).pack(anchor="w", padx=20, pady=(18, 4))

        ctk.CTkLabel(
            container,
            text=(
                "Enter your account details and Apple Music subscription region.\n"
                "The data will be saved in the internal folder and will not be asked again."
            ),
            font=("Segoe UI", 11),
            text_color=MUTED_TEXT,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 14))

        # Email (Apple ID)
        ctk.CTkLabel(
            container,
            text="Apple ID (Email):",
            font=("Segoe UI", 12, "bold"),
            text_color=TEXT_COLOR,
        ).pack(anchor="w", padx=20, pady=(4, 4))

        self.email_var = ctk.StringVar(value=settings.get("email", ""))
        self.email_entry = ctk.CTkEntry(
            container,
            textvariable=self.email_var,
            placeholder_text="example@icloud.com",
            height=38,
            corner_radius=10,
            fg_color=CARD_2_COLOR,
            border_color="#2a2a3a",
        )
        self.email_entry.pack(fill="x", padx=20, pady=(0, 10))

        # Пароль
        ctk.CTkLabel(
            container,
            text="Apple ID password:",
            font=("Segoe UI", 12, "bold"),
            text_color=TEXT_COLOR,
        ).pack(anchor="w", padx=20, pady=(0, 4))

        self.pass_var = ctk.StringVar(value=settings.get("password", ""))
        self.pass_entry = ctk.CTkEntry(
            container,
            textvariable=self.pass_var,
            placeholder_text="••••••••••••",
            show="•",
            height=38,
            corner_radius=10,
            fg_color=CARD_2_COLOR,
            border_color="#2a2a3a",
        )
        self.pass_entry.pack(fill="x", padx=20, pady=(0, 10))

        # Выбор региона (Storefront)
        ctk.CTkLabel(
            container,
            text="Subscription region (Storefront):",
            font=("Segoe UI", 12, "bold"),
            text_color=TEXT_COLOR,
        ).pack(anchor="w", padx=20, pady=(0, 4))

        current_sf = settings.get("storefront", "us")
        display_values = list(STOREFRONTS.values())
        default_display = STOREFRONTS.get(current_sf, STOREFRONTS["us"])

        self.region_var = ctk.StringVar(value=default_display)
        self.region_menu = ctk.CTkOptionMenu(
            container,
            values=display_values,
            variable=self.region_var,
            height=38,
            corner_radius=10,
            fg_color=CARD_2_COLOR,
            button_color=ACCENT_COLOR,
            button_hover_color=ACCENT_HOVER,
        )
        self.region_menu.pack(fill="x", padx=20, pady=(0, 14))

        # Блок двухфакторной аутентификации (2FA)
        tfa_frame = ctk.CTkFrame(container, fg_color=CARD_2_COLOR, corner_radius=12)
        tfa_frame.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            tfa_frame,
            text="2FA code (if requested at sign-in):",
            font=("Segoe UI", 11, "bold"),
            text_color=TEXT_COLOR,
        ).pack(anchor="w", padx=12, pady=(8, 4))

        tfa_row = ctk.CTkFrame(tfa_frame, fg_color="transparent")
        tfa_row.pack(fill="x", padx=12, pady=(0, 10))

        self.tfa_var = ctk.StringVar()
        self.tfa_entry = ctk.CTkEntry(
            tfa_row,
            textvariable=self.tfa_var,
            placeholder_text="6-digit code",
            height=34,
            corner_radius=8,
            fg_color=BG_COLOR,
            border_color="#2a2a3a",
        )
        self.tfa_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.tfa_entry.bind("<Return>", lambda e: self.send_2fa_code())

        self.tfa_btn = ctk.CTkButton(
            tfa_row,
            text="Send 2FA",
            width=120,
            height=34,
            corner_radius=8,
            fg_color=ACCENT_COLOR,
            hover_color=ACCENT_HOVER,
            font=("Segoe UI", 11, "bold"),
            command=self.send_2fa_code,
        )
        self.tfa_btn.pack(side="left")

        # Текст состояния
        self.status_lbl = ctk.CTkLabel(
            container,
            text="Ready to save",
            font=("Segoe UI", 11),
            text_color=MUTED_TEXT,
        )
        self.status_lbl.pack(anchor="w", padx=20, pady=(0, 8))

        # Кнопки действий
        btn_row = ctk.CTkFrame(container, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(4, 16))

        self.login_btn = ctk.CTkButton(
            btn_row,
            text="Sign in to Apple ID",
            height=40,
            corner_radius=10,
            fg_color=CARD_2_COLOR,
            hover_color="#262636",
            border_width=1,
            border_color="#2a2a3a",
            font=("Segoe UI", 11, "bold"),
            command=self.run_interactive_login,
        )
        self.login_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))

        self.save_btn = ctk.CTkButton(
            btn_row,
            text="Save and continue",
            height=40,
            corner_radius=10,
            fg_color=GREEN_COLOR,
            hover_color="#2fc184",
            text_color="#08130f",
            font=("Segoe UI", 12, "bold"),
            command=self.save_and_finish,
        )
        self.save_btn.pack(side="left", expand=True, fill="x", padx=(6, 0))

    def get_selected_storefront_code(self) -> str:
        selected_label = self.region_var.get()
        for code, label in STOREFRONTS.items():
            if label == selected_label:
                return code
        return "us"

    def validate_inputs(self) -> tuple[str, str, str] | None:
        email = self.email_var.get().strip()
        password = self.pass_var.get()
        storefront = self.get_selected_storefront_code()

        if not email or "@" not in email:
            self.status_lbl.configure(text="Enter a valid Apple ID (Email)", text_color=RED_COLOR)
            return None
        if not password:
            self.status_lbl.configure(text="Enter your Apple ID password", text_color=RED_COLOR)
            return None
        return email, password, storefront

    def run_interactive_login(self):
        validated = self.validate_inputs()
        if not validated:
            return
        email, password, storefront = validated
        save_settings(email, password, storefront, logged_in=False)

        if not WRAPPER_EXE.exists():
            self.status_lbl.configure(
                text=f"{WRAPPER_EXE.name} not found in the internal folder!", text_color=RED_COLOR
            )
            return

        # Если предыдущая попытка входа ещё висит — принудительно завершаем её
        kill_process_tree(getattr(self, "login_process", None))
        self.login_process = None
        ensure_executable(WRAPPER_EXE)

        creds = f"{email}:{password}"
        self.status_lbl.configure(
            text="Signing in... Watch the log or enter the 2FA code above.",
            text_color=YELLOW_COLOR,
        )
        self.parent_app.log("Apple ID sign-in started...")

        def _login_worker():
            popen_kwargs: dict = {
                "cwd": str(WRAPPER_DIR),
                "stdin": subprocess.PIPE,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
            }
            if IS_WIN:
                popen_kwargs["creationflags"] = CREATE_NO_WINDOW
            else:
                popen_kwargs["start_new_session"] = True

            try:
                self.login_process = subprocess.Popen(
                    [str(WRAPPER_EXE), "--login", creds],
                    **popen_kwargs,
                )
                if self.login_process.stdout:
                    for line in self.login_process.stdout:
                        clean_line = line.rstrip()
                        self.parent_app.log(f"[Auth] {clean_line}")
                        if "2fa" in clean_line.lower() or "code" in clean_line.lower():
                            self.after(
                                0,
                                lambda: self.status_lbl.configure(
                                    text="A 2FA code is required! Enter it in the field above and click Send.",
                                    text_color=YELLOW_COLOR,
                                ),
                            )

                self.login_process.wait()
                if self.login_process.returncode == 0:
                    self.after(
                        0,
                        lambda: self.status_lbl.configure(
                            text="Sign-in successful! Click Save and continue.",
                            text_color=GREEN_COLOR,
                        ),
                    )
                else:
                    self.after(
                        0,
                        lambda: self.status_lbl.configure(
                            text="Sign-in process finished. Check the main window log.",
                            text_color=MUTED_TEXT,
                        ),
                    )
            except OSError as err:
                err_msg = str(err)
                self.after(
                    0,
                    lambda msg=err_msg: self.status_lbl.configure(
                        text=f"Launch error: {msg}", text_color=RED_COLOR
                    ),
                )
            finally:
                kill_process_tree(self.login_process)
                self.login_process = None

        threading.Thread(target=_login_worker, daemon=True).start()

    def send_2fa_code(self):
        code = self.tfa_var.get().strip()
        if not code:
            self.status_lbl.configure(text="Enter the 6-digit 2FA code", text_color=RED_COLOR)
            return

        if self.login_process and self.login_process.poll() is None and self.login_process.stdin:
            try:
                self.login_process.stdin.write(code + "\n")
                self.login_process.stdin.flush()
                self.status_lbl.configure(
                    text="2FA code sent! Waiting for confirmation...",
                    text_color=GREEN_COLOR,
                )
                self.tfa_var.set("")
            except OSError as err:
                self.status_lbl.configure(
                    text=f"Error sending code: {err}",
                    text_color=RED_COLOR,
                )
        else:
            self.status_lbl.configure(
                text="Sign-in process is not active. Click Sign in to Apple ID first.",
                text_color=YELLOW_COLOR,
            )

    def save_and_finish(self):
        validated = self.validate_inputs()
        if not validated:
            return
        email, password, storefront = validated
        save_settings(email, password, storefront, logged_in=True)
        self.grab_release()
        self.destroy()
        self.on_complete()

    def on_close_dialog(self):
        if load_settings().get("setup_complete"):
            self.grab_release()
            self.destroy()
        else:
            self.parent_app.on_close()