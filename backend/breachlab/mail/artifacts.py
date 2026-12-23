"""Bounded inspection of bytes and ZIP directory entries only."""
import hashlib
import io
import zipfile
from pathlib import PurePosixPath

from .indicators import ACTIVE, defang

SIGNATURES = (
    (b"%PDF-", "PDF", {"pdf"}), (b"MZ", "DOS/Windows executable", {"exe", "dll", "scr", "sys"}),
    (b"\x7fELF", "ELF binary", {"elf", "so", ""}), (b"\x89PNG\r\n\x1a\n", "PNG", {"png"}),
    (b"\xff\xd8\xff", "JPEG", {"jpg", "jpeg"}), (b"GIF8", "GIF", {"gif"}),
    (b"\x1f\x8b", "Gzip", {"gz", "tgz"}), (b"Rar!\x1a\x07", "RAR", {"rar"}),
    (b"7z\xbc\xaf\x27\x1c", "7-Zip", {"7z"}),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "OLE document", {"doc", "xls", "ppt", "msi", "msg"}),
)


def inspect_file(name, content, kind):
    extension = PurePosixPath(name.lower().rstrip(" .")).suffix.lstrip(".")
    label, expected, entries, flags = "Unknown", set(), [], []
    for prefix, label_type, extensions in SIGNATURES:
        if content.startswith(prefix):
            label, expected = label_type, extensions
            break
    if content.startswith((b"PK\x03\x04", b"PK\x05\x06")):
        label, expected = "ZIP", {"zip", "jar", "apk", "odt", "epub"}
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                names = archive.namelist()
                for folder, suffix in (("word/", "doc"), ("xl/", "xls"), ("ppt/", "ppt")):
                    if any(n.startswith(folder) for n in names) and "[Content_Types].xml" in names:
                        label, expected = "Office ZIP", {suffix + "x", suffix + "m"}
                if len(names) > 100:
                    flags.append("Directory truncated to 100 entries")
                if sum(x.file_size for x in archive.infolist()) > 100 * 1024**2:
                    flags.append("Large declared expansion")
                for info in archive.infolist():
                    path = info.filename.replace("\\", "/")
                    if path.startswith("/") or ".." in path.split("/") or ":" in path:
                        flags.append("Unsafe member path")
                    if info.flag_bits & 1:
                        flags.append("Encrypted member")
                    if path.lower().rstrip(". ").endswith(ACTIVE + ("vbaproject.bin",)):
                        flags.append("Potentially active member")
                    if len(entries) < 100:
                        entries.append({"name": defang(path[:250]), "size": info.file_size})
        except (ValueError, OSError, zipfile.BadZipFile, NotImplementedError):
            flags.append("Unreadable ZIP directory")
    if extension and expected and extension not in expected:
        flags.append("Signature differs from extension")
    if extension and label == "Unknown" and any(extension in exts for _, _, exts in SIGNATURES):
        flags.append("Expected signature missing")
    if label in ("ELF binary", "DOS/Windows executable") or name.lower().rstrip(". ").endswith(ACTIVE):
        flags.append("Potentially active file")
    if name.lower().rstrip(". ").endswith(ACTIVE) and name.count(".") > 1:
        flags.append("Multiple extensions")
    return {"name": defang(name), "declared_type": kind, "size": len(content),
            "sha256": hashlib.sha256(content).hexdigest(), "detected": label,
            "entries": entries, "flags": list(dict.fromkeys(flags))}
