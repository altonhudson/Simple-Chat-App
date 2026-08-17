"""
client.py - Simple Chat Client

This is the "User Interface" part of the project (console version).
It connects to the chat server, lets you type and send messages, and shows
incoming messages from other users as soon as they arrive.

Commands you can type while chatting:
/history [n]        - show the last number of messages saves messages (default 10)
/search <word>      - search old messages for a keyword
/quit               - leave the chat
"""


import socket
import threading
import sys

PORT = 5555

def receive_message(client_socket):
    # Runs in the background. Always listens for text from the server
    # and prints it right away. So the screen always shows the newest
    # messages without the user having to do anything.

    while True:
        try:
            data = client_socket.recv(1024)
            if not data:
                print("\n[CLIENT] Connection to server lost. ")
                break
            print(data.decode("utf-8"), end="")
        except OSError:
            # Socket was closed
            break

def main():
    # Ask which server to connect to. Pressing Enter for localhost
    # which is handy when the server is running on this same computer.
    host = input("Server address (press Enter for localhost): ").strip()
    if not host:
        host = "127.0.0.1"

    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        client_socket.connect((host, PORT))
    except ConnectionRefusedError:
        print("[CLIENT] Could not connect to the server. Is it running?")
        sys.exit(1)

    # The server always asks for a username first
    prompt = client_socket.recv(1024).decode("utf-8")
    print(prompt, end='')
    username = input().strip()
    client_socket.sendall(username.encode("utf-8"))

    # Start a background thread so we can receive messages while typing
    listener_thread = threading.Thread(
        target=receive_message, args=(client_socket,), daemon=True
    )
    listener_thread.start()

    print("Connected! Type a message and press Enter to send.")
    print("Commands: /history [n], /search <word>, /quit\n")

    while True:
        try:
            message = input()
        except (EOFError, KeyboardInterrupt):
            message = "/quit"

        if not message.strip():
            # Simple check: don't bother sending empty message
            continue

        if message.strip() == "/quit":
            print("[CLIENT] Disconnecting...")
            client_socket.close()
            break

        try:
            client_socket.sendall(message.encode("utf-8"))
        except (BrokenPipeError, OSError):
            print("[CLIENT] Lost connection to the server.")
            break


if __name__ == "__main__":
    main()
