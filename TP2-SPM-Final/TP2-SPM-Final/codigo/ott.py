#!/usr/bin/env python3
# ott.py - no da rede overlay
#   Fase 1: vizinhos, HELLO, bootstrapper
#   Fase 2 (passo 1): PROVA por inundacao controlada e tabela de metricas
#   Fase 2 (passo 2): media do atraso, variacao (jitter) e perdas
#   Fase 2 (passo 3): periodicidade adaptativa das PROVAs com ALERTA
#   Fase 3 (passo 1): ANUNCIO dos fluxos e tabela de rotas (inativas)
#   Fase 3 (passo 2): ATIVAR - o cliente pede o fluxo e as rotas ativam-se ate ao servidor
#   Fase 3 (passo 3): soft state (ATIVAR repetido a cada 2 s, destinos expiram em 6 s) e DESATIVAR
#   Fase 4 (passo 1): pacotes de teste (RTP) enviados pela arvore, com replicacao
#   Fase 4 (passo 2): video MJPEG (servidor) e janela de video (cliente, --cliente)
#   Fase 5 (passo 1): o cliente reavalia os servidores a cada 2 s e troca se o outro for melhor;
#                     PROVA e ANUNCIO levam o caminho, e um no ignora as que ja passaram por ele
#   Fase 5 (passo 2): troca sem cortes - servidores sincronizados pelo relogio e make-before-break
#   Fase 5 (passo 3): histerese tambem na escolha da origem das rotas (evita oscilacoes)
#   Fase 5 (passo 4): ALERTA so se a PROVA passar media + 4 x variacao + 5 ms (como o RTO do TCP)
# Uso:  python3 -u ott.py --id O5 --bootstrap 10.0.1.10
#       python3 -u ott.py --id O7 --bootstrap 10.0.1.10 --cliente
#       python3 -u ott.py --id O1 --bootstrap 10.0.1.10 --servidor --fluxo filme

import argparse
import json
import os
import queue
import socket
import threading
import time

from RtpPacket import RtpPacket   # pacote RTP do codigo de apoio (ProgEx)
from VideoStream import VideoStream  # leitura do ficheiro MJPEG (codigo de apoio)

PASTA = os.path.dirname(os.path.abspath(__file__))

PORTA = 6000          # porta UDP do overlay (igual em todos os nos)
PORTA_BOOT = 5000     # porta TCP do bootstrapper
INTERVALO_HELLO = 1   # envia HELLO a cada 1 s
TEMPO_MORTO = 3       # vizinho sem HELLO ha 3 s = inativo
T_INICIAL = 1        # o servidor comeca a enviar uma PROVA a cada 1 s...
T_MIN = 0.5          # ...desce para 0,5 s quando recebe um ALERTA...
T_MAX = 4            # ...e sobe ate 4 s quando a rede esta estavel
ESTAVEL = 10         # 10 s sem ALERTAs = rede estavel (o servidor duplica o T)
VALIDADE_PROVA = 3   # medida sem PROVA nova ha 3 x T deixa de contar
DEGRADA_K = 4        # degradacao: amostra > media + 4 x variacao...
DEGRADA_MIN_MS = 5   # ...+ 5 ms (limite que se adapta a quanto o caminho costuma variar,
                     # como o RTO do TCP, RFC 6298)
DEGRADA_AMOSTRAS = 5 # so ha ALERTAs depois de 5 PROVAs por este vizinho (ate la nao ha variacao)
ALERTA_INTERVALO = 2 # cada no envia no maximo 1 ALERTA por servidor a cada 2 s
PESO_NOVA = 0.2       # media: 20% vem da amostra nova, 80% da media antiga
JANELA_PERDAS = 20    # perdas contadas nas ultimas 20 PROVAs de cada servidor
INTERVALO_ANUNCIO = 2 # cada servidor anuncia os seus fluxos a cada 2 s
VALIDADE_ANUNCIO = 6  # caminho sem ANUNCIO ha 6 s deixa de contar
REFRESCAR_ATIVAR = 2  # rota ativa: repito o ATIVAR a minha origem a cada 2 s
VALIDADE_DESTINO = 6  # destino sem ATIVAR ha 6 s e retirado
PERIODO_PACOTE = 0.05 # o servidor envia um pacote a cada 50 ms (20 por segundo)
HISTERESE = 0.8       # cliente: so troca de servidor se o outro custar menos de 80% do atual...
HISTERESE_MIN_MS = 2  # ...e pelo menos 2 ms menos...
HISTERESE_VEZES = 3   # ...em 3 avaliacoes seguidas (3 x 2 s = 6 s)
TROCA_MAX = 2         # make-before-break: espero ate 2 s pelo 1.o pacote do servidor novo


def numero_no(ident):
    # "O12" -> 12: vai no campo SSRC do RTP para identificar o servidor de cada pacote
    return int("".join(c for c in ident if c.isdigit()) or 0)


