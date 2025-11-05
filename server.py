"""
server.py
threaded chatroom server with rooms, usernames and Cristian time replies.
"""
import socket
import threading
import json
from datetime import datetime
from typing import Optional

HOST = "localhost"
PORT = 5000
BUFFER_SIZE = 4096
TIME_FORMAT = "%H:%M:%S"

rooms: dict[str, list[socket.socket]] = {}      # room_name -> [client_socket, ...]
client_rooms: dict[socket.socket, str] = {}     # client_socket -> room_name
usernames: dict[socket.socket, str] = {}        # client_socket -> username

state_lock = threading.Lock()

# HELPERS
# returns current time
def timestamp():
    return datetime.now().strftime(TIME_FORMAT)

# sends json object
def send_json(sock, obj):
    try:
        raw = (json.dumps(obj) + "\n").encode()
        sock.sendall(raw)
        return True
    except (BrokenPipeError, ConnectionResetError, OSError) as e:
        # caller will handle cleaning up the dead socket
        print(f"[WARN] send_json failed to {sock.getpeername() if sock.fileno() != -1 else '<closed>'}: {e}")
        return False
    except Exception as e:
        print(f"[ERROR] unexpected send_json error: {e}")
        return False

# broadcasts a json object to all clients in a room
# cleans up dead clients if send fails
def broadcast(room, obj):
    with state_lock:
        clients = list(rooms.get(room, []))

    raw = (json.dumps(obj) + "\n").encode()

    for sock in clients:
        try:
            sock.sendall(raw)
        except Exception as e:
            print(f"[WARN] broadcast: failed to send to {sock}, removing: {e}")
            # Clean up this dead client
            remove_client(sock, broadcast_disconnect=False)

# remove a client from all server states
def remove_client(sock, broadcast_disconnect = True):
    # capture username and room before deleting
    with state_lock:
        name = usernames.get(sock)
        room = client_rooms.get(sock)
    
    if room and sock in rooms.get(room, []):
        with state_lock:
            try:
                rooms[room].remove(sock)
            except ValueError:
                pass

        if broadcast_disconnect and name:
            broadcast(room, {
                "type": "system",
                "time": timestamp(),
                "message": f"{name} disconnected."})

    # remove from dictionaries
    with state_lock:
        usernames.pop(sock, None)
        client_rooms.pop(sock, None)

    try:
        sock.close()
    except Exception:
        pass

# remove client from current_room
def leave_room(sock, current_room, username):
    if not current_room:
        return

    with state_lock:
        if sock in rooms.get(current_room, []):
            try:
                rooms[current_room].remove(sock)
            except ValueError:
                pass

    broadcast(current_room, {"type": "system", "time": timestamp(), "message": f"{username} left the room."})
    
    with state_lock:
        client_rooms.pop(sock, None)
    return

# CLIENT HANDLER
# main connection loop
# recieve jsons and handles commands
def handle_client(sock, addr):
    print(f"[+] Connected: {addr}")
    buffer = b""
    username = None
    current_room = None

    try:
        while True:
            chunk = sock.recv(BUFFER_SIZE)
            if not chunk:
                # client disconnected cleanly
                break

            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                # parse json safely
                try:
                    obj = json.loads(line.decode(errors="ignore"))
                except json.JSONDecodeError:
                    # ignore malformed JSON line
                    send_json(sock, {"type": "error", "message": "Invalid JSON payload."})
                    continue

                msg_type = obj.get("type")

                # introduction (username)
                if msg_type == "intro":
                    username = obj.get("username", "Anonymous")
                    with state_lock:
                        usernames[sock] = username
                        client_rooms.setdefault(sock, None)
                    send_json(sock, {"type": "ok", "message": f"Welcome {username}!"})

                # join room
                elif msg_type == "join":
                    room = obj.get("room")
                    if not room:
                        send_json(sock, {"type": "error", "message": "Missing room name."})
                        continue

                    # leave previous room (if any)
                    if current_room:
                        current_room = leave_room(sock, current_room, username)

                    # create and join new room
                    with state_lock:
                        rooms.setdefault(room, []).append(sock)
                        client_rooms[sock] = room
                    current_room = room

                    send_json(sock, {"type": "ok", "message": f"You joined room '{room}'."})
                    broadcast(room, {"type": "system", "time": timestamp(), "message": f"{username} joined the room."})

                # leave room
                elif msg_type == "leave":
                    if not current_room:
                        send_json(sock, {"type": "error", "message": "You are not in any room."})
                        continue

                    current_room = leave_room(sock, current_room, username)
                    send_json(sock, {"type": "ok", "message": "You left the room."})

                # message
                elif msg_type == "msg":
                    if not current_room:
                        send_json(sock, {"type": "error", "message": "Join a room first."})
                        continue
                    message_text = obj.get("message", "")
                    broadcast(current_room, {"type": "message", "username": username, "time": timestamp(),"message": message_text})

                # list all rooms
                elif msg_type == "list":
                    with state_lock:
                        room_list = list(rooms.keys())
                    send_json(sock, {"type": "list", "rooms": room_list})

                # who is in this room
                elif msg_type == "who":
                    if not current_room:
                        send_json(sock, {"type": "error", "message": "Join a room first."})
                        continue
                    with state_lock:
                        members = [usernames.get(c, "Unknown") for c in rooms.get(current_room, [])]
                    send_json(sock, {"type": "who", "room": current_room, "users": members})

                # time request using christians algorithm
                elif msg_type == "time_request":
                    send_json(sock, {"type": "time_reply", "server_time": datetime.now().isoformat()})

                elif msg_type == "disconnect":
                    raise ConnectionResetError("client requested disconnect")

                else:
                    send_json(sock, {"type": "error", "message": "Unknown command type."})

    except ConnectionResetError:
        # expected disconnect from client
        pass
    except Exception as e:
        print(f"[ERROR] Client exception {addr}: {e}")
    finally:
        # cleanup the client from server state and notify room
        remove_client(sock, True)
        print(f"[-] Disconnected: {addr}")


def main():
    print(f"Server starting on {HOST}:{PORT} ...")
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.bind((HOST, PORT))
    server_sock.listen()
    print("Server ready.")

    try:
        while True:
            client_sock, addr = server_sock.accept()
            thread = threading.Thread(target = handle_client, args = (client_sock, addr), daemon = True)
            thread.start()
    except KeyboardInterrupt:
        print("Shutting down server.")
    finally:
        # close all client sockets cleanly
        with state_lock:
            for c in list(usernames.keys()):
                try:
                    c.close()
                except Exception:
                    pass
            rooms.clear()
            client_rooms.clear()
            usernames.clear()

        server_sock.close()

if __name__ == "__main__":
    main()