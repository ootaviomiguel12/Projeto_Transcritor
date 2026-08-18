import tkinter as tk

from src.ui.app import TranscritorApp


def main():
    root = tk.Tk()

    TranscritorApp(root)

    root.mainloop()


if __name__ == "__main__":
    main()