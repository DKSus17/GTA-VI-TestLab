#!/usr/bin/env python3
import hashlib
import json
import os
import socket
import struct
import time
from pathlib import Path

from poc.dt_layout import payload_directory, metadata_file, entry_manifest
from poc.dt_ppr_client import derive_with_oracle
from poc.dt_psk_client import command_header, recv_exact, recv_record, send_record

SRCH = b"SRCH * HTTP/1.1\ndevice-discovery-protocol-version:00030000\n"
LAUNCH4 = b"LAUNCH4 * HTTP/1.1\ndevice-discovery-protocol-version:00030000\n"

# User registry values (0xB5) a destination PS5 can ask the source for that the transfer metadata doesn't hold, as
# (key, type, size). The download reads them from the PS5 for each of its users. 0x8c0 (a 3-byte text) is asked by a PS5
# that takes only accounts from Japan, which finds nothing to transfer while it is empty (GitHub issue #43).
ACCOUNT_REGISTRY = ((0x8C0, 1, 3),)
USER_REGISTRY_RECORD = 0x35525547   # "GUR5"


def launch_console(host, skip_launch=False):
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_DGRAM) as sock:
        sock.settimeout(5)
        sock.sendto(SRCH, (host, 1006))
        response, _ = sock.recvfrom(4096)
        if not response.startswith(b"HTTP/1.1 200"):
            raise ValueError(f"discovery failed: {response!r}")
        discovery_response = response
        print(f"[ddp] {response.decode(errors='replace').strip()}")
        if skip_launch:
            print("[ddp] reusing the existing Data Transfer listener")
            return discovery_response
        sock.sendto(LAUNCH4, (host, 1006))
        try:
            response, _ = sock.recvfrom(4096)
        except socket.timeout:
            print("[ddp] LAUNCH4 timed out; trying the existing Data Transfer listener")
            return discovery_response
        if not response.startswith((b"HTTP/1.1 200", b"HTTP/1.1 620")):
            raise ValueError(f"launch failed: {response!r}")
        print(f"[ddp] {response.decode(errors='replace').strip()}")
        return discovery_response + response


def discovery_versions(response):
    for line in response.splitlines():
        if line.startswith(b"system-version:"):
            firmware = line.split(b":", 1)[1].decode()
            if len(firmware) != 8 or any(c not in "0123456789abcdefABCDEF" for c in firmware):
                break
            return int(f"{firmware[:2]}0", 16), int(firmware, 16)
    raise ValueError("discovery response has no valid system-version")


class DtChannel:
    def __init__(self, host, port, oracle_host, oracle_port, version=0x130):
        self.sock = socket.create_connection((host, port), timeout=10)
        self.sock.settimeout(310)
        client_value = os.urandom(16)
        self.sock.sendall(client_value + bytes(48))
        server_value = recv_exact(self.sock, 64)[:16]
        self.send_key, self.recv_key, self.send_nonce, self.recv_nonce = derive_with_oracle(
            oracle_host, oracle_port, client_value, server_value
        )
        send_record(self.sock, self.send_key, self.send_nonce, 0, b"")
        self.send_sequence = 1
        self.recv_sequence = 0
        self.sub = 1
        self.version = version

    def close(self):
        self.sock.close()

    def request(self, cmd, body=b""):
        sub = self.sub
        self.sub = (self.sub + 1) & 0xFF
        send_record(self.sock, self.send_key, self.send_nonce, self.send_sequence,
                    command_header(cmd, len(body), sub=sub, version=self.version))
        self.send_sequence += 1
        for offset in range(0, len(body), 0x200000):
            send_record(self.sock, self.send_key, self.send_nonce, self.send_sequence,
                        body[offset:offset + 0x200000])
            self.send_sequence += 1
        return sub

    def recv_body(self, size):
        body = bytearray()
        while len(body) < size:
            chunk = recv_record(self.sock, self.recv_key, self.recv_nonce, self.recv_sequence)
            self.recv_sequence += 1
            if len(chunk) > size - len(body):
                raise ValueError(f"body exceeds declared size: {len(body) + len(chunk)} > {size}")
            body.extend(chunk)
        return bytes(body)

    def response(self, cmd, sub):
        header = recv_record(self.sock, self.recv_key, self.recv_nonce, self.recv_sequence)
        self.recv_sequence += 1
        if len(header) != 16:
            raise ValueError(f"unexpected response record: {len(header)} bytes")
        response_cmd, response_sub, _, result, size = struct.unpack("<BBHIQ", header)
        if (response_cmd, response_sub) != (cmd, sub):
            raise ValueError(f"response mismatch: {response_cmd:#x}/{response_sub} != {cmd:#x}/{sub}")
        return result, self.recv_body(size)


