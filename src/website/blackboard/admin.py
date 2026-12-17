"""Command-line tool for the Blackboard's owner."""

import argparse
from collections.abc import Sequence

from website.blackboard.store import DATABASE_NAME, BoardStore
from website.config import get_settings


def main(arguments: Sequence[str] | None = None) -> None:
    """Run the ``website-board`` command.

    Args:
        arguments: Command-line arguments; those of the process by default.

    Raises:
        SystemExit: If the arguments are not valid or the owner does not confirm.
    """
    parser = argparse.ArgumentParser(prog="website-board", description="Manage the Blackboard.")
    commands = parser.add_subparsers(dest="command", required=True)
    clear = commands.add_parser("clear", help="remove everything from the board")
    clear.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    options = parser.parse_args(arguments)

    path = get_settings().data_dir / DATABASE_NAME
    if not path.exists():  # Opening the store would create an empty board in the wrong place.
        raise SystemExit(f"There is no board at {path.resolve()}. Check WEBSITE_DATA_DIR.")
    store = BoardStore(path)
    if not options.yes:
        count = len(store.read().items)
        question = f"Permanently remove all {count} items from {path.resolve()}? [y/N] "
        if input(question).strip().casefold() not in {"y", "yes"}:
            raise SystemExit("Nothing was removed.")
    print(f"Removed {store.clear()} items.")
