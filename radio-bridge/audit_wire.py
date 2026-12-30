#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""导出冻结的 Radio AIDL v3 和旧 HIDL 的事务号、接口令牌和参数顺序。"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
VERSION = 3
SUFFIXES = ("", "Response", "Indication")
META = {"getInterfaceHash": 0xFFFFFE, "getInterfaceVersion": 0xFFFFFF}


def declarations():
    manifest = ET.parse(HERE / "vintf/radio_bridge_manifest_fragment.xml").getroot()
    for hal in manifest.findall("hal"):
        package = hal.findtext("name")
        interface, instance = hal.findtext("fqname").split("/")
        if hal.get("format") != "aidl" or int(hal.findtext("version")) != VERSION:
            raise ValueError(f"Unexpected manifest ABI for {package}")
        yield package, interface, instance


def read_interface(path, package, name, binder, inherited=0):
    source = path.read_bytes()
    text = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", source.decode())
    header = re.search(r"\binterface\s+(\w+)(?:\s+extends\s+([^\s{]+))?\s*\{([^{}]*)\}", text)
    if not re.search(r"\bpackage\s+" + re.escape(package) + r"\s*;", text) or not header:
        raise ValueError(f"Unexpected interface file: {path}")
    interface, parent, body = header.groups()
    if interface != name or (binder and (parent or not re.search(r"@VintfStability\s*interface", text))):
        raise ValueError(f"Unexpected interface declaration: {path}")
    if not binder and bool(parent) != bool(inherited):
        raise ValueError(f"Unexpected HIDL inheritance: {path}")
    descriptor = package + ("." if binder else "::") + name
    methods = {}
    for statement in filter(str.strip, body.split(";")):
        statement = " ".join(statement.split())
        keyword = r"(\w+) " if binder else ""
        result = "" if binder else r"(?:\s+generates\s*\((.*)\))?"
        parsed = re.fullmatch(r"(oneway )?" + keyword + r"(?P<name>\w+)\s*\(([^()]*)\)" + result,
                              statement)
        if not parsed:
            raise ValueError(f"Unrecognized method in {path}: {statement}")
        method = parsed["name"]
        if method in methods:
            raise ValueError(f"Duplicate method {method} in {path}")
        methods[method] = {"code": inherited + len(methods) + 1, "oneway": bool(parsed[1]),
                           "token": descriptor, "signature": statement}
    return methods, hashlib.sha256(source).hexdigest()


def aidl_root(interfaces, package):
    return interfaces / "radio/aidl/aidl_api" / package / str(VERSION)


def collect(interfaces):
    report = {"aidl": {}, "hidl": {}, "aidl_meta_transactions": META}
    for package, interface, instance in declarations():
        root = aidl_root(interfaces, package)
        digest = (root / ".hash").read_text().strip()
        if not re.fullmatch(r"[a-f0-9]{40}", digest):
            raise ValueError(f"Invalid frozen interface hash for {package}")
        for suffix in SUFFIXES:
            name = interface + suffix
            path = root.joinpath(*package.split("."), name + ".aidl")
            methods, source_sha256 = read_interface(path, package, name, binder=True)
            report["aidl"][f"{package}.{name}"] = {
                "service_instance": instance if not suffix else None,
                "version": VERSION, "hash": digest, "source_sha256": source_sha256,
                "methods": methods,
            }
    for family, versions in (("", ("1.0", "1.1", "1.2")), ("config", ("1.0",))):
        prefix = "android.hardware.radio" + (".config" if family else "")
        for suffix in SUFFIXES:
            name = "IRadio" + ("Config" if family else "") + suffix
            methods = {}
            sources = []
            for version in versions:
                path = interfaces / "radio" / family / version / (name + ".hal")
                new, digest = read_interface(path, f"{prefix}@{version}", name, binder=False,
                                             inherited=len(methods))
                if new.keys() & methods.keys():
                    raise ValueError(f"Method redefined in {path}")
                methods.update(new)
                sources.append(digest)
            report["hidl"][f"{prefix}@{versions[-1]}::{name}"] = {
                "source_sha256": sources, "methods": methods,
            }
    return report


