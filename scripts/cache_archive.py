"""Cache transport CLI for both Actions markets (no Streamlit or API calls)."""
import argparse
from pathlib import Path

from screening.cache_archive import download_cache, pack_cache


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    pack = sub.add_parser("pack")
    pack.add_argument("--source", type=Path, default=Path("screening_cache.db"))
    pack.add_argument("--output", type=Path, default=Path(".ci-out/cache"))
    download = sub.add_parser("download")
    download.add_argument("--base-url", required=True)
    download.add_argument("--target", type=Path, default=Path("screening_cache.db"))
    args = parser.parse_args()
    if args.command == "pack":
        for path in pack_cache(args.source, args.output):
            print(f"{path.name}: {path.stat().st_size:,} bytes")
    else:
        try:
            count = download_cache(args.base_url, args.target)
        except FileNotFoundError as error:
            if str(error) != "no_remote":
                raise
            print("No existing remote cache (first run).")
        else:
            print(f"Cache downloaded: {count:,} bytes; database {args.target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