class No:
    def __init__(self, ident, vizinhos, bootstrap=None, servidor=False, fluxo="filme",
                 video=None, cliente=False):
        self.video = video             # servidor: ficheiro MJPEG a enviar
        self.frames = []               # servidor: frames JPEG do video (lidos ao arrancar)
        self.cliente = cliente         # True: abre a janela de video
        self.fila = None               # cliente: fila de frames para a janela
        self.id = ident
        self.bootstrap = bootstrap     # IP do bootstrapper (None na Estrategia 1)
        self.servidor = servidor       # True se este no for um servidor de video
        self.fluxo = fluxo             # nome do fluxo que o servidor oferece
        self.seq_anuncio = 0           # numero do ultimo ANUNCIO enviado (so servidores)
        self.anuncios_vistos = {}      # (servidor, fluxo) -> (inicio, seq) do ultimo ANUNCIO
        # tabela de rotas: (servidor, fluxo) -> {"origem", "saltos": {vizinho: (saltos, hora)},
        #                                        "destinos": {vizinho: hora}, "estado"}
        self.rotas = {}
        if servidor:
            # o servidor tem a rota do seu proprio fluxo: a origem e ele proprio
            self.rotas[(ident, fluxo)] = {"origem": None, "saltos": {}, "destinos": {},
                                          "estado": "inativa", "recebidos": 0, "enviados": 0}
        self.a_ver = None              # cliente: (servidor, fluxo) que estou a ver
        self.quer_sair = False
        self.candidato = None          # cliente: servidor que parece melhor do que o atual...
        self.candidato_vezes = 0       # ...e ha quantas avaliacoes seguidas
        self.troca = None              # cliente, durante uma troca: {"antigo": servidor, "ate": hora}
        self.por_ip = {}               # IP de origem -> vizinho (aprendido com os HELLO)
        self.ssrc_servidor = {}        # SSRC dos pacotes RTP -> servidor (aprendido com os ANUNCIO)
        self.inicio = time.time()      # hora de arranque (distingue reinicios do servidor)
        self.seq = 0                   # numero da ultima PROVA enviada (so servidores)
        # metricas[servidor][vizinho] = {"atraso" (media), "amostra", "jitter", "saltos", "ultimo"}
        self.metricas = {}
        # ultima PROVA vista de cada servidor: servidor -> (inicio, seq)
        self.vistas = {}
        # numeros (seq) das PROVAs recebidas de cada servidor, para contar perdas
        self.recebidas = {}
        # periodicidade adaptativa
        self.intervalo = T_INICIAL      # T atual (so usado nos servidores)
        self.ultimo_alerta = 0          # servidor: quando recebeu o ultimo ALERTA
        self.ultima_mudanca = time.time()
        self.alertas_enviados = {}      # no: servidor -> quando lhe enviei o ultimo ALERTA
        self.t_servidor = {}            # no: servidor -> o T dele (vem nas PROVAs)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("0.0.0.0", PORTA))
        # tabela de vizinhos: id -> {"ip", "ultimo", "ativo", "atraso"}
        self.vizinhos = {}
        for v_id, v_ip in vizinhos.items():
            self.vizinhos[v_id] = {"ip": v_ip, "ultimo": 0, "ativo": False, "atraso": None}
        self.lock = threading.Lock()   # varias threads mexem na tabela
        self.a_correr = True
        # cada tipo de mensagem tem a sua funcao
        self.tratadores = {"HELLO": self.tratar_hello, "ADEUS": self.tratar_adeus,
                           "PROVA": self.tratar_prova, "ALERTA": self.tratar_alerta,
                           "ANUNCIO": self.tratar_anuncio, "ATIVAR": self.tratar_ativar,
                           "DESATIVAR": self.tratar_desativar}

    # ---------- envio e rececao ----------
    def enviar(self, ip, msg):
        # 1.o byte "C" = mensagem de controlo (JSON); "D" ficara para o video
        try:
            self.sock.sendto(b"C" + json.dumps(msg).encode(), (ip, PORTA))
        except OSError:
            pass                            # socket ja fechado (a sair) ou rede em baixo

    def receber(self):
        while self.a_correr:
            try:
                dados, (ip, _) = self.sock.recvfrom(65535)
            except OSError:
                break                       # socket fechado ao sair
            if dados[:1] == b"D":
                self.tratar_dados(dados, ip)  # dados (Fase 4)
                continue
            if dados[:1] != b"C":
                continue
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
            self.por_ip[ip] = v_id          # os dados nao trazem "de": reconheco-os pelo IP
            if not v["ativo"]:
                v["ativo"] = True
                print(f"[+] vizinho {v_id} ativo ({ip})")

    def tratar_adeus(self, msg, ip):
        with self.lock:
            v = self.vizinhos.get(msg["de"])
            if v and v["ativo"]:
                v["ativo"] = False
                print(f"[-] vizinho {msg['de']} saiu (ADEUS)")

    # ---------- PROVA (Fase 2): monitorizacao da rede ----------
    def ciclo_prova(self):
        # so corre nos servidores: cria uma PROVA nova a cada T segundos (T adaptativo)
        while self.a_correr:
            self.seq += 1
            prova = {"tipo": "PROVA", "de": self.id, "servidor": self.id,
                     "inicio": self.inicio, "seq": self.seq, "saltos": 0,
                     "t_envio": time.time(), "intervalo": self.intervalo,
                     "caminho": [self.id]}      # nos por onde a PROVA ja passou
            for v_id in self.vizinhos_ativos():
                self.enviar(self.vizinhos[v_id]["ip"], prova)

            # esperar T, aos bocadinhos: se chegar um ALERTA a meio, o T novo conta logo
            enviada = time.time()
            while self.a_correr and time.time() - enviada < self.intervalo:
                time.sleep(0.1)

            # rede estavel ha ESTAVEL segundos? entao duplica o T (ate T_MAX)
            agora = time.time()
            with self.lock:
                if (self.intervalo < T_MAX and agora - self.ultimo_alerta > ESTAVEL
                        and agora - self.ultima_mudanca > ESTAVEL):
                    self.intervalo = min(T_MAX, self.intervalo * 2)
                    self.ultima_mudanca = agora
                    print(f"[*] rede estavel: PROVA a cada {self.intervalo:g} s")

    def tratar_prova(self, msg, ip):
        v_id = msg["de"]            # vizinho que me passou a PROVA
        s = msg["servidor"]         # servidor que a criou
        if s == self.id or v_id not in self.vizinhos:
            return                  # e minha (deu a volta) ou de um desconhecido
        if self.id in msg.get("caminho", []):
            return                  # ja passou por mim: e uma copia que deu a volta e voltou.
                                    # nao conta, senao podia escolher como origem um caminho
                                    # que passa por mim proprio (ciclo)

        amostra = (time.time() - msg["t_envio"]) * 1000     # atraso desta PROVA, em ms
        degradou = None             # motivo de ALERTA, se a rede piorou

        # 1) apontar SEMPRE a medida por este vizinho
        with self.lock:
            m = self.metricas.setdefault(s, {}).get(v_id)
            if m is None:
                # primeira medida por este vizinho: a media comeca na propria amostra
                m = {"atraso": amostra, "jitter": 0.0, "n": 0}
                self.metricas[s][v_id] = m
            else:
                # piorou? a amostra passa o limite NORMAL deste caminho
                #   limite = media + 4 x variacao + 5 ms
                # caminho estavel (variacao pequena): limite baixo, um aumento pequeno ja conta
                # caminho que varia muito (ex.: com video): limite alto, os picos normais nao contam
                limite = m["atraso"] + DEGRADA_K * m["jitter"] + DEGRADA_MIN_MS
                if m["n"] >= DEGRADA_AMOSTRAS and amostra > limite:
                    degradou = (f"atraso {amostra:.0f} ms (media {m['atraso']:.0f} ms, "
                                f"limite {limite:.0f} ms) por {v_id}")
                # media movel: mistura 20% da amostra nova com 80% da media antiga
                m["jitter"] = (1 - PESO_NOVA) * m["jitter"] + PESO_NOVA * abs(amostra - m["atraso"])
                m["atraso"] = (1 - PESO_NOVA) * m["atraso"] + PESO_NOVA * amostra
            m["amostra"] = amostra
            m["n"] += 1
            m["saltos"] = msg["saltos"] + 1
            m["ultimo"] = time.time()
            # a medida fica antiga ao fim de 3 x T (o T vem na propria PROVA)
            m["validade"] = VALIDADE_PROVA * msg.get("intervalo", T_INICIAL)

            # 2) e nova? (servidor reiniciado = inicio maior; senao, seq maior)
            anterior = self.vistas.get(s, (0, 0))
            nova = (msg["inicio"], msg["seq"]) > anterior
            if nova:
                if msg["inicio"] != anterior[0]:
                    self.recebidas[s] = set()       # servidor (re)arrancou: recomeca a contagem
                elif msg["seq"] > anterior[1] + 1:
                    degradou = f"faltam {msg['seq'] - anterior[1] - 1} PROVA(s)"
                self.vistas[s] = (msg["inicio"], msg["seq"])
                self.t_servidor[s] = msg.get("intervalo", T_INICIAL)
            # apontar que esta PROVA chegou (por qualquer caminho) e esquecer as muito antigas
            if msg["inicio"] == self.vistas[s][0]:
                rec = self.recebidas.setdefault(s, set())
                rec.add(msg["seq"])
                ultimo_seq = self.vistas[s][1]
                for velho in [q for q in rec if q <= ultimo_seq - JANELA_PERDAS]:
                    rec.discard(velho)

        # 3) so reencaminho se for nova, e nunca para quem ma mandou
        if nova:
            copia = dict(msg, de=self.id, saltos=msg["saltos"] + 1,
                         caminho=msg.get("caminho", []) + [self.id])
            for outro in self.vizinhos_ativos():
                if outro != v_id:
                    self.enviar(self.vizinhos[outro]["ip"], copia)

        # 4) se a rede piorou, avisar o servidor
        if degradou:
            self.enviar_alerta(s, degradou)

    # ---------- ALERTA (Fase 2, passo 3): periodicidade adaptativa ----------
    def melhor_vizinho(self, s):
        # vizinho com menor atraso medio ate ao servidor s (so medidas recentes)
        agora = time.time()
        validas = {v: m for v, m in self.metricas.get(s, {}).items()
                   if agora - m["ultimo"] <= m["validade"]}
        return min(validas, key=lambda v: validas[v]["atraso"], default=None)

    def enviar_alerta(self, s, motivo):
        agora = time.time()
        with self.lock:
            if agora - self.alertas_enviados.get(s, 0) < ALERTA_INTERVALO:
                return                      # ja avisei ha pouco: nao inundar o servidor
            self.alertas_enviados[s] = agora
            destino = self.melhor_vizinho(s)
        if destino:
            print(f"[!] rede piorou ({motivo}): ALERTA para {s} via {destino}")
            self.enviar(self.vizinhos[destino]["ip"],
                        {"tipo": "ALERTA", "de": self.id, "servidor": s,
                         "detetado_por": self.id, "motivo": motivo, "saltos": 0})

    def tratar_alerta(self, msg, ip):
        s = msg["servidor"]
        if s == self.id:
            # sou o servidor: passo a enviar PROVAs mais depressa
            with self.lock:
                self.ultimo_alerta = time.time()
                if self.intervalo != T_MIN:
                    self.intervalo = T_MIN
                    self.ultima_mudanca = time.time()
                    print(f"[!] ALERTA de {msg['detetado_por']} ({msg['motivo']}): "
                          f"PROVA a cada {T_MIN:g} s")
            return
        # nao sou o servidor: passo o ALERTA ao meu melhor vizinho ate ele
        if msg["saltos"] >= 16:
            return                          # seguranca contra ciclos
        with self.lock:
            destino = self.melhor_vizinho(s)
        if destino and destino != msg["de"]:
            self.enviar(self.vizinhos[destino]["ip"],
                        dict(msg, de=self.id, saltos=msg["saltos"] + 1))

    # ---------- ANUNCIO e tabela de rotas (Fase 3, passo 1) ----------
    def ciclo_anuncio(self):
        # so corre nos servidores: diz a rede que fluxo tem, a cada 2 s e logo ao arrancar
        while self.a_correr:
            self.seq_anuncio += 1
            anuncio = {"tipo": "ANUNCIO", "de": self.id, "servidor": self.id,
                       "fluxo": self.fluxo, "inicio": self.inicio,
                       "seq": self.seq_anuncio, "ssrc": numero_no(self.id), "saltos": 0,
                       "caminho": [self.id]}    # nos por onde o ANUNCIO ja passou
            for v_id in self.vizinhos_ativos():
                self.enviar(self.vizinhos[v_id]["ip"], anuncio)
            time.sleep(INTERVALO_ANUNCIO)

    def tratar_anuncio(self, msg, ip):
        v_id, s, f = msg["de"], msg["servidor"], msg["fluxo"]
        if s == self.id or v_id not in self.vizinhos:
            return                          # e meu (deu a volta) ou de um desconhecido
        if self.id in msg.get("caminho", []):
            return                  # ja passou por mim: e uma copia que deu a volta e voltou.
                                    # nao conta, senao podia escolher como origem um caminho
                                    # que passa por mim proprio (ciclo)
        chave = (s, f)
        with self.lock:
            self.ssrc_servidor[msg["ssrc"]] = s     # para saber de que servidor e cada pacote RTP
            # 1) primeiro ANUNCIO deste fluxo: cria a rota, ainda INATIVA
            rota = self.rotas.get(chave)
            if rota is None:
                rota = {"origem": None, "saltos": {}, "destinos": {}, "estado": "inativa",
                        "recebidos": 0, "enviados": 0}
                self.rotas[chave] = rota
                print(f"[r] nova rota: fluxo '{f}' do servidor {s} (inativa)")
            # 2) apontar a que distancia (saltos) fica o servidor por este vizinho
            rota["saltos"][v_id] = (msg["saltos"] + 1, time.time())
            # 3) escolher a origem (vizinho a montante, a caminho do servidor)
            nova_origem = self.escolher_origem(s, rota)
            pedir_a_nova = False
            if nova_origem != rota["origem"]:
                if rota["origem"] is not None:
                    print(f"[r] fluxo '{f}' de {s}: origem {rota['origem']} -> {nova_origem}")
                    # rota ativa: peco logo a nova origem; a antiga deixa de receber
                    # ATIVARs e solta-se sozinha ao fim de VALIDADE_DESTINO segundos
                    pedir_a_nova = rota["estado"] == "ativa" and nova_origem is not None
                rota["origem"] = nova_origem
            # 4) e um ANUNCIO novo? (mesma regra da PROVA)
            nova = (msg["inicio"], msg["seq"]) > self.anuncios_vistos.get(chave, (0, 0))
            if nova:
                self.anuncios_vistos[chave] = (msg["inicio"], msg["seq"])
        if pedir_a_nova:
            self.enviar_ativar(s, f, nova_origem)
        # 5) inundacao controlada: so reencaminho se for novo, e nunca para quem mo mandou
        if nova:
            copia = dict(msg, de=self.id, saltos=msg["saltos"] + 1,
                         caminho=msg.get("caminho", []) + [self.id])
            for outro in self.vizinhos_ativos():
                if outro != v_id:
                    self.enviar(self.vizinhos[outro]["ip"], copia)

    def escolher_origem(self, s, rota):
        # a origem e o melhor vizinho da Fase 2 (menor atraso medio ate ao servidor);
        # enquanto nao houver medidas, e o vizinho com menos saltos ate ele
        # (chamada com self.lock ja tomado)
        atual = rota["origem"]
        melhor = self.melhor_vizinho(s)
        if melhor is not None and melhor in rota["saltos"] and self.vizinhos[melhor]["ativo"]:
            if atual is None or atual == melhor:
                return melhor
            # HISTERESE: so troco de origem se a nova for CLARAMENTE melhor
            # (menos de 80% do custo da atual e pelo menos 2 ms menos). Com dois caminhos
            # empatados (ex.: 30 contra 30 ms) a origem fica onde esta, em vez de saltar
            c_atual = self.atraso_por(s, atual)
            c_melhor = self.atraso_por(s, melhor)
            if c_atual is None:
                return melhor           # a origem atual morreu ou deixou de ter medidas: troco ja
            if c_melhor < HISTERESE * c_atual and c_atual - c_melhor >= HISTERESE_MIN_MS:
                return melhor
            return atual
        # ainda sem PROVAs: o vizinho com menos saltos (mantendo a atual se empatar)
        agora = time.time()
        recentes = {v: n for v, (n, hora) in rota["saltos"].items()
                    if agora - hora <= VALIDADE_ANUNCIO and self.vizinhos[v]["ativo"]}
        if not recentes:
            return None
        if atual in recentes and recentes[atual] <= min(recentes.values()):
            return atual
        return min(recentes, key=recentes.get)

    def atraso_por(self, s, v):
        # atraso medio ate ao servidor s pelo vizinho v, ou None se a medida e antiga ou v morreu
        m = self.metricas.get(s, {}).get(v)
        if m is None or time.time() - m["ultimo"] > m["validade"] or not self.vizinhos[v]["ativo"]:
            return None
        return m["atraso"]

    # ---------- ATIVAR (Fase 3, passo 2): o cliente pede, as rotas ativam-se ----------
    def custo(self, s, rota):
        # custo de chegar ao servidor s pela origem desta rota:
        # atraso medio das PROVAs (Fase 2); sem medidas, conta so os saltos
        origem = rota["origem"]
        if origem is None:
            return (float("inf"), float("inf"))
        m = self.metricas.get(s, {}).get(origem)
        if m is None or time.time() - m["ultimo"] > m["validade"] or not self.vizinhos[origem]["ativo"]:
            atraso = float("inf")       # sem medida, medida antiga (servidor calado) ou vizinho morto
        else:
            atraso = m["atraso"]
        return (atraso, rota["saltos"][origem][0])

    def pedir(self, f):
        # comando "p <fluxo>": escolhe o servidor de menor custo que tem este fluxo
        with self.lock:
            candidatos = {s: self.custo(s, rota) for (s, fl), rota in self.rotas.items()
                          if fl == f and rota["origem"] is not None}
            if not candidatos:
                print(f"[!] ninguem anunciou o fluxo '{f}' (ou ainda nao ha caminho)")
                return
            s = min(candidatos, key=candidatos.get)
            rota = self.rotas[(s, f)]
            rota["estado"] = "ativa"         # sou cliente: a rota passa a ativa ca em baixo
            self.a_ver = (s, f)
            origem = rota["origem"]
        atraso = candidatos[s][0]
        info = f"{atraso:.1f} ms" if atraso != float("inf") else f"{candidatos[s][1]} saltos"
        print(f"[>] peco o fluxo '{f}' ao servidor {s} ({info}) via {origem}")
        self.enviar_ativar(s, f, origem)

    def enviar_ativar(self, s, f, origem):
        self.enviar(self.vizinhos[origem]["ip"],
                    {"tipo": "ATIVAR", "de": self.id, "servidor": s, "fluxo": f,
                     "caminho": [self.id]})

    def enviar_desativar(self, s, f, origem):
        if origem is not None:
            self.enviar(self.vizinhos[origem]["ip"],
                        {"tipo": "DESATIVAR", "de": self.id, "servidor": s, "fluxo": f})

    def tratar_ativar(self, msg, ip):
        c, s, f = msg["de"], msg["servidor"], msg["fluxo"]
        if self.id in msg["caminho"]:
            print(f"[!] ATIVAR em ciclo descartado (caminho {msg['caminho']})")
            return
        with self.lock:
            rota = self.rotas.get((s, f))
            if rota is None:
                print(f"[!] ATIVAR de {c} para '{f}' de {s}, mas nao conheco essa rota")
                return
            # 1) quem me pediu passa a ser um destino (com a hora do pedido)
            novo_destino = c not in rota["destinos"]
            rota["destinos"][c] = time.time()
            # 2) se a rota ja estava ativa, o fluxo ja me chega: nao preciso de pedir acima
            estava_ativa = rota["estado"] == "ativa"
            rota["estado"] = "ativa"
            origem = rota["origem"]
        if novo_destino:
            print(f"[r] '{f}' de {s}: {c} juntou-se aos destinos "
                  f"{'(ja estava ativa: replico aqui)' if estava_ativa else ''}")
        if s == self.id:
            if not estava_ativa:
                print(f"[*] sou o servidor: comeco a enviar '{f}' (Fase 4)")
            return
        if not estava_ativa:
            # 3) rota acabada de ativar: passo o pedido a minha origem, a caminho do servidor
            self.enviar(self.vizinhos[origem]["ip"],
                        dict(msg, de=self.id, caminho=msg["caminho"] + [self.id]))

    # ---------- soft state e DESATIVAR (Fase 3, passo 3) ----------
    def precisa(self, chave, rota):
        # a rota continua necessaria se tem destinos ou se eu proprio estou a ver o fluxo
        if self.troca and self.a_ver and chave == (self.troca["antigo"], self.a_ver[1]):
            return True             # make-before-break: ainda recebo do servidor antigo
        return bool(rota["destinos"]) or self.a_ver == chave

    def ciclo_rotas(self):
        # a cada 2 s: retira destinos calados, desativa rotas sem ninguem e refresca as outras
        while self.a_correr:
            time.sleep(REFRESCAR_ATIVAR)
            agora = time.time()
            refrescar, podar = [], []
            with self.lock:
                for (s, f), rota in self.rotas.items():
                    # 1) destinos sem ATIVAR ha mais de 6 s (cliente saiu, no morreu, mudou de caminho)
                    for d, hora in list(rota["destinos"].items()):
                        if agora - hora > VALIDADE_DESTINO:
                            del rota["destinos"][d]
                            print(f"[r] '{f}' de {s}: {d} retirado dos destinos (sem ATIVAR ha "
                                  f"{VALIDADE_DESTINO} s)")
                    if rota["estado"] != "ativa":
                        continue
                    # 2) ninguem precisa da rota: fica inativa e aviso logo acima (DESATIVAR),
                    #    para a poda nao demorar 6 s em cada salto
                    if not self.precisa((s, f), rota):
                        rota["estado"] = "inativa"
                        print(f"[r] '{f}' de {s}: sem destinos, rota inativa"
                              f"{' (paro de enviar)' if s == self.id else ''}")
                        if s != self.id:
                            podar.append((s, f, rota["origem"]))
                        continue
                    # 3) continua precisa: refresco o pedido a minha origem
                    if s != self.id and rota["origem"] is not None:
                        refrescar.append((s, f, rota["origem"]))
            for s, f, origem in refrescar:
                self.enviar_ativar(s, f, origem)
            for s, f, origem in podar:
                self.enviar_desativar(s, f, origem)
            self.avaliar_servidor()     # cliente: continuo no melhor servidor?

    # ---------- troca de servidor (Fase 5, passo 1) ----------
    def avaliar_servidor(self):
        # cliente: a cada 2 s compara o custo do servidor atual com o dos outros que tem o fluxo
        with self.lock:
            if self.a_ver is None:
                return
            atual, f = self.a_ver
            troca = self.troca
            if troca and time.time() > troca["ate"]:
                self.troca = None               # o novo nao chegou a tempo: largo o antigo na mesma
        if troca:
            if time.time() > troca["ate"]:
                print(f"[s] o video do {atual} nao chegou em {TROCA_MAX} s: largo o {troca['antigo']} na mesma")
                self.largar_servidor(troca["antigo"], f)
            return                              # durante uma troca nao comeco outra
        with self.lock:
            custos = {s: self.custo(s, rota)[0] for (s, fl), rota in self.rotas.items()
                      if fl == f and rota["origem"] is not None and s != self.id}
        if not custos:
            return
        melhor = min(custos, key=custos.get)
        c_atual, c_melhor = custos.get(atual, float("inf")), custos[melhor]
        # o outro e CLARAMENTE melhor? (80% do custo atual e pelo menos 2 ms menos)
        claramente = (melhor != atual and c_melhor < float("inf")
                      and (c_atual == float("inf")
                           or (c_melhor < HISTERESE * c_atual
                               and c_atual - c_melhor >= HISTERESE_MIN_MS)))
        if not claramente:
            self.candidato, self.candidato_vezes = None, 0
            return
        # tem de o ser em 3 avaliacoes seguidas (6 s), para nao trocar por um pico isolado;
        # se o atual deixou de responder (custo infinito), troca logo
        if melhor == self.candidato:
            self.candidato_vezes += 1
        else:
            self.candidato, self.candidato_vezes = melhor, 1
        if self.candidato_vezes >= HISTERESE_VEZES or c_atual == float("inf"):
            txt_atual = f"{c_atual:.1f} ms" if c_atual != float("inf") else "sem resposta"
            print(f"[s] o servidor {melhor} esta melhor ({c_melhor:.1f} ms contra {txt_atual} "
                  f"do {atual}): troco")
            self.trocar_servidor(melhor)
            self.candidato, self.candidato_vezes = None, 0

    def trocar_servidor(self, novo):
        with self.lock:
            antigo, f = self.a_ver
            rota_nova = self.rotas[(novo, f)]
            rota_antiga = self.rotas[(antigo, f)]
            # 1) passo a ver o novo: a rota nova fica ativa e peco-lhe o fluxo
            self.a_ver = (novo, f)
            rota_nova["estado"] = "ativa"
            origem_nova = rota_nova["origem"]
            # 2) make-before-break: NAO largo ja o antigo. Continuo a receber dele e so o largo
            #    quando chegar o 1.o pacote do novo (ou ao fim de TROCA_MAX segundos)
            self.troca = {"antigo": antigo, "ate": time.time() + TROCA_MAX}
        self.enviar_ativar(novo, f, origem_nova)

    def largar_servidor(self, antigo, f):
        # larga a rota do servidor antigo (se mais ninguem abaixo de mim a quiser)
        with self.lock:
            rota = self.rotas[(antigo, f)]
            largar = rota["estado"] == "ativa" and not self.precisa((antigo, f), rota)
            if largar:
                rota["estado"] = "inativa"
            origem = rota["origem"]
        if largar:
            self.enviar_desativar(antigo, f, origem)

    def tratar_desativar(self, msg, ip):
        # um destino ja nao quer o fluxo: retiro-o logo, sem esperar os 6 s
        c, s, f = msg["de"], msg["servidor"], msg["fluxo"]
        with self.lock:
            rota = self.rotas.get((s, f))
            if rota is None or c not in rota["destinos"]:
                return
            del rota["destinos"][c]
            print(f"[r] '{f}' de {s}: {c} saiu dos destinos (DESATIVAR)")
            podar = rota["estado"] == "ativa" and not self.precisa((s, f), rota)
            if podar:
                rota["estado"] = "inativa"
                print(f"[r] '{f}' de {s}: sem destinos, rota inativa"
                      f"{' (paro de enviar)' if s == self.id else ''}")
            origem = rota["origem"]
        if podar and s != self.id:
            self.enviar_desativar(s, f, origem)   # ninguem abaixo de mim quer: aviso acima

    def deixar_de_ver(self):
        # comando "s": o cliente deixa de ver o fluxo
        with self.lock:
            if self.a_ver is None:
                print("[!] nao estou a ver nenhum fluxo")
                return
            s, f = self.a_ver
            self.a_ver = None
            troca, self.troca = self.troca, None
            rota = self.rotas[(s, f)]
            podar = not self.precisa((s, f), rota)
            if podar:
                rota["estado"] = "inativa"
            origem = rota["origem"]
        print(f"[<] deixei de ver '{f}' de {s}")
        if podar:
            self.enviar_desativar(s, f, origem)
        if troca:
            self.largar_servidor(troca["antigo"], f)

    # ---------- DADOS (Fase 4, passo 1): pacotes de teste pela arvore ----------
    def emitir(self):
        # so corre nos servidores: a cada 50 ms, se a rota estiver ativa, envia um pacote
        # RTP para cada destino. Formato: "D" | tamanho do nome do fluxo | fluxo | pacote RTP
        rota = self.rotas[(self.id, self.fluxo)]
        nome = self.fluxo.encode()
        cabecalho = b"D" + bytes([len(nome)]) + nome
        # o frame a enviar e escolhido pelo RELOGIO: k = hora / 50 ms. Assim, dois servidores
        # enviam o mesmo frame, com o mesmo numero, no mesmo instante (no CORE todos os nos
        # usam o relogio da VM), e o video continua a avancar mesmo quando ninguem esta a ver
        k = int(time.time() / PERIODO_PACOTE) + 1
        while self.a_correr:
            espera = k * PERIODO_PACOTE - time.time()
            if espera > 0:
                time.sleep(espera)
            seq = k % 65536
            k += 1
            with self.lock:
                if rota["estado"] != "ativa":
                    continue                # ninguem pediu: nao envio nada
                destinos = [d for d in rota["destinos"] if self.vizinhos[d]["ativo"]]
            rtp = RtpPacket()
            # carga: o proximo frame JPEG do video (em ciclo); sem video, um texto de teste
            if self.frames:
                carga = self.frames[(k - 1) % len(self.frames)]
            else:
                carga = f"pacote {seq} do servidor {self.id}".encode()
            rtp.encode(2, 0, 0, 0, seq, 0, 26, numero_no(self.id), carga)
            pacote = cabecalho + rtp.getPacket()
            for d in destinos:              # uma copia para cada destino
                self.enviar_dados(d, pacote)
            with self.lock:
                rota["enviados"] += len(destinos)

    def enviar_dados(self, v_id, pacote):
        try:
            self.sock.sendto(pacote, (self.vizinhos[v_id]["ip"], PORTA))
        except OSError:
            pass

    def tratar_dados(self, dados, ip):
        # 1) desmontar: nome do fluxo, numero de sequencia e SSRC (servidor) do RTP
        n = dados[1]
        f = dados[2:2 + n].decode(errors="replace")
        rtp = RtpPacket()
        rtp.decode(dados[2 + n:])
        with self.lock:
            v = self.por_ip.get(ip)                 # vizinho que me enviou o pacote
            ssrc = int.from_bytes(rtp.header[8:12], "big")  # bytes 8 a 11 do cabecalho RTP
            s = self.ssrc_servidor.get(ssrc)        # servidor que o criou
            rota = self.rotas.get((s, f))
            # 2) so aceito pacotes que venham da ORIGEM da rota (evita duplicados e ciclos)
            if rota is None or v is None or v != rota["origem"]:
                return
            rota["recebidos"] += 1
            # 3) uma copia para cada destino (menos para quem mo mandou)
            destinos = [d for d in rota["destinos"] if d != v and self.vizinhos[d]["ativo"]]
            rota["enviados"] += len(destinos)
            sou_cliente = self.a_ver == (s, f)
            concluir = None
            if self.troca and self.a_ver and f == self.a_ver[1]:
                if s == self.a_ver[0]:
                    concluir = self.troca["antigo"]     # 1.o pacote do servidor NOVO: ja posso largar o antigo
                    self.troca = None
                elif s == self.troca["antigo"]:
                    sou_cliente = True                  # o novo ainda nao chegou: continuo a ver o antigo
        for d in destinos:
            self.enviar_dados(d, dados)
        if concluir:
            print(f"[s] ja chega video do {s}: largo o {concluir} (troca sem cortes)")
            self.largar_servidor(concluir, f)
        # 4) sou o cliente: entrego o frame a janela (e escrevo 1 linha em cada 20 pacotes)
        if sou_cliente:
            if self.fila is not None:
                try:
                    self.fila.put_nowait((rtp.seqNum(), s, rtp.getPayload()))
                except queue.Full:
                    pass                    # a janela esta atrasada: perde-se este frame
            if rtp.seqNum() % 20 == 0:
                print(f"[d] recebi o pacote {rtp.seqNum()} do servidor {s} "
                      f"({len(rtp.getPayload())} bytes) via {v}")

    def mostrar_rotas(self):
        with self.lock:
            if self.servidor:
                print(f"Sou servidor do fluxo '{self.fluxo}'")
            if not self.rotas:
                print("Ainda nao chegou nenhum ANUNCIO")
                return
            for (s, f), rota in self.rotas.items():
                if s == self.id:
                    origem, metrica = "local", 0      # a minha propria rota de servidor
                else:
                    origem = rota["origem"] or "-"
                    metrica = rota["saltos"][rota["origem"]][0] if rota["origem"] else "-"
                destinos = list(rota["destinos"])
                if self.a_ver == (s, f):
                    destinos.append("(eu, cliente)")
                print(f"{{Fonte: {s}, Fluxo: {f}, Origem: {origem}, Metrica: {metrica}, "
                      f"Destinos: {', '.join(destinos) or '-'}, Estado: {rota['estado']}}}"
                      f"   pacotes: recebidos {rota['recebidos']}, enviados {rota['enviados']}")

    def vizinhos_ativos(self):
        with self.lock:
            return [v_id for v_id, v in self.vizinhos.items() if v["ativo"]]

    def perdas(self, s):
        # fracao das ultimas JANELA_PERDAS PROVAs do servidor s que nao chegaram
        ultimo_seq = self.vistas[s][1]
        esperadas = range(max(1, ultimo_seq - JANELA_PERDAS + 1), ultimo_seq + 1)
        chegaram = sum(1 for q in esperadas if q in self.recebidas.get(s, ()))
        return 1 - chegaram / len(esperadas)

    def mostrar_metricas(self):
        agora = time.time()
        with self.lock:
            if self.servidor:
                print(f"Sou servidor: envio uma PROVA a cada {self.intervalo:g} s")
            if not self.metricas and not self.servidor:
                print("Ainda nao chegou nenhuma PROVA")
            for s, por_vizinho in self.metricas.items():
                # so contam medidas recentes (ate 3 x T sem PROVA nova por esse vizinho)
                validas = {v: m for v, m in por_vizinho.items()
                           if agora - m["ultimo"] <= m["validade"]}
                # o melhor e o de menor atraso MEDIO (nao o da ultima amostra)
                melhor = self.melhor_vizinho(s)
                print(f"Servidor {s}:  PROVA a cada {self.t_servidor.get(s, T_INICIAL):g} s,"
                      f"  perdas {self.perdas(s) * 100:.0f}% (ultimas {JANELA_PERDAS} PROVAs)")
                for v, m in por_vizinho.items():
                    estado = "<- melhor" if v == melhor else ("" if v in validas else "(antiga)")
                    print(f"  por {v:4} media {m['atraso']:7.2f} ms  (ultima {m['amostra']:7.2f})"
                          f"  variacao {m['jitter']:5.2f} ms  {m['saltos']} saltos  {estado}")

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
        if self.a_ver:
            self.deixar_de_ver()            # avisa a montante antes de sair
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
        if self.servidor:
            if os.path.exists(self.video):
                self.frames = carregar_frames(self.video)
                print(f"[*] video {os.path.basename(self.video)}: {len(self.frames)} frames "
                      f"(repete em ciclo)")
            else:
                print(f"[!] nao encontrei o video {self.video}: envio pacotes de texto")
        funcoes = [self.receber, self.ciclo_hello, self.vigiar, self.ciclo_rotas]
        if self.servidor:
            funcoes.append(self.ciclo_prova)     # so os servidores criam PROVAs...
            funcoes.append(self.ciclo_anuncio)   # ...e ANUNCIOs...
            funcoes.append(self.emitir)          # ...e enviam os dados
        for funcao in funcoes:
            threading.Thread(target=funcao, daemon=True).start()
        papel = "SERVIDOR" if self.servidor else "no"
        print(f"[*] {self.id} ({papel}) na porta UDP {PORTA}  "
              f"(v = vizinhos, m = metricas, r = rotas, p <fluxo> = pedir, "
              f"s = deixar de ver, q = sair)")
        janela = abrir_janela(self) if self.cliente else None
        if janela is None:
            self.ler_teclado()          # sem janela: o teclado fica na thread principal
        else:
            # o Tkinter tem de correr na thread principal: o teclado passa para outra thread
            threading.Thread(target=self.ler_teclado, daemon=True).start()
            try:
                janela.correr()
            except KeyboardInterrupt:
                pass
        self.sair()

    def ler_teclado(self):
        try:
            while self.a_correr:
                cmd = input().strip()
                if cmd == "v":
                    self.mostrar_vizinhos()
                elif cmd == "m":
                    self.mostrar_metricas()
                elif cmd == "r":
                    self.mostrar_rotas()
                elif cmd == "s":
                    self.deixar_de_ver()
                elif cmd.startswith("p"):
                    partes = cmd.split()
                    self.pedir(partes[1] if len(partes) > 1 else "filme")
                elif cmd == "q":
                    break
        except (KeyboardInterrupt, EOFError):
            pass
        self.quer_sair = True           # avisa a janela (se houver) para fechar