def check_codegen(interfaces, aidl, report):
    services = list(declarations())
    includes = []
    for package in ["android.hardware.radio", *(p for p, _, _ in services)]:
        includes.extend(("-I", str(aidl_root(interfaces, package))))
    with tempfile.TemporaryDirectory() as out:
        for package, interface, _ in services:
            directory = aidl_root(interfaces, package).joinpath(*package.split("."))
            digest = report["aidl"][f"{package}.{interface}"]["hash"]
            names = [interface + suffix for suffix in SUFFIXES]
            sources = [directory / (name + ".aidl") for name in names]
            if interface == "IRadioConfig":
                sources.extend(directory / (name + ".aidl") for name in ("SimSlotStatus", "SimPortInfo"))
                sources.append(aidl_root(interfaces, "android.hardware.radio") /
                               "android/hardware/radio/RadioResponseInfo.aidl")
            subprocess.run([aidl, "--lang=java", "--structured", "--stability=vintf",
                            f"--version={VERSION}", f"--hash={digest}", "-o", out, *includes,
                            *map(str, sources)], check=True)
            for name in names:
                java = Path(out).joinpath(*package.split("."), name + ".java").read_text()
                methods = report["aidl"][f"{package}.{name}"]["methods"]
                expected = {method: spec["code"] for method, spec in methods.items()} | META
                if java_transactions(java) != expected:
                    raise ValueError(f"SDK AIDL transaction mismatch for {name}")
                oneway = set(re.findall(r"\.transact\(Stub\.TRANSACTION_(\w+),\s*"
                                        r"_data,\s*null,\s*(?:android\.os\.)?IBinder\.FLAG_ONEWAY\)", java))
                if oneway != {method for method, spec in methods.items() if spec["oneway"]}:
                    raise ValueError(f"SDK AIDL oneway mismatch for {name}")
        check_slot_layout(Path(out) / "android/hardware/radio")


def check_slot_layout(java_root):
    expected = {
        "RadioResponseInfo": ["Int(type)", "Int(serial)", "Int(error)"],
        "config/SimSlotStatus": ["Int(cardState)", "String(atr)", "String(eid)",
                                 "TypedArray(portInfo,_aidl_flag)", "Int(supportedMepMode)"],
        "config/SimPortInfo": ["String(iccId)", "Int(logicalSlotId)", "Int(((portActive)?(1):(0)))"],
    }
    for name, fields in expected.items():
        java = (java_root / (name + ".java")).read_text()
        body = java.partition("void writeToParcel(")[2].partition("void readFromParcel(")[0]
        writes = re.findall(r"_aidl_parcel\.write([^;]+);", re.sub(r"\s+", "", body))
        if writes != ["Int(0)", *fields, "Int(_aidl_end_pos-_aidl_start_pos)"]:
            raise ValueError(f"SDK AIDL field layout mismatch for {name}")


def java_transactions(source):
    pattern = r"\bint TRANSACTION_(\w+)\s*=\s*\(\s*android\.os\.IBinder\.FIRST_CALL_TRANSACTION\s*\+\s*(\d+)\s*\)\s*;"
    return {name: int(offset) + 1 for name, offset in re.findall(pattern, source)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("interfaces", type=Path, help="hardware/interfaces source root")
    parser.add_argument("--aidl", help="SDK 37 aidl executable to cross-check codes and oneway flags")
    args = parser.parse_args()
    try:
        report = collect(args.interfaces)
        if args.aidl:
            check_codegen(args.interfaces, args.aidl, report)
        print(json.dumps(report, indent=2, ensure_ascii=False))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Radio ABI audit failed. {exc}\n")


if __name__ == "__main__":
    main()
