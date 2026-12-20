"""CLI entry point for the job digest agent."""

import argparse
import logging
import os
import sys

from personal_assistant.config import settings
from personal_assistant.db.models import init_db


def setup_logging():
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def cmd_run(args):
    """Run the digest pipeline once."""
    from personal_assistant.pipeline import run_digest

    run_digest()


def cmd_serve(args):
    """Start the FastAPI service (health + /run + scheduler)."""
    import uvicorn

    port = getattr(args, "port", None) or int(os.environ.get("PORT", settings.port))
    uvicorn.run("personal_assistant.server.app:app", host="0.0.0.0", port=port, log_level="info")


def cmd_init_db(args):
    """Initialize the database."""
    init_db()
    print("Database initialized.")


def main():
    setup_logging()

    parser = argparse.ArgumentParser(description="Job Digest Agent", prog="pa")
    subparsers = parser.add_subparsers(dest="command")

    p_run = subparsers.add_parser("run", help="Run the digest pipeline once")
    p_run.set_defaults(func=cmd_run)

    p_serve = subparsers.add_parser("serve", help="Start the FastAPI service + scheduler")
    p_serve.add_argument("--port", type=int, default=None, help="Port (default: $PORT or settings.port)")
    p_serve.set_defaults(func=cmd_serve)

    p_init = subparsers.add_parser("init-db", help="Initialize the database")
    p_init.set_defaults(func=cmd_init_db)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    init_db()
    args.func(args)


if __name__ == "__main__":
    main()
