"""Independent TCP clock for a synthetic local server."""

import socket
from time import perf_counter, sleep

from experiments.telnet.probe import LINE, OFFERS, REFUSAL

type Schedule = tuple[tuple[str, float, int], ...]


def schedule(quick: bool) -> Schedule:
    return (
        ("warmup", 1 if quick else 30, 100),
        ("idle", 1 if quick else 60, 0),
        ("load", 2 if quick else 60, 100),
        ("burst", 1 if quick else 5, 1000),
        ("recovery", 5, 0),
        ("hold", 5, 100),
        ("cooldown", 2, 0),
    )


def serve(listener: socket.socket, phases: Schedule) -> int:
    listener.settimeout(10)
    peer, _ = listener.accept()
    with peer:
        peer.settimeout(15)
        peer.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        peer.sendall(OFFERS + LINE * 2)
        expected = REFUSAL + b"look\r\n"
        reply = bytearray()
        while len(reply) < len(expected):
            part = peer.recv(len(expected) - len(reply))
            if not part:
                raise EOFError("Missing Telnet reply")
            reply.extend(part)
        if bytes(reply) != expected:
            raise ValueError("Unexpected Telnet reply")
        seq = 0
        deadline = perf_counter()
        for phase, duration, rate in phases:
            for _ in range(round(duration * 10)):
                sleep(max(0, deadline - perf_counter()))
                lines = "".join(
                    f"{i:06}  North Hall  HP 100".ljust(120, ".") + "\r\n"
                    for i in range(seq, seq + rate // 10)
                )
                seq += rate // 10
                peer.sendall(f"@{phase} {perf_counter()}\r\n{lines}".encode())
                deadline += 0.1
        sleep(max(0, deadline - perf_counter()))
        peer.shutdown(socket.SHUT_WR)
        if peer.recv(1):
            raise ValueError("Extra command on A")
        return seq
