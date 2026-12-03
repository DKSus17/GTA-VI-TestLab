#!/usr/bin/env python3
# Record helpers from GarlicTransfer by earthonion, distributed under GNU GPL v3.
# Test Lab uses keys obtained at runtime and omits the upstream standalone PSK client.
import struct

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def pad(plaintext):
    count = 16 - len(plaintext) % 16
    return plaintext + bytes(count - 1) + bytes([count])


def unpad(padded):
    if not padded:
        raise ValueError("empty plaintext")
    count = padded[-1]
    if count < 1 or count > 16 or len(padded) < count:
        raise ValueError("invalid record padding")
    return padded[:-count]


def send_record(sock, key, nonce_prefix, sequence, plaintext):
    padded = pad(plaintext)
    header = struct.pack("<QQQ", 8, sequence, len(padded))
    nonce = nonce_prefix + struct.pack("<Q", sequence)
    encrypted = AESGCM(key).encrypt(nonce, padded, header)
    sock.sendall(header + encrypted)


def recv_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError(f"connection closed after {len(data)}/{size} bytes")
        data.extend(chunk)
    return bytes(data)


def recv_record(sock, key, nonce_prefix, sequence):
    header = recv_exact(sock, 24)
    version, wire_sequence, size = struct.unpack("<QQQ", header)
    if version != 8 or wire_sequence != sequence or size > 0x400000:
        raise ValueError(f"unexpected record header: {header.hex()}")
    encrypted = recv_exact(sock, size + 16)
    nonce = nonce_prefix + struct.pack("<Q", sequence)
    padded = AESGCM(key).decrypt(nonce, encrypted, header)
    return unpad(padded)


def command_header(cmd, body_size, sub=2, version=0x130):
    return struct.pack("<BBHIQ", cmd, sub, version, 0, body_size)
