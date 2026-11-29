"""Loopback Flask instance for the optional browser acceptance checks."""
import shutil
import sys
from pathlib import Path

from werkzeug.serving import make_server

from app import CUBE_TRAINERS, create_trainer
from stages import STAGES
from storage import DATA


def main():
    root = Path(sys.argv[1])
    root.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DATA / "algorithms.json", root / "algorithms.json")
    (root / "obl").mkdir(exist_ok=True)
    shutil.copyfile(DATA / "obl" / "algorithms.json", root / "obl" / "algorithms.json")
    for stage in (*STAGES, *CUBE_TRAINERS):
        (root / stage).mkdir(exist_ok=True)
        shutil.copyfile(DATA / stage / "algorithms.json", root / stage / "algorithms.json")
    server = make_server("127.0.0.1", 0, lambda *_: (), threaded=True)
    server.app = create_trainer(root, port=server.server_port, stop=server.shutdown)
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
    server.server_close()


if __name__ == "__main__":
    main()
