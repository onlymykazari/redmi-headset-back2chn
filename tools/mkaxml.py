#!/usr/bin/env python3
"""Minimal AXML (binary AndroidManifest.xml) writer for a tiny Xposed module APK."""
import struct

TYPE_XML = 0x0003
TYPE_STRING_POOL = 0x0001
TYPE_RESOURCE_MAP = 0x0180
TYPE_START_NAMESPACE = 0x0100
TYPE_END_NAMESPACE = 0x0101
TYPE_START_ELEMENT = 0x0102
TYPE_END_ELEMENT = 0x0103

NS_ANDROID = "http://schemas.android.com/apk/res/android"
NS_PREFIX = "android"

R = {
    "label": 0x01010001,
    "name": 0x01010003,
    "hasCode": 0x0101000c,
    "minSdkVersion": 0x0101020c,
    "versionCode": 0x0101021b,
    "versionName": 0x0101021c,
    "value": 0x01010024,
    "targetSdkVersion": 0x01010270,
}


class Pool:
    def __init__(self):
        self.strings = []
        self.index = {}

    def add(self, s):
        if s not in self.index:
            self.index[s] = len(self.strings)
            self.strings.append(s)
        return self.index[s]

    def encode(self):
        data = bytearray()
        offsets = []
        for s in self.strings:
            offsets.append(len(data))
            b = s.encode("utf-8")
            assert len(s) < 128 and len(b) < 128, s
            data += bytes([len(s), len(b)]) + b + b"\x00"
        while len(data) % 4:
            data += b"\x00"
        offs = b"".join(struct.pack("<I", o) for o in offsets)
        header_size = 28
        strings_start = header_size + 4 * len(self.strings)
        size = strings_start + len(data)
        out = struct.pack("<HHI", TYPE_STRING_POOL, header_size, size)
        out += struct.pack("<IIIII", len(self.strings), 0, 0x100, strings_start, 0)
        return out + offs + bytes(data)


def build_manifest(package, label, description, min_sdk=21, target_sdk=28):
    p = Pool()
    ns_uri = p.add(NS_ANDROID)
    ns_prefix = p.add(NS_PREFIX)

    def start(name, attrs):
        """attrs: list of (use_android_ns, attr_name, (kind, value))"""
        name_i = p.add(name)
        blobs = bytearray()
        for use_ns, an, typed in attrs:
            an_i = p.add(an)
            ns_i = ns_uri if use_ns else 0xFFFFFFFF
            if typed[0] == "str":
                p.add(typed[1])
                raw = p.index[typed[1]]
                dt, data = 0x03, p.index[typed[1]]
            elif typed[0] == "int":
                raw, dt, data = 0xFFFFFFFF, 0x10, typed[1]
            elif typed[0] == "bool":
                p.add("true" if typed[1] else "false")
                raw = p.index["true" if typed[1] else "false"]
                dt, data = 0x12, (0xFFFFFFFF if typed[1] else 0)
            else:
                raise ValueError(typed)
            blobs += struct.pack("<IIIHBBI", ns_i, an_i, raw, 8, 0, dt, data)
        head = struct.pack("<HHI", TYPE_START_ELEMENT, 16, 36 + len(blobs))
        head += struct.pack("<IIII", 0, 0xFFFFFFFF, 0xFFFFFFFF, name_i)
        head += struct.pack("<HHHHHH", 20, 20, len(attrs), 0, 0, 0)
        return head + bytes(blobs)

    def end(name):
        return struct.pack("<HHIIIII", TYPE_END_ELEMENT, 16, 24, 0, 0xFFFFFFFF, 0xFFFFFFFF, p.index[name])

    body = bytearray()
    body += struct.pack("<HHIIIII", TYPE_START_NAMESPACE, 16, 24, 0, 0xFFFFFFFF, ns_prefix, ns_uri)
    body += start("manifest", [
        (True, "versionCode", ("int", 1)),
        (True, "versionName", ("str", "1.0")),
        (False, "package", ("str", package)),
    ])
    body += start("uses-sdk", [
        (True, "minSdkVersion", ("int", min_sdk)),
        (True, "targetSdkVersion", ("int", target_sdk)),
    ])
    body += end("uses-sdk")
    body += start("application", [
        (True, "label", ("str", label)),
        (True, "hasCode", ("bool", True)),
    ])
    for n, v in (("xposedmodule", "true"), ("xposeddescription", description), ("xposedminversion", "93")):
        body += start("meta-data", [(True, "name", ("str", n)), (True, "value", ("str", v))])
        body += end("meta-data")
    body += end("application")
    body += end("manifest")
    body += struct.pack("<HHIIIII", TYPE_END_NAMESPACE, 16, 24, 0, 0xFFFFFFFF, ns_prefix, ns_uri)

    pool = p.encode()
    ids = [R.get(s, 0) for s in p.strings]
    resmap = struct.pack("<HHI", TYPE_RESOURCE_MAP, 8, 8 + 4 * len(ids)) + b"".join(struct.pack("<I", i) for i in ids)
    total = 8 + len(pool) + len(resmap) + len(body)
    return struct.pack("<HHI", TYPE_XML, 8, total) + pool + resmap + bytes(body)


if __name__ == "__main__":
    data = build_manifest(
        "com.eta.bthook",
        "BT Region Hook",
        "Enable system-level headset support for CN-only models",
    )
    with open("build/AndroidManifest.xml", "wb") as f:
        f.write(data)
    print("written", len(data))
