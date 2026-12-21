"""Hareket Algılayan Güvenlik Kamerası — başlangıç uygulaması."""
import tkinter as tk
from gui import SecurityCameraApp


def main() -> None:
    root = tk.Tk()
    SecurityCameraApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
