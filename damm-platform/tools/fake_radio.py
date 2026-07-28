#!/usr/bin/env python3
"""Radio DAMM simulado, para desenvolver sem equipamento real.

    python3 tools/fake_radio.py --port 11024

Emula o comportamento observado no equipamento:
  - aceita a sequencia de wake "!"
  - IGNORA o primeiro UMACSTATISTIC (por isso o script real envia 2x)
  - responde ao segundo com o bloco de estatisticas
"""

from __future__ import annotations

import argparse
import socketserver
import sys
import threading

RESPONSE = """UMAC STATISTIC
                                        MCCH   SCCH1  SCCH2  SCCH3
Current UL Opportunity Linearization :    120     60     30      0
Current UL Opportunity ReservdAccess :    450    220    110      0
Current UL Opportunity RandomAccess  :    300    150     75      0
Current UL Decoded ReservedAccess    :    430    210    105      0
Current UL Decoded RandomAccess      :    280    140     70      0
Current UL Undecodable RA above TH   :     12      6      3      0
Current UL Undecodable RA below TH   :      8      4      2      0
Current DL BSCH                      :    100     50     25      0
Current DL BNCH                      :     90     45     22      0
Current DL Signalling                :    600    300    150      0
Current DL Free                      :   1200    600    300      0
Current Calc offered traffic RA      :  12.5%   6.1%   3.0%   0.0%
Current Calc carried traffic RA      :  11.8%   5.9%   2.9%   0.0%
Current Calc carried traffic Uplink  :  45.2%  22.1%  11.0%   0.0%
Current Calc carried traffic Downlnk :  38.7%  19.3%   9.6%   0.0%
END
"""


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        seen = 0
        buf = b""
        self.request.settimeout(10)
        while True:
            try:
                data = self.request.recv(1024)
            except OSError:
                return
            if not data:
                return
            buf += data

            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode("ascii", "replace").strip()
                if not line:
                    continue

                if line == "!":
                    self.request.sendall(b"OK\r\n")
                elif "UMACSTATISTIC" in line.upper():
                    seen += 1
                    if seen == 1:
                        # primeiro envio ignorado, como no equipamento real
                        continue
                    self.request.sendall(
                        RESPONSE.replace("\n", "\r\n").encode("ascii"))
                else:
                    self.request.sendall(b"ERR unknown command\r\n")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=11024)
    args = ap.parse_args()

    server = Server((args.host, args.port), Handler)
    print("radio falso escutando em %s:%d" % (args.host, args.port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
