"""Started by "Start AFK Echo (Windows)" (or run `python3 AFKEcho.pyw`)."""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    from afkecho.gui import main
except Exception:
    # Without a console nobody would see this, so write it down and show it.
    err = traceback.format_exc()
    try:
        with open(os.path.join(HERE, "afkecho-error.log"), "w", encoding="utf-8") as f:
            f.write(err)
    except OSError:
        pass
    try:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror("AFK Echo", "AFK Echo could not start:\n\n" + err[-1500:])
    except Exception:
        print(err)
    sys.exit(1)

main()
