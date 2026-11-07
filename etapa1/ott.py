#!/usr/bin/env python3
# ott.py - no da rede overlay (Fase 1, parte 1: vizinhos e HELLO)
# Uso:  python3 -u ott.py --id O5 --config cenario1.json

import argparse
import json
import socket
import threading
import time

PORTA = 6000          # porta UDP do overlay (igual em todos os nos)
PORTA_BOOT = 5000     # porta TCP do bootstrapper
INTERVALO_HELLO = 1   # envia HELLO a cada 1 s
TEMPO_MORTO = 3       # vizinho sem HELLO ha 3 s = inativo


class No:
    def __init__(self, ident, vizinhos, bootstrap=None):
        self.id = ident
        self.bootstrap = bootstrap     # IP do bootstrapper (None na Estrategia 1)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("0.0.0.0", PORTA))
        # tabela de vizinhos: id -> {"ip", "ultimo", "ativo", "atraso"}
        self.vizinhos = {}
        for v_id, v_ip in vizinhos.items():
            self.vizinhos[v_id] = {"ip": v_ip, "ultimo": 0, "ativo": False, "atraso": None}
        self.lock = threading.Lock()   # varias threads mexem na tabela
        self.a_correr = True
        # cada tipo de mensagem tem a sua funcao
        self.tratadores = {"HELLO": self.tratar_hello, "ADEUS": self.tratar_adeus}

    # ---------- envio e rececao ----------
    def enviar(self, ip, msg):
        # 1.o byte "C" = mensagem de controlo (JSON); "D" ficara para o video
        self.sock.sendto(b"C" + json.dumps(msg).encode(), (ip, PORTA))

    def receber(self):
        while self.a_correr:
            try:
                dados, (ip, _) = self.sock.recvfrom(65535)
            except OSError:
                break                       # socket fechado ao sair
            if dados[:1] != b"C":
                continue                    # dados de video: Fase 4
            msg = json.loads(dados[1:])
            tratador = self.tratadores.get(msg.get("tipo"))
            if tratador:
                tratador(msg, ip)

    # ---------- HELLO ----------
    def ciclo_hello(self):
        while self.a_correr:
            for v in list(self.vizinhos.values()):
                self.enviar(v["ip"], {"tipo": "HELLO", "de": self.id, "t": time.time()})
            time.sleep(INTERVALO_HELLO)

    def tratar_hello(self, msg, ip):
        v_id = msg["de"]                    # quem enviou vem no campo "de", nao no IP
        with self.lock:
            v = self.vizinhos.get(v_id)
            if v is None:
                return                      # nao e nosso vizinho: ignora
            v["ultimo"] = time.time()
            v["atraso"] = (time.time() - msg["t"]) * 1000   # em ms
            if not v["ativo"]:
                v["ativo"] = True
                print(f"[+] vizinho {v_id} ativo ({ip})")

    def tratar_adeus(self, msg, ip):
        with self.lock:
            v = self.vizinhos.get(msg["de"])
            if v and v["ativo"]:
                v["ativo"] = False
                print(f"[-] vizinho {msg['de']} saiu (ADEUS)")

    # ---------- vigiar vizinhos ----------
    def vigiar(self):
        while self.a_correr:
            agora = time.time()
            with self.lock:
                for v_id, v in self.vizinhos.items():
                    if v["ativo"] and agora - v["ultimo"] > TEMPO_MORTO:
                        v["ativo"] = False
                        print(f"[-] vizinho {v_id} caiu (sem HELLO ha {TEMPO_MORTO} s)")
            time.sleep(1)

    # ---------- comandos do teclado ----------
    def mostrar_vizinhos(self):
        print(f"Vizinhos de {self.id}:")
        with self.lock:
            for v_id, v in self.vizinhos.items():
                estado = "ativo" if v["ativo"] else "inativo"
                atraso = f"{v['atraso']:.2f} ms" if v["atraso"] is not None else "-"
                print(f"  {v_id:4} {v['ip']:12} {estado:8} atraso HELLO: {atraso}")

    def sair(self):
        for v in self.vizinhos.values():
            self.enviar(v["ip"], {"tipo": "ADEUS", "de": self.id})
        if self.bootstrap:
            try:
                falar_bootstrapper(self.bootstrap, {"tipo": "SAIDA", "id": self.id}, esperar_resposta=False)
            except OSError:
                pass                        # bootstrapper em baixo: nao faz mal
        self.a_correr = False
        self.sock.close()
        print(f"[*] {self.id} terminou")

    def arrancar(self):
        for funcao in (self.receber, self.ciclo_hello, self.vigiar):
            threading.Thread(target=funcao, daemon=True).start()
        print(f"[*] {self.id} a correr na porta UDP {PORTA}  (v = vizinhos, q = sair)")
        try:
            while True:
                cmd = input().strip()
                if cmd == "v":
                    self.mostrar_vizinhos()
                elif cmd == "q":
                    break
        except (KeyboardInterrupt, EOFError):
            pass
        self.sair()


# ---------- bootstrapper (Estrategia 2) ----------
def falar_bootstrapper(ip, msg, esperar_resposta=True):
    # abre uma ligacao TCP, envia uma linha de JSON e (opcionalmente) le a resposta
    with socket.create_connection((ip, PORTA_BOOT), timeout=3) as s:
        s.sendall((json.dumps(msg) + "\n").encode())
        if esperar_resposta:
            return json.loads(s.makefile("r").readline())


def pedir_vizinhos(ip_boot, ident):
    while True:
        try:
            resp = falar_bootstrapper(ip_boot, {"tipo": "REGISTO", "id": ident})
            if resp["tipo"] == "VIZINHOS":
                print(f"[*] registado no bootstrapper {ip_boot}")
                return {v["id"]: v["ip"] for v in resp["vizinhos"]}
            print(f"[!] bootstrapper recusou: {resp.get('motivo')}")
            raise SystemExit(1)
        except (OSError, ValueError):
            print("[!] bootstrapper nao responde, nova tentativa em 2 s")
            time.sleep(2)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--id", required=True)
    grupo = p.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--config", help="Estrategia 1: ler vizinhos do ficheiro")
    grupo.add_argument("--bootstrap", help="Estrategia 2: IP do bootstrapper")
    a = p.parse_args()

    if a.bootstrap:
        # Estrategia 2: pergunta os vizinhos ao bootstrapper
        vizinhos = pedir_vizinhos(a.bootstrap, a.id)
    else:
        # Estrategia 1 (manual): le os vizinhos do ficheiro do cenario
        with open(a.config) as f:
            nos = json.load(f)["nos"]
        vizinhos = {v: nos[v]["ip"] for v in nos[a.id]["vizinhos"]}
    No(a.id, vizinhos, a.bootstrap).arrancar()


if __name__ == "__main__":
    main()
