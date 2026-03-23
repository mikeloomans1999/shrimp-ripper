from shrimp_ripper.gui.app import ShrimpRipperApp


def main():
    app = ShrimpRipperApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