def download_metadata(channel, output):
    """Download console catalogue."""
    sub = channel.request(0xA0, struct.pack("<Q", 11))
    deadline = time.monotonic() + 120
    while True:
        result, _ = channel.response(0xA0, sub)
        if result == 0:
            break
        if result != 0x23:
            raise ValueError(f"A0 failed: {result:#x}")
        if time.monotonic() >= deadline:
            raise ValueError("A0 did not complete")
        time.sleep(0.25)

    sub = channel.request(0xB2, struct.pack("<II", 1, 1))
    result, metadata = channel.response(0xB2, sub)
    if result != 0:
        raise ValueError(f"metadata request failed: {result:#x}")
    destination = metadata_file(output, for_write=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(metadata)
    print(f"[metadata] {len(metadata)} bytes -> {destination}")


def read_user_registry(channel, user_id, key, value_type, size):
    """Ask the source console for one of a user's registry values (0xB5), the way a destination PS5 asks it. The answer
    is an empty 0xB5 response, a GUR5 record repeating the request, then the value. None when the console declines."""
    sub = channel.request(0xB5, struct.pack("<IIIIQ", user_id, key, value_type, 0, size))
    result, body = channel.response(0xB5, sub)
    if result != 0:
        return None
    if body:
        raise ValueError(f"unexpected {len(body)}-byte 0xB5 response body")
    record = recv_record(channel.sock, channel.recv_key, channel.recv_nonce, channel.recv_sequence)
    channel.recv_sequence += 1
    if len(record) != 24 or record[:16] != struct.pack("<IIII", USER_REGISTRY_RECORD, user_id, key, value_type):
        raise ValueError(f"unexpected GUR5 record: {len(record)} bytes")
    value_size = struct.unpack_from("<Q", record, 16)[0]
    if value_size > 0x1000:
        raise ValueError(f"registry value too large: {value_size} bytes")
    return channel.recv_body(value_size)


def download_entry(channel, entry_id, output, package_only=False):
    """Download one entry."""
    sub = channel.request(0xB2, struct.pack("<II", 2, entry_id))
    result, _ = channel.response(0xB2, sub)
    if result != 0:
        raise ValueError(f"entry {entry_id} request failed: {result:#x}")

    files = []
    while True:
        header = recv_record(channel.sock, channel.recv_key, channel.recv_nonce, channel.recv_sequence)
        channel.recv_sequence += 1
        if len(header) != 1304 or struct.unpack_from("<I", header)[0] != 0x35504647:
            raise ValueError(f"invalid GFP5 header: {len(header)} bytes")
        file_id = struct.unpack_from("<I", header, 4)[0]
        if file_id != entry_id:
            raise ValueError(f"file ID mismatch: {file_id} != {entry_id}")
        if header[274]:
            break

        source_path = header[276:1300].split(b"\0", 1)[0].decode(errors="strict")
        size = struct.unpack_from("<Q", header, 240)[0]
        name = Path(source_path).name
        if not name:
            raise ValueError(f"invalid source path: {source_path!r}")
        keep = not package_only or source_path.lower().endswith(".pkg")
        entry_output = payload_directory(output, entry_id, source_path)
        entry_output.mkdir(parents=True, exist_ok=True)
        destination = entry_output / name
        partial = destination.with_suffix(destination.suffix + ".part")
        digest = hashlib.sha256()
        remaining = size
        print(f"[file] {source_path} ({size} bytes)")
        with (partial.open("wb") if keep else open(os.devnull, "wb")) as stream:
            while remaining:
                chunk = recv_record(channel.sock, channel.recv_key, channel.recv_nonce, channel.recv_sequence)
                channel.recv_sequence += 1
                if len(chunk) > remaining:
                    chunk = chunk[:remaining]
                stream.write(chunk)
                if keep:
                    digest.update(chunk)
                remaining -= len(chunk)
        if not keep:
            print(f"[file] ignored non-PKG payload {source_path}")
            continue
        partial.replace(destination)
        files.append({
            "path": source_path,
            "file": name,
            "size": size,
            "sha256": digest.hexdigest(),
            "header": header.hex(),
        })
        print(f"[file] saved {destination} sha256={digest.hexdigest()}")

    manifest_path = entry_manifest(output, entry_id, for_write=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps({
        "entry_id": entry_id,
        "files": files,
        str(entry_id): {
            "files": files,
            "final_header": header.hex(),
        },
    }, indent=2) + "\n")
    print(f"[done] entry {entry_id}: {len(files)} files; no restore commands sent")
