"""
Server.py - Simple Chat Server
This file handles the "Networking" and "Storage" parts of the project.
It listens for the client connections, receive messages, saves every message
to a JSON file, and broadcasts messages to all connected users.

How it works, step by step:
1. When the server starts it loads any previously saved messages from the chat_history.json file.
2. It opens a socket and waits for clients to connect.
3. Each connected client gets its own thread, so multiple people can chat at the same time without blocking each other.
4. Every message a client sens is saved to the JSON file and then sent out to everyone else who is connected.
"""

import socket
import threading
import json
import os
from datetime import datetime


# ------------------------ Settings -----------------------
HOST = "0.0.0.0"                    # Listen on all networks interfaces, so other

PORT = 5555                         #Port number the server listens on
HISTORY_FILE = "chat_history.json" # File where chat messages are saved

# ---------------------- Shared data ----------------------
clients = {}               # maps: client_socket -> username
history = []               # list of {"sender", "message", "timestamp"} dicts
lock = threading.Lock()


def load_history():
    # Load saved chat messages from the JSON file, if it exists.
    global history
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                history = json.load(f)
        except (json.JSONDecodeError, IOError):
            # If the file is empty or damaged, just start with no history
            history = []
    else:
        history = []


def save_message(sender, message):
    # Add a new message to the history list and write it all to disk.
    entry = {
        "sender": sender,
        "message": message,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    with lock:
        history.append(entry)
        with open(HISTORY_FILE, "w") as f:
            json.dump(history, f, indent=2)
    return entry

def format_message(entry):
    # Turn a saved message dictionary into a readable line of text.
    return f"[{entry['timestamp']}] {entry['sender']}: {entry['message']}"


def broadcast(text, exclude_socket=None):
    # Send a line fo text to every connected client (except one, if given).
    with lock:
        sockets_to_remove = []
        for client_socket in clients:
            if client_socket is exclude_socket:
                continue
            try:
                client_socket.sendall((text + "\n").encode("utf-8"))
            except (ConnectionResetError, BrokenPipeError, OSError):
                # This client's connection is broken; mark it for removal
                sockets_to_remove.append(client_socket)

    for client_socket in sockets_to_remove:
        remove_client(client_socket)


def remove_client(client_socket):
    # Remove a client from the active list and close it connection.
    with lock:
        username = clients.pop(client_socket, None)
    try:
        client_socket.close()
    except OSError:
        pass
    if username:
        print(f"[SERVER] {username} disconnected.")
        broadcast(f"*** {username} has left the chat ***")


def handle_client(client_socket, address):
    # Runs in its own thread for each connected client.
    # Handles username setup, sending recent history, and reading new
    # messages from the client until they disconnect.

    username = None
    try:
        client_socket.sendall("Enter your username: ".encode("utf-8"))
        raw_name = client_socket.recv(1024).decode("utf-8").strip()
        username = raw_name if raw_name else f"Guest-{address[1]}"

        with lock:
            clients[client_socket] = username
        print(f"[SERVER] {username} connected from {address}.")

        # Send the last 20 saves messages so the new user has context
        with lock:
            recent = history[-20:]
        for entry in recent:
            client_socket.sendall((format_message(entry) + "\n").encode("utf-8"))

        broadcast(f"*** {username} has joined the chat ***", exclude_socket=client_socket)

        # Keep listening for new messages from this client
        while True:
            data = client_socket.recv(1024)
            if not data:
                # An empty read means the client closed the connection
                break

            text = data.decode("utf-8").strip()
            if not text:
                # Simple check: ignore empty messages instead of crashing
                continue

            # Support a couple of simple text commands
            if text.startswith("/history"):
                handle_history_command(client_socket, text)
            elif text.startswith("/search"):
                handle_search_command(client_socket, text)
            else:
                entry = save_message(username, text)
                broadcast(format_message(entry))

    except (ConnectionResetError, OSError):
        # The client dropped the connection unexpectedly.
        pass
    finally:
        remove_client(client_socket)


def handle_history_command(client_socket, text):
    # /history [n] shows the last n messages (default is 10).
    parts = text.split()
    count = 10
    if len(parts) > 1 and parts[1].isdigit():
        count = int(parts[1])

    with lock:
        recent = history[-count:]

    client_socket.sendall("--- Chat History ---\n".encode("utf-8"))
    for entry in recent:
        client_socket.sendall((format_message(entry) + "\n").encode("utf-8"))
    client_socket.sendall("--- End of History ---\n".encode("utf-8"))


def handle_search_command(client_socket, text):
    # /search <keyword> find old messages that contain a keyword
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        client_socket.sendall("Usage: /search <keyword>\n".encode("utf-8"))
        return

    keyword = parts[1].lower()
    with lock:
        matches = [ e for e in history if keyword in e["message"].lower()]

    client_socket.sendall(f"--- Search results for '{keyword}' ---\n".encode("utf-8"))
    if not matches:
        client_socket.sendall("No matches found.\n".encode("utf-8"))
    else:
        for entry in matches:
            client_socket.sendall((format_message(entry) + "\n").encode("utf-8"))
    client_socket.sendall("--- End of Search result ---\n".encode("utf-8"))


def main():
    load_history()
    print(f"[SERVER] loaded {len(history)} saved message(s) from {HISTORY_FILE}")

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen()
    print(f"[SERVER] listening on {HOST}:{PORT}")

    try:
        while True:
            client_socket, address = server_socket.accept()
            # A new thread per client lets several people chat at once.
            thread = threading.Thread(
                target=handle_client, args=(client_socket, address), daemon=True
            )
            thread.start()
    except KeyboardInterrupt:
        print("\n[SERVER] shutting down...")
    finally:
        server_socket.close()


if __name__ == "__main__":
    main()