# ---------- video (Fase 4, passo 2) ----------
def carregar_frames(caminho):
    # le o video todo para memoria (lista de frames JPEG), com o VideoStream do codigo de apoio
    try:
        video = VideoStream(caminho)
    except OSError as e:
        raise SystemExit(f"[!] nao consigo abrir o video {caminho}: {e}")
    frames = []
    while True:
        frame = video.nextFrame()
        if not frame:
            break
        frames.append(frame)
    return frames


def abrir_janela(no):
    # tenta abrir a janela de video; se nao der (sem ecra ou sem bibliotecas), so texto
    if not os.environ.get("DISPLAY"):
        os.environ["DISPLAY"] = ":0"    # nos do CORE: usar o ecra da VM
    try:
        from janela import Janela
        return Janela(no)
    except Exception as e:
        print(f"[!] nao consegui abrir a janela de video ({e})")
        print("    na VM (fora do CORE) corre:  xhost +local:")
        print("    o cliente continua a funcionar, mas so com texto")
        return None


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
    p.add_argument("--servidor", action="store_true", help="este no e um servidor (envia PROVAs)")
    p.add_argument("--fluxo", default="filme", help="nome do fluxo que o servidor oferece")
    p.add_argument("--video", default=os.path.join(PASTA, "movie.Mjpeg"),
                   help="servidor: ficheiro MJPEG a enviar (por omissao, movie.Mjpeg nesta pasta)")
    p.add_argument("--cliente", action="store_true", help="abre a janela de video")
    a = p.parse_args()

    if a.bootstrap:
        # Estrategia 2: pergunta os vizinhos ao bootstrapper
        vizinhos = pedir_vizinhos(a.bootstrap, a.id)
    else:
        # Estrategia 1 (manual): le os vizinhos do ficheiro do cenario
        with open(a.config) as f:
            nos = json.load(f)["nos"]
        vizinhos = {v: nos[v]["ip"] for v in nos[a.id]["vizinhos"]}
    No(a.id, vizinhos, a.bootstrap, a.servidor, a.fluxo, a.video, a.cliente).arrancar()


if __name__ == "__main__":
    main()
