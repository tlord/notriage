import os
import random
import tkinter as tk
from tkinter import ttk

class SplashHelper:
    """Manages reading images from splashin and splashout pools for startup/exit."""

    @staticmethod
    def show_splash(parent, folder_path, duration_ms=2500, title_text="Notriage", subtitle_text="Welcome"):
        """Displays a borderless splash card centered on the screen based on actual image dimensions."""
        splash = tk.Toplevel(parent)
        splash.overrideredirect(True)  # Remove OS title bar

        card = tk.Frame(splash, bg="#1e1e2e", highlightbackground="#45475a", highlightthickness=2)
        card.pack(fill=tk.BOTH, expand=True)

        width, height = 450, 260  # Default fallback dimensions
        image_displayed = False

        if os.path.exists(folder_path):
            valid_exts = ('.png', '.gif', '.ppm', '.pgm')
            images = [f for f in os.listdir(folder_path) if f.lower().endswith(valid_exts)]
            if images:
                chosen_img_path = os.path.join(folder_path, random.choice(images))
                try:
                    img = tk.PhotoImage(file=chosen_img_path)
                    width = img.width()
                    height = img.height()

                    img_label = tk.Label(card, image=img, bg="#1e1e2e")
                    img_label.image = img
                    img_label.pack(expand=True, fill=tk.BOTH)
                    image_displayed = True
                except Exception:
                    image_displayed = False


        total_screen_w = splash.winfo_screenwidth()
        screen_h = splash.winfo_screenheight()

        # If you have two monitors side-by-side, the total width is doubled.
        # This math checks if the total width is very wide, and if so,
        # cuts it in half so the splash screen lands on just one monitor.
        single_screen_w = total_screen_w // 2 if total_screen_w > 2560 else total_screen_w

        x = (single_screen_w - width) // 2
        y = (screen_h - height) // 2

        # screen_w = splash.winfo_screenwidth()
        # screen_h = splash.winfo_screenheight()



        x = (screen_w - width) // 2
        y = (screen_h - height) // 2
        splash.geometry(f"{width}x{height}+{x}+{y}")
        # splash.geometry(f"{width}x{height}+{x}+{y}")

        if not image_displayed:
            t_lbl = tk.Label(card, text=title_text, font=("Helvetica", 22, "bold"), fg="#cba6f7", bg="#1e1e2e")
            t_lbl.pack(expand=True, pady=(30, 5))

            sub_lbl = tk.Label(card, text=subtitle_text, font=("Helvetica", 11, "italic"), fg="#a6adc8", bg="#1e1e2e")
            sub_lbl.pack(expand=True, pady=(0, 30))

        splash.update()
        return splash
