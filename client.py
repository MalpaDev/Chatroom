"""
client.py
Clients can:
- Join and create chatrooms
- Send messages 
- Other commands include leave, list (lists all rooms), who (who is in this room) 
- View timestamps and time is synchronized
- Thread-safe GUI updates and clean shutdown
"""
import socket
import threading
import json
import tkinter as tk
from tkinter import simpledialog, scrolledtext, messagebox
from datetime import datetime, timedelta
import random
import sys

SERVER_HOST = "localhost"
SERVER_PORT = 5000
BUFFER_SIZE = 4096
SYNC_INTERVAL = 10   # seconds (automatic time sync interval)

class ChatClientGUI:
    def __init__(self, root, username = None):
        self.root = root
        self.username = username

        # Networking
        self.sock = None
        self.send_lock = threading.Lock()
        self.receiver_thread = None
        self.recv_buffer = b""
        self.running = False       # set True after successful connect

        # Local (drifting) clock
        self.local_clock = datetime.now()
        self.time_request_sent = None

        # UI SETUP
        root.title("Chat Client")
        # Chat display area
        self.chat_box = scrolledtext.ScrolledText(root, wrap = tk.WORD, state = "disabled", height = 20, width = 70)
        self.chat_box.grid(row = 0, column = 0, columnspan = 4, padx = 5, pady = 5)

        # Digital clock label
        self.clock_label = tk.Label(root, text = "Local Clock: --:--:--", font = ("Segoe UI", 10))
        self.clock_label.grid(row = 0, column = 4, padx = 10, pady = 5)

        # Room entry + Join button
        tk.Label(root, text = "Room:").grid(row = 1, column = 0, sticky = "e")
        self.room_entry = tk.Entry(root, width = 30)
        self.room_entry.grid(row = 1, column = 1)
        tk.Button(root, text = "Join", command = self.join_room).grid(row = 1, column = 2)

        # Message entry + Send button
        self.msg_entry = tk.Entry(root, width = 50)
        self.msg_entry.grid(row = 2, column = 0, columnspan = 3, padx = 5, pady = 5)
        tk.Button(root, text = "Send", command = self.send_message).grid(row = 2, column = 3)

        # Command buttons
        tk.Button(root, text = "List Rooms", command = self.list_rooms).grid(row = 3, column = 0)
        tk.Button(root, text = "Who In Room", command = self.who_in_room).grid(row = 3, column = 1)
        tk.Button(root, text = "Leave Room", command = self.leave_room).grid(row = 3, column = 2)
        tk.Button(root, text = "Quit", command = self.on_quit).grid(row = 3, column = 3)

        # Clock buttons
        tk.Button(root, text = "Drift Clock", command = self.random_drift).grid(row = 4, column = 0)
        tk.Button(root, text = "Sync Clock", command = self.sync_clock).grid(row = 4, column = 1)

        # Start local clock ticking and updating label
        self.root.after(1000, self.tick_local_clock)
        self.root.after(500, self.update_clock_label)

        # Start automatic synchronization timer
        self.root.after(SYNC_INTERVAL * 1000, self.auto_sync)

        # Ensure we close sockets on window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_quit)


    # NETWORKING
    # create socket and connect to server
    def connect_to_server(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((SERVER_HOST, SERVER_PORT))
        except Exception as e:
            messagebox.showerror("Connection Error", f"Could not connect to server:\n{e}")
            return False

        self.send_json({"type": "intro", "username": self.username})
        self.running = True
        return True
    # start background thread that recieves messages
    def start_receiver(self):
        if not self.sock or not self.running:
            return
        self.receiver_thread = threading.Thread(target=self.receive_loop, daemon=True)
        self.receiver_thread.start()
    # background recieve loop. parses json messages
    def receive_loop(self):
        if not self.sock:
            return False
        try:
            while self.running:
                chunk = self.sock.recv(BUFFER_SIZE)
                if not chunk:
                    # server closed connection
                    print("[!] Server disconnected.")
                    self.schedule_gui(self.append_text, "[!] Server disconnected.")
                    break

                self.recv_buffer += chunk
                while b"\n" in self.recv_buffer:
                    line, self.recv_buffer = self.recv_buffer.split(b"\n", 1)
                    try:
                        obj = json.loads(line.decode(errors="ignore"))
                    except json.JSONDecodeError:
                        # ignore
                        continue
                    # handle incoming message in main thread to be safe for GUI operations
                    self.schedule_gui(self.handle_server_message, obj)
        except Exception as e:
            print(f"[ERROR] Receiver exception: {e}")
            self.schedule_gui(self.append_text, f"[ERROR] Receiver exception: {e}")
        finally:
            # cleanup
            self.running = False
            self.close_socket()

    def send_json(self, obj):
        if not self.sock:
            return False
        try:
            raw = (json.dumps(obj) + "\n").encode()
            with self.send_lock:
                self.sock.sendall(raw)
            return True
        except Exception as e:
            print(f"[ERROR] Could not send: {e}")
            return False


    # COMMANDS / UI ACTIONS
    # send chat message
    def send_message(self):
        text = self.msg_entry.get().strip()
        if not text:
            return
        success = self.send_json({"type": "msg", "message": text})
        if not success:
            self.append_text("[ERROR] Failed to send message.")
        self.msg_entry.delete(0, tk.END)

    def join_room(self):
        room = self.room_entry.get().strip()
        if not room:
            messagebox.showwarning("Missing Room", "Enter a room name first.")
            return
        self.send_json({"type": "join", "room": room})

    def leave_room(self):
        self.send_json({"type": "leave"})

    def list_rooms(self):
        self.send_json({"type": "list"})

    def who_in_room(self):
        self.send_json({"type": "who"})

    def on_quit(self):
        try:
            if self.running:
                self.send_json({"type": "disconnect"})
        except Exception:
            pass
        self.running = False
        self.close_socket()
        try:
            self.root.destroy()
        except Exception:
            pass

    # CLOCK DRIFT + CHRISTIAN SYNC
    def random_drift(self):
        drift_amount = random.randint(1, 300)  # 1s to 5min
        self.local_clock += timedelta(seconds = drift_amount)
        print(f"[CLOCK] Drifted +{drift_amount} seconds.")
    # request server time and records t0 for RTT calc
    def sync_clock(self):
        self.time_request_sent = datetime.now()
        sent = self.send_json({"type": "time_request"})
        if sent:
            print("[CLOCK] Sync requested...")
        else:
            print("[CLOCK] Sync request failed (not connected).")

    def auto_sync(self):
        if self.running:
            self.sync_clock()
            self.root.after(SYNC_INTERVAL * 1000, self.auto_sync)

    def tick_local_clock(self):
        self.local_clock += timedelta(seconds = 1)
        # schedule next tick
        self.root.after(1000, self.tick_local_clock)
    # update digital clock
    def update_clock_label(self):
        try:
            now_str = self.local_clock.strftime("%H:%M:%S")
        except Exception:
            now_str = "--:--:--"
        self.clock_label.config(text=f"Local Clock: {now_str}")
        self.root.after(500, self.update_clock_label)

    # GUI HELPERS
    # schedules a function to run asap
    # this is used to make tkinter thread safe or at least safer
    def schedule_gui(self, func, *args, **kwargs):
        try:
            self.root.after(0, func, *args, **kwargs)
        except Exception:
            try:
                func(*args, **kwargs)
            except Exception as e:
                print(f"[ERROR] schedule_gui fallback failed: {e}")

    def append_text(self, text):
        self.chat_box.config(state="normal")
        self.chat_box.insert(tk.END, text + "\n")
        self.chat_box.see(tk.END)
        self.chat_box.config(state="disabled")

    # SERVER MESSAGE HANDLER
    # handles the structered json messages from server
    def handle_server_message(self, obj):
        t = obj.get("type")

        if t == "ok":
            self.append_text(f"[OK] {obj.get('message')}")

        elif t == "error":
            self.append_text(f"[ERROR] {obj.get('message')}")

        elif t == "system":
            # system messages contain 'time' and 'message'
            self.append_text(f"[{obj.get('time')}] [SYSTEM] {obj.get('message')}")

        elif t == "message":
            # regular chat message
            self.append_text(f"[{obj.get('time')}] [{obj.get('username')}] {obj.get('message')}")

        elif t == "list":
            rooms = obj.get("rooms", [])
            self.append_text("Available rooms:")
            for r in rooms:
                self.append_text(f" - {r}")

        elif t == "who":
            self.append_text(f"Users in {obj.get('room')}:")
            for u in obj.get("users", []):
                self.append_text(f" - {u}")

        elif t == "time_reply":
            # Cristian's algorithm = server_time + RTT/2
            try:
                server_time = datetime.fromisoformat(obj.get("server_time"))
                t0 = self.time_request_sent
                t1 = datetime.now()

                delay = (t1 - t0) / 2
                corrected = server_time + delay

                # update local clock to corrected time
                self.local_clock = corrected
                print(f"[CLOCK] Synced → {corrected.strftime('%H:%M:%S')} (RTT={t1 - t0})")
            except Exception as e:
                print(f"[CLOCK] Sync error: {e}")

        else:
            self.append_text(f"[RAW] {obj}")


    # CLEANUP
    def close_socket(self):
        if self.sock:
                try:
                    self.sock.close()
                except Exception:
                    pass
                self.sock = None

# MAIN
def main():
    passed_username = sys.argv[1] if len(sys.argv) >= 2 else None

    root = tk.Tk()
    app = ChatClientGUI(root, username = passed_username)
    # If username not provided, prompt here
    if not app.username:
        app.username = simpledialog.askstring("Username", "Enter your username:")
        if not app.username:
            app.username = "Anonymous"
    
    # Connect and start receiver; if connect fails, exit GUI
    if not app.connect_to_server():
        root.destroy()
        return
    
    app.start_receiver()
    root.mainloop()

if __name__ == "__main__":
    main()