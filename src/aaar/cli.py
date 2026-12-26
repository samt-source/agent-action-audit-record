"""Command line: aaar digest | validate | review | append | verify."""
import argparse
import json
import sys
from pathlib import Path

from . import AuditLog, InvalidRecord, digest, review_many, validate


def _load(path: str):
    return json.loads(Path(path).read_text("utf-8"))


def _show(findings) -> int:
    for f in findings:
        print(f"{f.level.upper()} {f.record_id} {f.code}: {f.message}")
    if not findings:
        print("no findings")
    return int(any(f.level == "error" for f in findings))


def main(argv: list[str] | None = None) -> int:
    """Exit codes: 0 fine, 1 a check failed, 2 bad input."""
    parser = argparse.ArgumentParser(prog="aaar")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("digest", help="fingerprint a file's exact bytes, or its JSON value")
    p.add_argument("file")
    p.add_argument("--json", action="store_true", help="ignore key order and whitespace")
    p = sub.add_parser("validate", help="check records against the schema")
    p.add_argument("files", nargs="+")
    p = sub.add_parser("review", help="run the review checks on records")
    p.add_argument("files", nargs="+")
    p = sub.add_parser("append", help="add a record to a log and print the new head")
    p.add_argument("log")
    p.add_argument("file")
    p = sub.add_parser("verify", help="check a log's chain, then review its records")
    p.add_argument("log")
    p.add_argument("--head", help="head hash saved outside the log")
    args = parser.parse_args(argv)

    try:
        if args.command == "digest":
            print(digest(_load(args.file) if args.json
                         else Path(args.file).read_bytes()))
        elif args.command == "validate":
            for name in args.files:
                validate(_load(name))
                print(f"{name}: valid")
        elif args.command == "review":
            return _show(review_many([_load(name) for name in args.files]))
        elif args.command == "append":
            print(AuditLog(args.log).append(_load(args.file)))
        elif args.command == "verify":
            if not Path(args.log).exists():
                raise FileNotFoundError(f"no such log: {args.log}")
            log = AuditLog(args.log)
            check = log.verify(args.head)
            if not check.ok:
                print(f"BROKEN after {check.entries} good entries: {check.problem}")
                return 1
            print(f"chain intact: {check.entries} entries, head {check.head}")
            return _show(review_many(log.records()))
    except InvalidRecord as e:
        print("invalid record:", *e.errors, sep="\n  ", file=sys.stderr)
        return 1
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
