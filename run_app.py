"""Local-only startup with one configuration loader and no duplicate listener."""

import argparse
import socket

from app import create_app


def main(*, demo=False):
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 5000))
    except OSError:
        print("Port 5000 is already in use or unavailable. No server was started or stopped.")
        return 1
    app = create_app()
    if demo:
        from app.demo_setup import activate_demo
        try:
            activate_demo(app)
        except ValueError as error:
            print(error)
            return 1
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False, load_dotenv=False)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="activate approved, pre-provisioned local demo stores")
    raise SystemExit(main(demo=parser.parse_args().demo))
