#!/usr/bin/env python3
"""Tiny QMP client for the FunkStation KDE/labwc proof of concept.

Usage:
  qmp.py shot <out.ppm>
  qmp.py key <qemu-key> [<qemu-key> ...]
  qmp.py cmd <human-monitor-command>
  qmp.py powerdown
  qmp.py quit
"""
import json
import socket
import sys

HOST = "127.0.0.1"
PORT = 4444


class QMP:
    def __init__(self):
        self.sock = socket.create_connection((HOST, PORT), timeout=20)
        self.file = self.sock.makefile("rwb")
        self._read_message()  # greeting
        self.execute("qmp_capabilities")

    def _read_message(self):
        while True:
            line = self.file.readline()
            if not line:
                raise RuntimeError("QMP connection closed")
            msg = json.loads(line)
            if "event" in msg:
                continue
            return msg

    def execute(self, command, arguments=None):
        request = {"execute": command}
        if arguments is not None:
            request["arguments"] = arguments
        self.file.write((json.dumps(request) + "\n").encode())
        self.file.flush()
        while True:
            reply = self._read_message()
            if "error" in reply:
                raise RuntimeError(reply["error"])
            return reply.get("return")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    qmp = QMP()
    action = sys.argv[1]
    if action == "shot":
        out = sys.argv[2]
        qmp.execute("screendump", {"filename": out})
        print("saved", out)
    elif action == "key":
        # HMP sendkey takes one key (or one "a-b" chord) per call.
        for key in sys.argv[2:]:
            reply = qmp.execute("human-monitor-command", {"command-line": "sendkey " + key})
            if reply.strip():
                raise SystemExit("sendkey %s failed: %s" % (key, reply.strip()))
        print("sent", " ".join(sys.argv[2:]))
    elif action == "cmd":
        print(qmp.execute("human-monitor-command", {"command-line": sys.argv[2]}))
    elif action == "powerdown":
        qmp.execute("system_powerdown")
        print("powerdown sent")
    elif action == "quit":
        qmp.execute("quit")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
