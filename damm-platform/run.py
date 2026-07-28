#!/usr/bin/env python3
"""Entrypoint da plataforma DAMM.

Exemplos
--------
    python run.py --seed                      # cria schema + comando UMAC
    python run.py                             # sobe API + coletor
    python run.py --host 0.0.0.0 --port 8080  # expoe na rede
    python run.py --no-collector              # so API (sem tocar nos radios)

Variaveis de ambiente
---------------------
    DAMM_DB      caminho do SQLite  (default: damm_platform.db)
    DAMM_TOKEN   se definido, exige header X-Auth-Token nas rotas /api e
                 nos exporters
"""

from __future__ import annotations

import argparse
import logging
import os
import sys

from dammplat import api, collector, db, seed as seed_mod


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Plataforma de coleta DAMM")
    parser.add_argument("--host", default=os.environ.get("DAMM_HOST", "127.0.0.1"),
                        help="interface de bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int,
                        default=int(os.environ.get("DAMM_PORT", "8787")),
                        help="porta HTTP (default: 8787)")
    parser.add_argument("--db", default=os.environ.get("DAMM_DB", "damm_platform.db"),
                        help="caminho do banco SQLite")
    parser.add_argument("--seed", action="store_true",
                        help="cria schema e o comando UMACSTATISTIC, depois sai")
    parser.add_argument("--no-collector", action="store_true",
                        help="nao inicia o agendador de coleta")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    log = logging.getLogger("dammplat")

    db.DEFAULT_DB_PATH = args.db
    db.init_db(args.db)

    if args.seed:
        result = seed_mod.seed(db_path=args.db)
        log.info("seed concluido: %s", result)
        return 0

    token = os.environ.get("DAMM_TOKEN") or None
    if token:
        log.info("autenticacao por token ATIVA (header X-Auth-Token)")
    elif args.host not in ("127.0.0.1", "localhost"):
        log.warning(
            "bind em %s SEM token. Defina DAMM_TOKEN antes de expor na rede.",
            args.host)

    worker = None
    if not args.no_collector:
        worker = collector.Collector(db_path=args.db)
        worker.start()

    server = api.build_server(args.host, args.port,
                              db_path=args.db, auth_token=token)
    log.info("HTTP em http://%s:%d  (UI /, metricas /metrics, influx /influx)",
             args.host, args.port)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("encerrando...")
    finally:
        server.shutdown()
        server.server_close()
        if worker:
            worker.stop()
            worker.join(timeout=3)

    return 0


if __name__ == "__main__":
    sys.exit(main())
