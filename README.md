# Multi-Chatroom Messaging App with Clock Synchronization
A Python networking project using sockets, threading, Tkinter, and Cristian’s Algorithm

## Overview
This project implements a client–server chat system supporting multiple chatrooms, real-time messaging, and synchronized clocks across clients using Cristian’s Clock Synchronization Algorithm.

The system consists of:
- server.py — Multi-room threaded chat server
- client.py — Tkinter GUI client with drifting local clock
- main.py — Launcher GUI for starting the server and opening multiple clients
- Local clock drift simulation
- Automatic periodic clock synchronization

## 🚀 Features

### Multi-Chatroom Support
- Create a new chatroom or join an existing one.
- Clients can leave a chatroom and switch to another.
- Rooms exist as long as at least one client is inside
- Messages are only broadcasted to users in the same chatroom.

### Real-Time Communication
- Server uses thread-per-client concurrency
- Fully asynchronous GUI clients
- JSON used as protocol format for simplicity + debugging clarity

### Cristian’s Clock Synchronization
- Clients drift periodically
- There is a manual sync clock option or an automatic sync
- Client computes round-trip delay (RTT) and corrects its local clock

### Tkinter GUI (Client)
Each client window includes:
- Chat message display
- Room joining controls
- Message input
- Local digital clock
- Buttons:
    - Drift Clock (random drift)
    - Sync Clock
    - List Rooms
    - Who In Room
    - Leave Room
    - Quit
- Designed so multiple clients can be opened at once.

### Launcher GUI (main.py)
The launcher allows:
- Start server
- Stop server
- Create multiple client windows, each with its own username
- Clean shutdown of server on exit