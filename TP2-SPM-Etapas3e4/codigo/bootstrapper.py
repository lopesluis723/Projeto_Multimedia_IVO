#!/usr/bin/env python3
# bootstrapper.py - diz a cada no do overlay quem sao os seus vizinhos (Estrategia 2)
# Uso:  python3 -u bootstrapper.py --config cenario1.json

import argparse
import json
import socket
import threading
import time

PORTA_BOOT = 5000     # TCP


class Bootstrapper:
    def __init__(self, config):
        with open(config) as f:
            self.nos = json.load(f)["nos"]    # id -> {"ip", "vizinhos", ...}
        self.registados = {}                  # id -> hora do registo
        self.lock = threading.Lock()

    def atender(self, conn, addr):
        # TCP e um fluxo de bytes: cada mensagem e uma linha de JSON terminada em \n
        with conn, conn.makefile("r") as f:
            linha = f.readline()
            if not linha:
                return
            msg = json.loads(linha)
            no_id = msg.get("id")

            if msg.get("tipo") == "REGISTO":
                if no_id not in self.nos:
                    resp = {"tipo": "ERRO", "motivo": "id desconhecido"}
                    print(f"[!] REGISTO de id desconhecido '{no_id}' ({addr[0]})")
                else:
                    vizinhos = [{"id": v, "ip": self.nos[v]["ip"]} for v in self.nos[no_id]["vizinhos"]]
                    resp = {"tipo": "VIZINHOS", "id": no_id, "vizinhos": vizinhos}
                    with self.lock:
                        self.registados[no_id] = time.strftime("%H:%M:%S")
                    print(f"[+] {no_id} registado ({addr[0]}) -> vizinhos {self.nos[no_id]['vizinhos']}")
                conn.sendall((json.dumps(resp) + "\n").encode())

            elif msg.get("tipo") == "SAIDA":
                with self.lock:
                    self.registados.pop(no_id, None)
                print(f"[-] {no_id} saiu do overlay")

    def servir(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", PORTA_BOOT))
        s.listen()
        while True:
            conn, addr = s.accept()
            # uma thread por ligacao, para atender varios nos ao mesmo tempo
            threading.Thread(target=self.atender, args=(conn, addr), daemon=True).start()

    def arrancar(self):
        threading.Thread(target=self.servir, daemon=True).start()
        print(f"[*] bootstrapper na porta TCP {PORTA_BOOT}  (l = nos registados, q = sair)")
        try:
            while True:
                cmd = input().strip()
                if cmd == "l":
                    with self.lock:
                        print("Nos no overlay:")
                        for no_id, hora in self.registados.items():
                            print(f"  {no_id:4} registado as {hora}")
                elif cmd == "q":
                    break
        except (KeyboardInterrupt, EOFError):
            pass


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True)
    Bootstrapper(p.parse_args().config).arrancar()
