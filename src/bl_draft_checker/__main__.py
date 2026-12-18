"""Allow ``python -m bl_draft_checker draft.json source.json``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
