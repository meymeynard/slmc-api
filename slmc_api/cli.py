"""CLI entrypoint for the SLMC Doctors Directory API wrapper."""

import argparse
import json
import sys

from .client import SLMCClient, SLMCError
from .server import run_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="slmc_api",
        description="CLI and REST API wrapper for the SLMC Doctors Directory.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    search_p = sub.add_parser("search", help="Search doctors from the command line.")
    search_p.add_argument("--last-name", default="", help="Doctor surname or code")
    search_p.add_argument("--first-name", default="", help="Doctor first name")
    search_p.add_argument("--specialty", default="", help="Specialty code (e.g. CARDIO)")
    search_p.add_argument("--sub-specialty", default="", help="Sub-specialty name")
    search_p.add_argument("--hmo", default="", help="HMO code")
    search_p.add_argument(
        "--hospital",
        default="BOTH",
        help="Hospital filter (BOTH, QC, GC, TEL, COVID)",
    )
    search_p.add_argument("--leave", default="0", help="0=All, 1=On Leave, 2=On Board")
    search_p.add_argument("--page", type=int, default=0, help="0-based page index")
    search_p.add_argument("--size", type=int, default=20, help="Page size")
    search_p.add_argument(
        "--all",
        action="store_true",
        help="Fetch all pages (up to --max-results)",
    )
    search_p.add_argument("--max-results", type=int, default=200)

    sub.add_parser("metadata", help="Fetch available specialties, HMOs, and hospitals.")

    serve_p = sub.add_parser("serve", help="Run the HTTP JSON REST API server.")
    serve_p.add_argument("--host", default="127.0.0.1", help="Bind host")
    serve_p.add_argument("--port", type=int, default=8000, help="Bind port")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "serve":
            run_server(host=args.host, port=args.port)
            return 0

        client = SLMCClient()
        if args.command == "metadata":
            print(json.dumps(client.get_metadata().to_dict(), indent=2, ensure_ascii=False))
            return 0

        if args.command == "search":
            if args.all:
                doctors = list(
                    client.iter_doctors(
                        last_name=args.last_name,
                        first_name=args.first_name,
                        specialty=args.specialty,
                        sub_specialty=args.sub_specialty,
                        hmo=args.hmo,
                        hospital=args.hospital,
                        leave=args.leave,
                        page_size=min(max(args.size, 20), 100),
                        max_results=args.max_results,
                    )
                )
                output = {
                    "total": len(doctors),
                    "count": len(doctors),
                    "doctors": [d.to_dict() for d in doctors],
                }
            else:
                result = client.search_doctors(
                    last_name=args.last_name,
                    first_name=args.first_name,
                    specialty=args.specialty,
                    sub_specialty=args.sub_specialty,
                    hmo=args.hmo,
                    hospital=args.hospital,
                    leave=args.leave,
                    page=args.page,
                    size=args.size,
                )
                output = result.to_dict()
            print(json.dumps(output, indent=2, ensure_ascii=False))
            return 0
    except SLMCError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0
