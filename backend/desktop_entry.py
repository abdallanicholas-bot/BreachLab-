"""Frozen process entry. Dispatch worker jobs before importing the web application."""
import sys


if __name__ == "__main__":
    if sys.argv[1:2] == ["--parse-worker"]:
        del sys.argv[1]
        from breachlab.mail.worker import main
    elif sys.argv[1:2] == ["--manage"]:
        del sys.argv[1]
        from breachlab.__main__ import main
    else:
        from breachlab.desktop import main
    main()
