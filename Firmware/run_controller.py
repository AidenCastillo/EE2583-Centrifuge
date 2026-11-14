#!/usr/bin/env python3
"""Launch Aiden's existing controller with Linux serial settings.

Only UART_PORT/UART_BAUD assignments are overridden in memory. The original
controller file and its UI/command handlers are not modified.
"""
import argparse
import ast
import importlib.util
import os
from pathlib import Path
import sys


def controller_code(path, port, baud):
    tree = ast.parse(path.read_text(), filename=str(path))
    values = {"UART_PORT": port, "UART_BAUD": baud}
    found = {name: 0 for name in values}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in values:
                found[target.id] += 1
                node.value = ast.copy_location(ast.Constant(values[target.id]), node.value)
    if any(count != 1 for count in found.values()):
        raise ValueError("Controller serial settings changed; expected one assignment each")
    return compile(ast.fix_missing_locations(tree), str(path), "exec")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="/dev/ttyACM0", help="Serial device or /dev/serial/by-id path")
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--check", action="store_true", help="Check setup without opening serial or the GUI")
    args = parser.parse_args()
    path = Path(__file__).resolve().parent.parent / "python" / "centrifuge_controller.py"
    if args.baud <= 0:
        parser.error("baud must be positive")
    if not path.is_file():
        parser.error(f"Controller not found: {path}")
    code = controller_code(path, args.port, args.baud)
    missing = [package for module, package in
               (("serial", "pyserial"), ("numpy", "numpy"), ("matplotlib", "matplotlib"))
               if importlib.util.find_spec(module) is None]
    if missing:
        print("Missing Python packages: " + ", ".join(missing), file=sys.stderr)
        print("Using your virtual environment, run: python -m pip install " + " ".join(missing),
              file=sys.stderr)
        return 1
    if not os.path.exists(args.port):
        print(f"Serial device not found: {args.port}. Check ls -l /dev/serial/by-id/", file=sys.stderr)
        return 1
    if not os.access(args.port, os.R_OK | os.W_OK):
        print(f"No read/write access to {args.port}. Check your serial-device permissions.", file=sys.stderr)
        return 1
    print(f"Controller: {path}\nSerial: {args.port} at {args.baud} baud", flush=True)
    if args.check:
        print("Setup checks passed; serial port and GUI were not opened.")
        return 0
    # Opening the controller does not send START. Its existing event handlers
    # retain control of every command. Close any terminal using this port first.
    exec(code, {"__name__": "__main__", "__file__": str(path), "__builtins__": __builtins__})
    return 0


if __name__ == "__main__":
    sys.exit(main())
