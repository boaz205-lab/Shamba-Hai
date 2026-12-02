from __future__ import annotations

import argparse
import sys

import uvicorn

from app.config import get_runtime_config, save_runtime_config
from app.services.free_apis import FreeAgriAPIs


def prompt_startup_config() -> None:
    """Interactively confirm local farm coordinates and AI prompt defaults at startup."""
    cfg = get_runtime_config()
    apis = FreeAgriAPIs()

    print("\n=== Shamba Hai Startup Configuration ===")
    print("Press Enter to keep the current default in [brackets].\n")

    loc_input = input(f"Farm town/sub-county or 'lat, lon' [{cfg['location']} ({cfg['lat']}, {cfg['lon']})]: ").strip()
    if loc_input:
        geo = apis.geocode_location(loc_input)
        cfg["location"] = geo["label"]
        cfg["lat"] = geo["lat"]
        cfg["lon"] = geo["lon"]
        print(f"  -> Resolved local weather coordinates: {cfg['location']} ({cfg['lat']}, {cfg['lon']}) via {geo['api']}")

    lang_input = input(f"Default language (auto/en/sw) [{cfg['language']}]: ").strip().lower()
    if lang_input in {"auto", "en", "sw"}:
        cfg["language"] = lang_input

    cur_input = input(f"Currency (KES/TZS/UGX/RWF/USD) [{cfg['currency']}]: ").strip().upper()
    if cur_input:
        cfg["currency"] = cur_input

    ctx_input = input(f"Farm prompt context (e.g. '2 acres, red volcanic soil') [{cfg['custom_prompt_context'] or 'none'}]: ").strip()
    if ctx_input:
        cfg["custom_prompt_context"] = ctx_input

    starter_input = input(f"Default starter prompt in UI [{cfg['starter_prompt'] or 'none'}]: ").strip()
    if starter_input:
        cfg["starter_prompt"] = starter_input

    saved = save_runtime_config(cfg)
    print(f"\nSaved startup config for {saved['location']} ({saved['lat']}, {saved['lon']}). Starting server...\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Start Shamba Hai backend with optional interactive setup prompt.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-prompt", action="store_true", help="Skip interactive startup configuration prompt")
    args = parser.parse_args()

    if not args.no_prompt and sys.stdin.isatty():
        prompt_startup_config()

    uvicorn.run("main:app", host=args.host, port=args.port, reload=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
