"""PyInstaller entry point."""
import sys
import traceback
from pathlib import Path

if __name__ == "__main__":
    try:
        from csk_radar.desktop import main
        if "--smoke" in sys.argv and "--tools" in sys.argv:
            from csk_radar.tools import check
            check()
        main()
    except Exception:
        if "--smoke" not in sys.argv:
            raise
        Path("smoke-error.log").write_text(traceback.format_exc(), encoding="utf8")
        sys.exit(1)
