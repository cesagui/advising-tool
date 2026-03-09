"""
CLI entry point for the ASSIST.org scraper pipeline.

Usage
-----
    python -m assist_scraper \\
        --cc         "De Anza College" \\
        --university "University of California, Davis" \\
        --major      "Computer Science B.S." \\
        --year       "2025-2026" \\
        --format     markdown

    # Group by requirement-selection rule (Following / NFromArea):
    python -m assist_scraper ... --grouped

Output formats
--------------
    markdown  (default)  GitHub-flavoured Markdown table
    json                 Indented JSON array
"""

import argparse
import sys

from assist_scraper import AssistScraper


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m assist_scraper",
        description="Fetch and format ASSIST.org articulation agreements.",
    )
    parser.add_argument(
        "--cc", required=True, metavar="NAME",
        help='Community college name, e.g. "De Anza College"',
    )
    parser.add_argument(
        "--university", required=True, metavar="NAME",
        help='University name, e.g. "University of California, Davis"',
    )
    parser.add_argument(
        "--major", required=False, default=None, metavar="NAME",
        help='Major label, e.g. "Computer Science B.S." (not required with --list-majors)',
    )
    parser.add_argument(
        "--year", required=True, metavar="YYYY-YYYY",
        help='Academic year, e.g. "2025-2026"',
    )
    parser.add_argument(
        "--format", choices=["markdown", "json", "html"], default="markdown",
        help="Output format (default: markdown). html implies --grouped.",
    )
    parser.add_argument(
        "--grouped", action="store_true",
        help="Group rows by requirement-selection rule (Following / NFromArea)",
    )
    parser.add_argument(
        "--list-majors", action="store_true",
        help="List all available majors for the institution pair and exit",
    )

    args = parser.parse_args(argv)
    scraper = AssistScraper()

    if not args.list_majors and args.major is None:
        parser.error("--major is required unless --list-majors is used")

    try:
        if args.list_majors:
            majors = scraper.list_majors(args.cc, args.university, args.year)
            for m in majors:
                print(m)
            return

        if args.grouped or args.format == "html":
            groups = scraper.run_grouped(args.cc, args.university, args.major, args.year)
            title = f"{args.major} — {args.university}"
            if args.format == "json":
                print(scraper.to_json_grouped(groups))
            elif args.format == "html":
                print(scraper.to_html_grouped(groups, title=title))
            else:
                print(scraper.to_markdown_grouped(groups))
        else:
            records = scraper.run(args.cc, args.university, args.major, args.year)
            if args.format == "json":
                print(scraper.to_json(records))
            else:
                print(scraper.to_markdown(records))
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
