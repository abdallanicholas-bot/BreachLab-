"""One bounded parsing job. Read bytes on stdin and emit only JSON on stdout."""
import json
import sys
import os
from pathlib import Path

from .artifacts import inspect_file
from .parser import InvalidMessage, parse_message


def restrict():
    roots = [Path(x).resolve() for x in (sys.base_prefix, sys.prefix, Path(__file__).parents[1])]
    # Frozen imports reopen the program's embedded Python archive on demand.
    # Allow that exact file for reading, never the surrounding install directory.
    bundle = Path(sys.executable).resolve() if getattr(sys, "frozen", False) else None

    def policy(event, args):
        if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn", "os.system", "os.fork")):
            raise PermissionError("Worker operation denied")
        if event == "open" and not isinstance(args[0], int):
            path = Path(os.fsdecode(args[0])).resolve()
            allowed = path == bundle or any(path.is_relative_to(r) for r in roots)
            if not allowed or args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                raise PermissionError("Worker file access denied")

    sys.addaudithook(policy)


def main():
    restrict()
    if sys.platform.startswith("linux"):
        import resource

        cap = 256 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
        resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    try:
        raw = sys.stdin.buffer.read()
        if len(sys.argv) == 3:
            from ..logs import parse_log, validate
            if sys.argv[1] == "validate":
                try:
                    validate(raw, sys.argv[2])
                except Exception:
                    raise InvalidMessage("Malformed evidence. Check the file type, structure and UTF-8 encoding.") from None
                output = {"valid": True}
            else:
                output = parse_log(raw, sys.argv[1], int(sys.argv[2]))
        elif len(sys.argv) == 2:
            output = inspect_file(sys.argv[1], raw, "Unknown")
        else:
            output = parse_message(raw)
        encoded = json.dumps(output, ensure_ascii=True, separators=(",", ":"))
        if len(encoded) > (24 if len(sys.argv) == 3 else 3) * 1024 * 1024:
            raise InvalidMessage("Decoded content is too large for review.")
    except InvalidMessage as exc:
        encoded = json.dumps({"error": str(exc)})
    except Exception:
        # Parsing exceptions can contain private message content.
        detail = ("Unsupported log or more than 20,000 events." if len(sys.argv) == 3
                  else "Malformed or unsupported message encoding.")
        encoded = json.dumps({"error": detail})
    sys.stdout.write(encoded)


if __name__ == "__main__":
    main()
