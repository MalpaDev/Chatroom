"""
main.py
Launcher GUI for the chat system.
Features:
- Start / Stop server 
- Launch multiple client windows
"""
from __future__ import annotations
import tkinter as tk
from tkinter import messagebox
import subprocess
import sys
import os
import signal
from pathlib import Path
from typing import Optional

# Names of the scripts
SERVER_SCRIPT = "server.py"
CLIENT_SCRIPT = "client.py"


class LauncherGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Chat System Launcher")
        self.server_process = None

        # UI
        tk.Label(root, text = "Chat System Launcher", font = ("Segoe UI", 14, "bold")).pack(pady = 10)

        self.btn_start = tk.Button(root, text = "Start Server", width = 20, command = self.start_server)
        self.btn_start.pack(pady = 5)

        self.btn_stop = tk.Button(root, text = "Stop Server", width = 20, command = self.stop_server, state = tk.DISABLED)
        self.btn_stop.pack(pady = 5)

        tk.Label(root, text="Launch Client", font = ("Segoe UI", 12, "bold")).pack(pady = 10)

        self.username_entry = tk.Entry(root, width = 30)
        self.username_entry.pack(pady = 5)
        self.username_entry.insert(0, "username")

        tk.Button(root, text = "Open Client Window", width = 20, command = self.launch_client).pack(pady = 5)

        tk.Button(root, text = "Exit Launcher", width = 20, command = self.close_launcher).pack(pady = 20)

        # Ensure we stop server when closing the launcher window
        self.root.protocol("WM_DELETE_WINDOW", self.close_launcher)

    # enable/disable start, stop server buttons based on running state
    def _set_server_buttons(self, running):
        self.btn_start.config(state = tk.DISABLED if running else tk.NORMAL)
        self.btn_stop.config(state = tk.NORMAL if running else tk.DISABLED)

    # SERVER CONTROLS
    def start_server(self):
        if self.server_process is not None and self.server_process.poll() is None:
            print("Server is already running.")
            return

        try:
            # Run server
            self.server_process = subprocess.Popen([sys.executable, SERVER_SCRIPT])
            self._set_server_buttons(True)
        except Exception as e:
            messagebox.showerror("Error Starting Server", str(e))
            self.server_process = None
            self._set_server_buttons(False)

    def stop_server(self):
        if not self.server_process:
            print("Server is not running.")
            self._set_server_buttons(False)
            return
        
        # If process already exited, clean up
        if self.server_process.poll() is not None:
            print("Server process has already stopped.")
            self.server_process = None
            self._set_server_buttons(False)
            return

        try:
            if sys.platform.startswith("win"):
                # terminate() is appropriate on Windows
                self.server_process.terminate()
            else:
                # send SIGTERM on Unix-like systems
                self.server_process.send_signal(signal.SIGTERM)
            print("[Launcher] Sent stop signal to server.")
        except Exception as e:
            print(f"[Launcher] Error stopping server: {e}")

        # Don't block the GUI: just mark as stopped and let OS/child cleanup happen
        self.server_process = None
        self._set_server_buttons(False)

    # CLIENT CONTROL
    def launch_client(self):
        username = self.username_entry.get().strip()
        if not username:
            messagebox.showwarning("Missing Username", "Please enter a username.")
            return

        try:
            subprocess.Popen([sys.executable, CLIENT_SCRIPT, username])
            print(f"[Launcher] Launched client '{username}'")
        except Exception as e:
            messagebox.showerror("Error Launching Client", str(e))

    # EXIT / CLEANUP
    def close_launcher(self):
        if self.server_process:
            # best-effort stop
            self.stop_server()
        try:
            self.root.destroy()
        except Exception:
            pass

def main():
    root = tk.Tk()
    root.geometry("320x300")
    app = LauncherGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()