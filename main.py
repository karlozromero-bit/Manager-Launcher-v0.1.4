import tkinter as tk
from gui import LarpManagerGUI


def main():
    root = tk.Tk()
    app = LarpManagerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()