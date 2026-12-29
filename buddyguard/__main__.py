import logging
import sys

from aiohttp import web

from .config import Config
from .server import create_app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config = Config.from_env()
    if sys.argv[1:2] == ["auth"]:
        from .auth import cli

        sys.exit(cli(sys.argv[2:], config.data_dir, config.name))
    # Pas de journal d'accès : il recopierait les jetons de session passés dans l'adresse.
    web.run_app(create_app(config), host=config.host, port=config.port, access_log=None)


if __name__ == "__main__":
    main()
