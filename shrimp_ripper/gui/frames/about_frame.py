import customtkinter as ctk
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY


class AboutFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        title = ctk.CTkLabel(
            self,
            text="About Shrimp Ripper",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=COLORS["text_body"],
        )
        title.pack(pady=(0, 20), anchor="w")

        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=20,
        )
        card.pack(expand=True, fill="both", pady=(0, 20))

        content = """
            Programmers have this weird tendency to transform into troglodytes the moment a hard problem is presented. 
            You will crane your neck forward press your pimply face to the screen and stare at your code or some results hoping to gain some deeper insight. 
            The only thing you gain is a messed up neck and a quasimodo like appearance. 
            This program will recognise you messing up your neck and give you a warning and a way to track your progress. 
            
            Created using Google mediapipe pose model and glued together by Mike Loomans. 
            """

        self.about_textbox = ctk.CTkTextbox(
            card,
            fg_color="transparent",
            text_color=COLORS["text_body"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
            wrap="word",
            scrollbar_button_color=COLORS["accent"],
            scrollbar_button_hover_color=COLORS["accent_hover"],
        )
        self.about_textbox.pack(expand=True, fill="both", padx=30, pady=30)
        self.about_textbox.insert("0.0", content)
        self.about_textbox.configure(state="disabled")
