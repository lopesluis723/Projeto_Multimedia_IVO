#!/usr/bin/env python3
# bootstrapper.py - diz a cada no do overlay quem sao os seus vizinhos (Estrategia 2)
# Uso:  python3 -u bootstrapper.py --config cenario1.json
#
# Protocolo (TCP 5000, uma linha de JSON por mensagem):
#   no -> bootstrapper:  {"tipo": "REGISTO", "id": "O7"}
#   bootstrapper -> no:  {"tipo": "VIZINHOS", "id": "O7", "vizinhos": [{"id": "O6", "ip": "10.0.3.1"}]}
#                        ou {"tipo": "ERRO", "motivo": "id desconhecido"}
#   no -> bootstrapper:  {"tipo": "VIVO", "id": "O7"}       (sinal de vida, a cada 30 s)
#   no -> bootstrapper:  {"tipo": "SAIDA", "id": "O7"}      (ao sair)
# Abandono: quem sai com q avisa (SAIDA); quem morre de repente deixa de enviar VIVO e, ao fim
# de 90 s, aparece na lista (tecla l) como "sem sinal". Os vizinhos detetam-no muito antes (3 s).

import argparse
import json
import socket
import threading
import time

PORTA_BOOT = 5000     # TCP
SEM_SINAL = 90        # no sem VIVO ha 90 s (3 sinais) = provavelmente caiu


class Bootstrapper:
    def __init__(self, config, porta=PORTA_BOOT):
        with open(config) as f:
            self.nos = json.load(f)["nos"]    # id -> {"ip", "vizinhos", "maquina", "papel"}
        self.porta = porta
        self.registados = {}                  # id -> hora do registo
        self.ultimo_sinal = {}                # id -> hora (epoch) do ultimo REGISTO/VIVO
        self.lock = threading.Lock()

    def atender(self, conn, addr):
        # TCP e um fluxo de bytes: cada mensagem e uma linha de JSON terminada em \n
        try:
            with conn, conn.makefile("r") as f:
                conn.settimeout(5)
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
                            self.ultimo_sinal[no_id] = time.time()
                        info = self.nos[no_id]
                        papel = f"{info.get('papel', '')} em {info.get('maquina', '?')}".strip()
                        print(f"[+] {no_id} registado ({papel}, {addr[0]}) -> vizinhos {info['vizinhos']}")
                    conn.sendall((json.dumps(resp) + "\n").encode())

                elif msg.get("tipo") == "VIVO":
                    with self.lock:
                        if no_id in self.registados:
                            self.ultimo_sinal[no_id] = time.time()

                elif msg.get("tipo") == "SAIDA":
                    with self.lock:
                        self.registados.pop(no_id, None)
                        self.ultimo_sinal.pop(no_id, None)
                    print(f"[-] {no_id} saiu do overlay")
        except (OSError, ValueError) as e:
            print(f"[!] pedido invalido de {addr[0]}: {e}")

    def servir(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", self.porta))
        s.listen()
        while True:
            conn, addr = s.accept()
            # uma thread por ligacao, para atender varios nos ao mesmo tempo
            threading.Thread(target=self.atender, args=(conn, addr), daemon=True).start()

    def listar(self):
        agora = time.time()
        with self.lock:
            print(f"Nos no overlay ({len(self.registados)} de {len(self.nos)}):")
            for no_id in self.nos:
                hora = self.registados.get(no_id)
                info = self.nos[no_id]
                if hora:
                    ha = agora - self.ultimo_sinal.get(no_id, agora)
                    estado = f"registado as {hora}, ultimo sinal ha {ha:.0f} s"
                    if ha > SEM_SINAL:
                        estado += "  <- SEM SINAL (caiu?)"
                else:
                    estado = "-"
                print(f"  {no_id:4} {info.get('maquina', ''):4} {info.get('papel', ''):10} {estado}")

    def arrancar(self):
        threading.Thread(target=self.servir, daemon=True).start()
        print(f"[*] bootstrapper na porta TCP {self.porta}, {len(self.nos)} nos no cenario"
              f"  (l = nos registados, q = sair)")
        try:
            while True:
                try:
                    cmd = input().strip()
                except EOFError:
                    # sem teclado (arrancado em segundo plano): continua ate Ctrl+C / kill
                    while True:
                        time.sleep(3600)
                if cmd == "l":
                    self.listar()
                elif cmd == "q":
                    break
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Bootstrapper do overlay OTT (Estrategia 2)")
    p.add_argument("--config", required=True, help="ficheiro do cenario (ex.: cenario1.json)")
    p.add_argument("--porta", type=int, default=PORTA_BOOT, help=argparse.SUPPRESS)  # testes locais
    a = p.parse_args()
    Bootstrapper(a.config, a.porta).arrancar()
