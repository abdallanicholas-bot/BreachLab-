"""One bounded parsing job. Read bytes on stdin and emit only JSON on stdout."""
import json
import sys

from .artifacts import inspect_file
from .parser import InvalidMessage, parse_message


def main():
    if sys.platform.startswith("linux"):
        import resource

        cap = 256 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
        resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    try:
        raw = sys.stdin.buffer.read()
        output = inspect_file(sys.argv[1], raw, "Unknown") if len(sys.argv) == 2 else parse_message(raw)
        encoded = json.dumps(output, ensure_ascii=True, separators=(",", ":"))
        if len(encoded) > 3 * 1024 * 1024:
            raise InvalidMessage("Decoded message is too large for review.")
    except InvalidMessage as exc:
        encoded = json.dumps({"error": str(exc)})
    except Exception:
        # Parsing exceptions can contain private message content.
        encoded = json.dumps({"error": "Malformed or unsupported message encoding."})
    sys.stdout.write(encoded)


if __name__ == "__main__":
    main()
