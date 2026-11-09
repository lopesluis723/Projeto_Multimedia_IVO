#!/usr/bin/env python3
# ott.py - no da rede overlay do servico OTT (TP2 de SPM, 2026/27)
#
# O MESMO programa serve para todos os papeis (o papel vem dos argumentos):
#   no intermedio:  python3 -u ott.py --id O5  --bootstrap 10.0.1.10
#   servidor:       python3 -u ott.py --id O1  --bootstrap 10.0.1.10 --servidor
#   cliente:        python3 -u ott.py --id O7  --bootstrap 10.0.1.10 --cliente
# Estrategia 1 (sem bootstrapper): trocar "--bootstrap 10.0.1.10" por "--config cenario1.json".
#
#   Fase 1 (Etapa 1): vizinhos, HELLO, ADEUS, registo no bootstrapper
#   Fase 2 (Etapa 2): PROVA por inundacao controlada, metricas, custo, ALERTA, T adaptativo
#   Fase 3 (Etapa 3): ANUNCIO, tabela de rotas, ATIVAR/DESATIVAR pelo percurso inverso,
#                     estado suave e troca de caminho sem cortes (make-before-break)
#   Fase 4 (Etapa 4): video RTP (movie.Mjpeg) pela arvore de distribuicao, janela no cliente
#   Fase 5 (Etapa 5): registos CSV na pasta logs/ (graficos com analise/graficos.py)
#
# Teclas: v = vizinhos, m = metricas, r = rotas, a = ver video, p = parar video,
#         x = marca no registo (ex.: instante da degradacao), h = ajuda, q = sair

import argparse
import collections
import csv
import json
import os
import queue
import signal
import socket
import sys
import threading
import time
import traceback

from RtpPacket import RtpPacket
from VideoStream import VideoStream

PASTA = os.path.dirname(os.path.abspath(__file__))
PASTA_LOGS = os.path.join(PASTA, "logs")
VIDEO_POR_OMISSAO = os.path.join(PASTA, "video", "movie.Mjpeg")

# ---------- Fase 1: overlay ----------
PORTA = 6000           # porta UDP do overlay (igual em todos os nos)
PORTA_BOOT = 5000      # porta TCP do bootstrapper
INTERVALO_HELLO = 1    # envia HELLO a cada 1 s
TEMPO_MORTO = 3        # vizinho sem HELLO ha 3 s = inativo
INTERVALO_VIVO = 30    # sinal de vida (VIVO) ao bootstrapper a cada 30 s

# ---------- Fase 2: monitorizacao ----------
T_INICIAL = 1          # o servidor comeca a enviar uma PROVA a cada 1 s...
T_MIN = 0.5            # ...desce para 0,5 s quando recebe um ALERTA...
T_MAX = 4              # ...e sobe ate 4 s quando a rede esta estavel
ESTAVEL = 10           # 10 s sem ALERTAs = rede estavel (o servidor duplica o T)
VALIDADE_PROVA = 3     # medida sem PROVA nova ha 3 x T deixa de contar
DEGRADA_FATOR = 1.5    # degradacao: amostra > 1,5 x media...
DEGRADA_MIN_MS = 5     # ...e pelo menos 5 ms acima da media
ALERTA_INTERVALO = 2   # cada no envia no maximo 1 ALERTA por servidor a cada 2 s
PESO_NOVA = 0.2        # media: 20% vem da amostra nova, 80% da media antiga
JANELA_PERDAS = 20     # perdas contadas nas ultimas 20 PROVAs de cada servidor
PESO_PERDAS = 500      # custo = atraso medio + 500 ms x fracao de PROVAs perdidas (10% = +50 ms)

# ---------- Fase 3: rotas ----------
INTERVALO_ANUNCIO = 2  # cada servidor anuncia o fluxo a cada 2 s
VALIDADE_ANUNCIO = 6   # rota sem ANUNCIO ha 6 s (3 anuncios) = servidor desaparecido
INTERVALO_ATIVAR = 2   # estado suave: repete o ATIVAR a cada 2 s...
EXPIRA_DESTINO = 6     # ...e um destino sem ATIVAR ha 6 s sai da rota
HISTERESE = 0.8        # so troca se a alternativa custar menos de 80% da atual...
HISTERESE_MIN_MS = 2   # ...e pelo menos 2 ms menos...
HISTERESE_VEZES = 3    # ...em 3 avaliacoes seguidas (com PROVAs novas)
TROCA_MAX = 2          # make-before-break: espera ate 2 s pelo 1.o pacote do caminho novo
CICLO_CONTROLO = 0.5   # o ciclo de controlo das rotas corre a cada 0,5 s

# ---------- Fase 4: video ----------
FLUXO = "filme"        # nome do fluxo por omissao
PERIODO_FRAME = 0.05   # 20 frames por segundo (cadencia do movie.Mjpeg)
SEM_DADOS = 2          # cliente: 2 s sem frames do servidor ativo = servidor suspeito
SUSPEITO_DURACAO = 10  # ...e fica 10 s sem poder ser escolhido
FIM_GRACA = 1.5        # servidor que sai continua a emitir 1,5 s (para os clientes trocarem)

INF = float("inf")


def separar_endereco(texto, porta=PORTA):
    """'10.0.1.10' -> ('10.0.1.10', 6000);  '127.0.0.1:6005' -> ('127.0.0.1', 6005) (testes locais)."""
    texto = str(texto)
    if ":" in texto:
        ip, p = texto.rsplit(":", 1)
        return ip, int(p)
    return texto, porta


def numero_no(ident):
    """'O12' -> 12. Vai no campo SSRC do RTP para identificar o servidor de cada pacote."""
    digitos = "".join(c for c in ident if c.isdigit())
    return int(digitos) if digitos else (sum(ident.encode()) & 0xFFFF)


def hora(t=None):
    return time.strftime("%H:%M:%S", time.localtime(t))


class Registos:
    """Ficheiros CSV da pasta logs/: <id>-metricas.csv, <id>-rececao.csv e <id>-eventos.csv."""

    def __init__(self, ident):
        self.ident = ident
        self.ficheiros = {}
        self.lock = threading.Lock()
        self.ativo = True
        try:
            os.makedirs(PASTA_LOGS, exist_ok=True)
            os.chmod(PASTA_LOGS, 0o777)     # os nos do CORE correm como root: deixar o utilizador apagar
        except OSError:
            pass

    def escrever(self, nome, cabecalho, valores):
        if not self.ativo:
            return
        with self.lock:
            try:
                ficheiro = self.ficheiros.get(nome)
                if ficheiro is None:
                    caminho = os.path.join(PASTA_LOGS, f"{self.ident}-{nome}.csv")
                    novo = not os.path.exists(caminho)
                    f = open(caminho, "a", newline="", buffering=1)
                    try:
                        os.chmod(caminho, 0o666)
                    except OSError:
                        pass
                    ficheiro = (f, csv.writer(f))
                    self.ficheiros[nome] = ficheiro
                    if novo:
                        ficheiro[1].writerow(cabecalho)
                ficheiro[1].writerow(valores)
            except OSError as e:
                print(f"[!] nao consigo escrever em logs/ ({e}); os registos ficam desligados")
                self.ativo = False


class Rota:
    """Uma entrada da tabela de rotas: um fluxo de um servidor, visto por este no."""

    def __init__(self, servidor, fluxo):
        self.servidor = servidor       # servidor de origem do fluxo (ex.: "O1")
        self.fluxo = fluxo             # nome do fluxo (ex.: "filme")
        self.origem = None             # vizinho a montante (a caminho do servidor)
        self.custo = INF               # custo pela origem atual (ms) - a "metrica"
        self.saltos = None             # saltos ate ao servidor pela origem atual
        self.destinos = {}             # vizinho a jusante -> hora do ultimo ATIVAR dele
        self.caminhos = {}             # vizinho a jusante -> nos que dependem dele (campo caminho)
        self.local = False             # o cliente deste no esta a ver este fluxo deste servidor
        self.estado = "inativa"        # "ativa" quando ha destinos ou cliente local
        self.anuncio = {}              # vizinho -> (saltos, hora) do ultimo ANUNCIO que trouxe
        self.ultimo_anuncio = 0        # hora do ultimo ANUNCIO (por qualquer vizinho)
        self.retirada = False          # o servidor anunciou que vai sair
        self.candidato = None          # histerese: vizinho que esta a ganhar a origem...
        self.vezes = 0                 # ...ha quantas avaliacoes seguidas...
        self.marca = None              # ...e com que PROVA foi a ultima avaliacao contada
        self.origem_antiga = None      # make-before-break: origem anterior, ainda aceite...
        self.troca_ate = 0             # ...ate esta hora (ou ate chegar dados pela nova)
        self.ultimo_seq = None         # ultimo numero de sequencia de dados reencaminhado
        self.ultimo_dados = 0          # hora do ultimo pacote de dados aceite
        self.pacotes = 0               # pacotes de dados aceites (estatistica)
        self.descartados = 0           # pacotes de dados recusados (nao vinham da origem)


class No:
    def __init__(self, ident, vizinhos, bootstrap=None, porta=PORTA, video=None,
                 fluxo=FLUXO, cliente=False, janela=True):
        self.id = ident
        self.bootstrap = bootstrap      # IP do bootstrapper (None na Estrategia 1)
        self.porta = porta
        self.video = video              # ficheiro de video (so nos servidores)
        self.servidor = video is not None
        self.fluxo = fluxo              # fluxo que este servidor emite / este cliente quer ver
        self.cliente = cliente
        self.janela = janela
        self.inicio = time.time()       # hora de arranque (distingue reinicios do servidor)
        self.lock = threading.RLock()   # varias threads mexem nas tabelas
        self.acordar = threading.Event()  # acorda o ciclo de controlo antes do tempo
        self.a_correr = True
        self.pedido_saida = False
        self.registos = Registos(ident)

        # ----- Fase 1: vizinhos -----
        # id -> {"ip", "porta", "ultimo", "ativo", "atraso", "quedas"}
        self.vizinhos = {}
        # (ip, porta) de onde chegam os pacotes -> id do vizinho (os pacotes de dados nao tem "de")
        self.por_endereco = {}
        for v_id, texto in vizinhos.items():
            ip, p = separar_endereco(texto)
            self.vizinhos[v_id] = {"ip": ip, "porta": p, "ultimo": 0, "ativo": False,
                                   "atraso": None, "quedas": 0}
            self.por_endereco[(ip, p)] = v_id

        # ----- Fase 2: monitorizacao -----
        self.seq = 0                    # numero da ultima PROVA enviada (so servidores)
        # metricas[servidor][vizinho] = {"atraso" (media), "jitter", "amostra", "saltos",
        #                                "ultimo", "validade", "seqs", "primeiro", "inicio"}
        self.metricas = {}
        self.vistas = {}                # servidor -> (inicio, seq) da ultima PROVA vista
        self.primeira = {}              # servidor -> primeiro seq visto (para as perdas)
        self.recebidas = {}             # servidor -> seqs recebidos por qualquer caminho
        self.intervalo = T_INICIAL      # T atual (so usado nos servidores)
        self.ultimo_alerta = 0
        self.ultima_mudanca = time.time()
        self.alertas_enviados = {}      # servidor -> quando lhe enviei o ultimo ALERTA
        self.t_servidor = {}            # servidor -> o T dele (vem nas PROVAs)

        # ----- Fase 3: rotas -----
        self.rotas = {}                 # (servidor, fluxo) -> Rota
        self.anuncios_vistos = {}       # servidor -> (inicio, seq) do ultimo ANUNCIO visto
        self.seq_anuncio = 0
        self.ssrc_servidor = {}         # SSRC dos pacotes RTP -> id do servidor
        self.ultimo_refresh = 0
        if self.servidor:
            self.rotas[(self.id, fluxo)] = Rota(self.id, fluxo)

        # ----- Fase 4: cliente -----
        self.quer_ver = cliente         # o cliente comeca logo a pedir o video
        self.servidor_atual = None      # servidor de onde o cliente esta a ver
        self.servidor_antigo = None     # make-before-break do cliente: servidor anterior...
        self.troca_cliente_ate = 0      # ...largado no 1.o frame do novo ou a esta hora
        self.desde_troca = 0
        self.cand_servidor = None       # histerese da escolha do servidor
        self.vezes_servidor = 0
        self.marca_cliente = None
        self.suspeitos = {}             # servidor -> ate quando nao pode ser escolhido
        self.ultimo_frame = {}          # servidor -> hora do ultimo frame recebido
        self.horas_frames = collections.deque(maxlen=400)  # para os frames/s
        self.fila = None                # fila de frames para a janela (criada pelo leitor)
        self.frames = []
        self.frames_enviados = 0

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
        except OSError:
            pass
        try:
            self.sock.bind(("0.0.0.0", porta))
        except OSError as e:
            raise SystemExit(f"[!] nao consigo usar a porta UDP {porta} ({e}). "
                             f"Ja ha outro ott.py a correr neste no?")

        # cada tipo de mensagem tem a sua funcao
        self.tratadores = {"HELLO": self.tratar_hello, "ADEUS": self.tratar_adeus,
                           "PROVA": self.tratar_prova, "ALERTA": self.tratar_alerta,
                           "ANUNCIO": self.tratar_anuncio, "ATIVAR": self.tratar_ativar,
                           "DESATIVAR": self.tratar_desativar}

    # =====================================================================
    # Envio e rececao
    # =====================================================================
    def endereco(self, v_id):
        v = self.vizinhos[v_id]
        return v["ip"], v["porta"]

    def enviar(self, v_id, msg):
        # 1.o byte "C" = mensagem de controlo (JSON); "D" = dados de video (binario)
        try:
            self.sock.sendto(b"C" + json.dumps(msg).encode(), self.endereco(v_id))
        except OSError:
            pass        # ex.: rede ainda sem rota (OSPF a convergir) ou socket ja fechado

    def enviar_varios(self, envios):
        for v_id, msg in envios:
            self.enviar(v_id, msg)

    def receber(self):
        while self.a_correr:
            try:
                dados, endereco = self.sock.recvfrom(65535)
            except OSError:
                if not self.a_correr:
                    break               # socket fechado ao sair
                continue
            try:
                if dados[:1] == b"D":
                    self.tratar_dados(dados, endereco)
                elif dados[:1] == b"C":
                    msg = json.loads(dados[1:])
                    tratador = self.tratadores.get(msg.get("tipo"))
                    if tratador:
                        tratador(msg, endereco)
            except Exception:           # uma mensagem estragada nao pode matar o no
                print(f"[!] erro a tratar um pacote de {endereco[0]}:")
                traceback.print_exc()

    def evento(self, tipo, detalhe, texto=None):
        """Escreve no terminal e no ficheiro logs/<id>-eventos.csv (usado nos graficos)."""
        print(texto if texto is not None else detalhe)
        self.registos.escrever("eventos", ["t", "tipo", "detalhe"],
                               [f"{time.time():.3f}", tipo, detalhe])

    # =====================================================================
    # Fase 1: vizinhos (HELLO / ADEUS)
    # =====================================================================
    def ciclo_hello(self):
        while self.a_correr:
            for v_id in list(self.vizinhos):
                self.enviar(v_id, {"tipo": "HELLO", "de": self.id, "t": time.time()})
            time.sleep(INTERVALO_HELLO)

    def tratar_hello(self, msg, endereco):
        v_id = msg["de"]                # quem enviou vem no campo "de", nao no IP
        with self.lock:
            v = self.vizinhos.get(v_id)
            if v is None:
                return                  # nao e nosso vizinho: ignora
            agora = time.time()
            v["ultimo"] = agora
            v["atraso"] = (agora - msg["t"]) * 1000     # em ms
            # o IP de onde ele envia pode nao ser o do JSON (um router tem varios IPs):
            # e com este mapa que se descobre quem enviou cada pacote de dados
            self.por_endereco[endereco] = v_id
            if not v["ativo"]:
                v["ativo"] = True
                self.evento("VIZINHO", f"{v_id} ativo", f"[+] vizinho {v_id} ativo ({endereco[0]})")

    def tratar_adeus(self, msg, endereco):
        with self.lock:
            v = self.vizinhos.get(msg["de"])
            if v and v["ativo"]:
                v["ativo"] = False
                self.evento("VIZINHO", f"{msg['de']} saiu (ADEUS)", f"[-] vizinho {msg['de']} saiu (ADEUS)")
                self.esquecer_vizinho(msg["de"])

    def vigiar(self):
        while self.a_correr:
            agora = time.time()
            with self.lock:
                for v_id, v in self.vizinhos.items():
                    if v["ativo"] and agora - v["ultimo"] > TEMPO_MORTO:
                        v["ativo"] = False
                        v["quedas"] += 1
                        self.evento("VIZINHO", f"{v_id} caiu",
                                    f"[-] vizinho {v_id} caiu (sem HELLO ha {TEMPO_MORTO} s)")
                        self.esquecer_vizinho(v_id)
            time.sleep(1)

    def esquecer_vizinho(self, v_id):
        """Vizinho em baixo: deixa de ser destino das rotas. A origem e trocada no ciclo de controlo."""
        for rota in self.rotas.values():
            if v_id in rota.destinos:
                del rota.destinos[v_id]
                rota.caminhos.pop(v_id, None)
        self.acordar.set()

    def vizinhos_ativos(self):
        with self.lock:
            return [v_id for v_id, v in self.vizinhos.items() if v["ativo"]]

    def ciclo_vivo(self):
        # Estrategia 2: de 30 em 30 s diz ao bootstrapper que continua vivo (ele marca quem se cala)
        while self.a_correr:
            fim = time.time() + INTERVALO_VIVO
            while self.a_correr and time.time() < fim:
                time.sleep(0.5)
            if self.a_correr:
                try:
                    falar_bootstrapper(self.bootstrap, {"tipo": "VIVO", "id": self.id}, esperar_resposta=False)
                except OSError:
                    pass                # bootstrapper em baixo: o overlay continua a funcionar

    # =====================================================================
    # Fase 2: monitorizacao (PROVA / ALERTA)
    # =====================================================================
    def ciclo_prova(self):
        # so corre nos servidores: cria uma PROVA nova a cada T segundos (T adaptativo)
        while self.a_correr:
            self.seq += 1
            prova = {"tipo": "PROVA", "de": self.id, "servidor": self.id,
                     "inicio": self.inicio, "seq": self.seq, "saltos": 0,
                     "t_envio": time.time(), "intervalo": self.intervalo}
            for v_id in self.vizinhos_ativos():
                self.enviar(v_id, prova)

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
                    self.evento("INTERVALO", f"{self.intervalo:g}",
                                f"[*] rede estavel: PROVA a cada {self.intervalo:g} s")

    def tratar_prova(self, msg, endereco):
        v_id = msg["de"]                # vizinho que me passou a PROVA
        s = msg["servidor"]             # servidor que a criou
        if s == self.id or v_id not in self.vizinhos:
            return                      # e minha (deu a volta) ou de um desconhecido
        agora = time.time()
        amostra = (agora - msg["t_envio"]) * 1000   # atraso desta PROVA, em ms
        degradou = None                 # motivo de ALERTA, se a rede piorou

        with self.lock:
            # 1) e nova? (servidor reiniciado = inicio maior; senao, seq maior)
            anterior = self.vistas.get(s, (0, 0))
            nova = (msg["inicio"], msg["seq"]) > anterior
            if nova:
                if msg["inicio"] != anterior[0]:
                    self.recebidas[s] = set()       # servidor (re)arrancou: recomeca a contagem
                    self.primeira[s] = msg["seq"]
                elif msg["seq"] > anterior[1] + 1:
                    degradou = f"faltam {msg['seq'] - anterior[1] - 1} PROVA(s)"
                self.vistas[s] = (msg["inicio"], msg["seq"])
                self.t_servidor[s] = msg.get("intervalo", T_INICIAL)
            inicio_atual, ultimo_seq = self.vistas[s]
            if msg["inicio"] != inicio_atual:
                return                  # PROVA atrasada de uma vida anterior do servidor

            # 2) apontar SEMPRE a medida por este vizinho
            m = self.metricas.setdefault(s, {}).get(v_id)
            if m is None or m["inicio"] != inicio_atual:
                # primeira medida por este vizinho: a media comeca na propria amostra
                m = {"atraso": amostra, "jitter": 0.0, "seqs": set(),
                     "primeiro": msg["seq"], "inicio": inicio_atual}
                self.metricas[s][v_id] = m
            else:
                # piorou? (amostra bem acima da media)
                if amostra > DEGRADA_FATOR * m["atraso"] and amostra - m["atraso"] >= DEGRADA_MIN_MS:
                    degradou = f"atraso {amostra:.0f} ms (media {m['atraso']:.0f} ms) por {v_id}"
                # media movel: mistura 20% da amostra nova com 80% da media antiga
                m["jitter"] = (1 - PESO_NOVA) * m["jitter"] + PESO_NOVA * abs(amostra - m["atraso"])
                m["atraso"] = (1 - PESO_NOVA) * m["atraso"] + PESO_NOVA * amostra
            m["amostra"] = amostra
            m["saltos"] = msg["saltos"] + 1
            m["ultimo"] = agora
            m["validade"] = VALIDADE_PROVA * msg.get("intervalo", T_INICIAL)  # 3 x T do servidor
            m["seqs"].add(msg["seq"])
            m["primeiro"] = min(m["primeiro"], msg["seq"])
            limite = ultimo_seq - 2 * JANELA_PERDAS
            if len(m["seqs"]) > 3 * JANELA_PERDAS:
                m["seqs"] = {q for q in m["seqs"] if q > limite}

            # 3) apontar que esta PROVA chegou (por qualquer caminho): perdas de ponta a ponta
            rec = self.recebidas.setdefault(s, set())
            rec.add(msg["seq"])
            if len(rec) > 3 * JANELA_PERDAS:
                self.recebidas[s] = {q for q in rec if q > limite}
            perdas_v = self.perdas_vizinho(s, v_id)
            linha = [f"{agora:.3f}", s, v_id, f"{amostra:.2f}", f"{m['atraso']:.2f}",
                     f"{m['jitter']:.2f}", m["saltos"], f"{perdas_v:.3f}",
                     f"{m['atraso'] + PESO_PERDAS * perdas_v:.2f}"]
        self.registos.escrever("metricas", ["t", "servidor", "vizinho", "amostra_ms", "media_ms",
                                            "jitter_ms", "saltos", "perdas", "custo_ms"], linha)

        # 4) so reencaminho se for nova, e nunca para quem ma mandou (inundacao controlada)
        if nova:
            copia = dict(msg, de=self.id, saltos=msg["saltos"] + 1)
            for outro in self.vizinhos_ativos():
                if outro != v_id:
                    self.enviar(outro, copia)

        # 5) se a rede piorou, avisar o servidor
        if degradou:
            self.enviar_alerta(s, degradou)

    def perdas(self, s):
        """Fracao das ultimas PROVAs do servidor s que nao chegaram por caminho nenhum."""
        vista = self.vistas.get(s)
        if not vista:
            return 0.0
        ultimo = vista[1]
        esperadas = range(max(self.primeira.get(s, 1), ultimo - JANELA_PERDAS + 1), ultimo + 1)
        chegaram = sum(1 for q in esperadas if q in self.recebidas.get(s, ()))
        return 1 - chegaram / len(esperadas)

    def perdas_vizinho(self, s, v):
        """Fracao das ultimas PROVAs do servidor s que nao chegaram pelo vizinho v.
        A PROVA mais recente nao conta (pode ainda vir a caminho pelo caminho mais lento)."""
        m = self.metricas.get(s, {}).get(v)
        vista = self.vistas.get(s)
        if m is None or vista is None or m["inicio"] != vista[0]:
            return 1.0
        ultimo = vista[1]
        esperadas = range(max(m["primeiro"], ultimo - JANELA_PERDAS), ultimo)
        if len(esperadas) == 0:
            return 0.0
        chegaram = sum(1 for q in esperadas if q in m["seqs"])
        return 1 - chegaram / len(esperadas)

    def custo(self, s, v, agora=None):
        """Custo (ms) de chegar ao servidor s pelo vizinho v, ou None se nao houver medida valida.
        custo = atraso medio + PESO_PERDAS x perdas  (ex.: 20 ms e 10% de perdas -> 70 ms)"""
        agora = agora or time.time()
        m = self.metricas.get(s, {}).get(v)
        if m is None or agora - m["ultimo"] > m["validade"]:
            return None
        if not self.vizinhos.get(v, {}).get("ativo"):
            return None
        return m["atraso"] + PESO_PERDAS * self.perdas_vizinho(s, v)

    def melhor_vizinho(self, s, excluir=()):
        """Vizinho com menor custo ate ao servidor s (desempate pelos saltos). None se nao houver."""
        agora = time.time()
        melhor, chave_melhor = None, None
        for v, m in self.metricas.get(s, {}).items():
            if v in excluir:
                continue
            c = self.custo(s, v, agora)
            if c is None:
                continue
            chave = (c, m["saltos"])
            if chave_melhor is None or chave < chave_melhor:
                melhor, chave_melhor = v, chave
        return melhor

    def enviar_alerta(self, s, motivo):
        agora = time.time()
        with self.lock:
            if agora - self.alertas_enviados.get(s, 0) < ALERTA_INTERVALO:
                return                  # ja avisei ha pouco: nao inundar o servidor
            self.alertas_enviados[s] = agora
            destino = self.melhor_vizinho(s)
        if destino:
            self.evento("ALERTA", f"enviado a {s} via {destino}: {motivo}",
                        f"[!] rede piorou ({motivo}): ALERTA para {s} via {destino}")
            self.enviar(destino, {"tipo": "ALERTA", "de": self.id, "servidor": s,
                                  "detetado_por": self.id, "motivo": motivo, "saltos": 0})

    def tratar_alerta(self, msg, endereco):
        s = msg["servidor"]
        if s == self.id:
            # sou o servidor: passo a enviar PROVAs mais depressa
            with self.lock:
                self.ultimo_alerta = time.time()
                if self.intervalo != T_MIN:
                    self.intervalo = T_MIN
                    self.ultima_mudanca = time.time()
                    self.evento("INTERVALO", f"{T_MIN:g}",
                                f"[!] ALERTA de {msg['detetado_por']} ({msg['motivo']}): "
                                f"PROVA a cada {T_MIN:g} s")
            return
        # nao sou o servidor: passo o ALERTA ao meu melhor vizinho ate ele
        if msg.get("saltos", 0) >= 16:
            return                      # seguranca contra ciclos
        with self.lock:
            destino = self.melhor_vizinho(s, excluir=(msg["de"],))
        if destino:
            self.enviar(destino, dict(msg, de=self.id, saltos=msg.get("saltos", 0) + 1))

    # =====================================================================
    # Fase 3: rotas (ANUNCIO / ATIVAR / DESATIVAR)
    # =====================================================================
    def ciclo_anuncio(self):
        # so corre nos servidores: anuncia o fluxo logo ao arrancar e depois a cada 2 s
        while self.a_correr:
            self.enviar_anuncio()
            fim = time.time() + INTERVALO_ANUNCIO
            while self.a_correr and time.time() < fim:
                time.sleep(0.1)

    def enviar_anuncio(self, fim=False):
        self.seq_anuncio += 1
        msg = {"tipo": "ANUNCIO", "de": self.id, "servidor": self.id, "inicio": self.inicio,
               "seq": self.seq_anuncio, "fluxo": self.fluxo, "ssrc": numero_no(self.id), "saltos": 0}
        if fim:
            msg["fim"] = True           # o servidor vai sair: os clientes devem trocar ja
        for v_id in self.vizinhos_ativos():
            self.enviar(v_id, msg)

    def tratar_anuncio(self, msg, endereco):
        v, s, f = msg["de"], msg["servidor"], msg["fluxo"]
        if s == self.id or v not in self.vizinhos:
            return
        agora = time.time()
        envios = []
        with self.lock:
            anterior = self.anuncios_vistos.get(s, (0, 0))
            nova = (msg["inicio"], msg["seq"]) > anterior
            if nova:
                self.anuncios_vistos[s] = (msg["inicio"], msg["seq"])
            if "ssrc" in msg:
                self.ssrc_servidor[msg["ssrc"]] = s
            rota = self.rotas.get((s, f))
            if rota is None:
                rota = self.rotas[(s, f)] = Rota(s, f)
                self.evento("ROTA", f"nova rota {s}/{f} (inativa), anunciada por {v}",
                            f"[r] nova rota: fluxo '{f}' do servidor {s} (inativa), anunciada por {v}")
            if msg.get("fim"):
                if nova and not rota.retirada:
                    rota.retirada = True
                    self.evento("ROTA", f"{s} anunciou o fim de {f}",
                                f"[r] o servidor {s} anunciou que vai deixar de emitir '{f}'")
                    self.acordar.set()
            else:
                if nova:
                    rota.retirada = False
                rota.anuncio[v] = (msg["saltos"] + 1, agora)   # registar por onde chegou
                rota.ultimo_anuncio = agora
                if rota.origem is None:
                    envios += self.reavaliar_rota(rota, agora)  # escolher ja uma origem
        # reencaminhar com a metrica atualizada (saltos + 1), sem repetir e nunca para tras
        if nova:
            copia = dict(msg, de=self.id, saltos=msg["saltos"] + 1)
            for outro in self.vizinhos_ativos():
                if outro != v:
                    self.enviar(outro, copia)
        self.enviar_varios(envios)

    def subarvore(self, rota):
        """Nos que recebem este fluxo atraves de mim (vem no campo caminho dos ATIVAR)."""
        nos = set()
        for d in rota.destinos:
            nos.update(rota.caminhos.get(d, [d]))
        return nos

    def msg_ativar(self, rota):
        caminho = sorted(self.subarvore(rota)) + [self.id]
        return {"tipo": "ATIVAR", "de": self.id, "fluxo": rota.fluxo,
                "servidor": rota.servidor, "caminho": caminho}

    def msg_desativar(self, rota):
        return {"tipo": "DESATIVAR", "de": self.id, "fluxo": rota.fluxo, "servidor": rota.servidor}

    def rota_valida(self, rota, agora):
        """A rota serve para pedir o fluxo? (servidor vivo e ha um caminho ate ele)"""
        if rota.servidor == self.id:
            return True
        if rota.retirada or agora - rota.ultimo_anuncio > VALIDADE_ANUNCIO:
            return False
        return rota.origem is not None and self.origem_valida(rota, rota.origem, agora)

    def origem_valida(self, rota, v, agora):
        if v is None or not self.vizinhos.get(v, {}).get("ativo"):
            return False
        if v in rota.destinos or v in self.subarvore(rota):
            return False                # v recebe o fluxo atraves de mim: seria um ciclo
        s = rota.servidor
        if self.custo(s, v, agora) is not None:
            return True
        # sem PROVA valida por v: so serve se ainda nao houver medidas por ninguem
        if any(self.custo(s, x, agora) is not None for x in self.metricas.get(s, {})):
            return False
        a = rota.anuncio.get(v)
        return a is not None and agora - a[1] <= VALIDADE_ANUNCIO

    def melhor_origem(self, rota, agora):
        """Melhor vizinho a montante: o de menor custo medido (Fase 2). Enquanto nao houver
        medidas, o vizinho de onde chegou o ANUNCIO com menos saltos."""
        s = rota.servidor
        excluir = set(rota.destinos) | self.subarvore(rota)
        melhor, chave_melhor = None, None
        for v, m in self.metricas.get(s, {}).items():
            if v in excluir:
                continue
            c = self.custo(s, v, agora)
            if c is not None and (chave_melhor is None or (c, m["saltos"]) < chave_melhor):
                melhor, chave_melhor = v, (c, m["saltos"])
        if melhor is not None:
            return melhor, chave_melhor[0], chave_melhor[1]
        for v, (saltos, t) in rota.anuncio.items():
            if v in excluir or agora - t > VALIDADE_ANUNCIO or not self.vizinhos[v]["ativo"]:
                continue
            if chave_melhor is None or saltos < chave_melhor[1]:
                melhor, chave_melhor = v, (INF, saltos)
        if melhor is not None:
            return melhor, INF, chave_melhor[1]
        return None, INF, None

    def reavaliar_rota(self, rota, agora):
        """Escolhe a origem da rota. So troca uma origem viva se a nova for pelo menos 20% (e 2 ms)
        melhor em 3 avaliacoes seguidas; se a origem atual morreu, troca logo."""
        if rota.servidor == self.id or rota.retirada:
            return []
        melhor, custo, saltos = self.melhor_origem(rota, agora)
        atual_ok = rota.origem is not None and self.origem_valida(rota, rota.origem, agora)
        if melhor is None:
            if rota.origem is not None and not atual_ok:
                return self.trocar_origem(rota, None, INF, None, agora, "sem caminho para o servidor")
            return []
        if melhor == rota.origem:
            rota.custo, rota.saltos = custo, saltos
            rota.candidato, rota.vezes = None, 0
            return []
        if not atual_ok:
            motivo = "primeira origem" if rota.origem is None else f"{rota.origem} deixou de servir"
            return self.trocar_origem(rota, melhor, custo, saltos, agora, motivo)
        custo_atual = self.custo(rota.servidor, rota.origem, agora)
        if custo_atual is None:
            # a origem atual so tem ANUNCIO (sem medidas): passa para a primeira medida que houver
            if custo != INF:
                return self.trocar_origem(rota, melhor, custo, saltos, agora, "primeira medida")
            a = rota.anuncio.get(rota.origem)
            if a and saltos is not None and saltos < a[0]:
                return self.trocar_origem(rota, melhor, custo, saltos, agora, "menos saltos")
            return []
        rota.custo = custo_atual
        rota.saltos = self.metricas[rota.servidor][rota.origem]["saltos"]
        if custo < HISTERESE * custo_atual and custo_atual - custo >= HISTERESE_MIN_MS:
            marca = self.vistas.get(rota.servidor)      # so conta uma vez por PROVA nova
            if rota.candidato != melhor:
                rota.candidato, rota.vezes, rota.marca = melhor, 1, marca
            elif marca != rota.marca:
                rota.vezes, rota.marca = rota.vezes + 1, marca
            if rota.vezes >= HISTERESE_VEZES:
                return self.trocar_origem(rota, melhor, custo, saltos, agora,
                                          f"{custo:.1f} ms contra {custo_atual:.1f} ms")
        else:
            rota.candidato, rota.vezes = None, 0
        return []

    def trocar_origem(self, rota, nova, custo, saltos, agora, motivo):
        """Muda a origem da rota. Se a rota estiver ativa, faz make-before-break: pede o fluxo a nova
        origem e so larga a antiga quando chegar o 1.o pacote pela nova (ou ao fim de TROCA_MAX s)."""
        antiga = rota.origem
        rota.origem, rota.custo, rota.saltos = nova, custo, saltos
        rota.candidato, rota.vezes = None, 0
        texto = f"rota {rota.servidor}/{rota.fluxo}: origem {antiga or '-'} -> {nova or '-'} ({motivo})"
        self.evento("ORIGEM", texto, "[~] " + texto)
        envios = []
        if rota.estado != "ativa":
            return envios
        pendente, rota.origem_antiga = rota.origem_antiga, None
        if pendente and pendente not in (nova, antiga) and self.vizinhos[pendente]["ativo"]:
            envios.append((pendente, self.msg_desativar(rota)))     # troca anterior a meio
        if nova is not None:
            envios.append((nova, self.msg_ativar(rota)))
        if antiga is not None and antiga != nova and self.vizinhos[antiga]["ativo"]:
            if nova is not None:
                rota.origem_antiga, rota.troca_ate = antiga, agora + TROCA_MAX
            else:
                envios.append((antiga, self.msg_desativar(rota)))
        return envios

    def atualizar_estado(self, rota, agora):
        """Uma rota esta ativa se tiver destinos ou um cliente local. Ao mudar, avisa a montante."""
        envios = []
        if rota.servidor == self.id:
            novo = "ativa" if rota.destinos else "inativa"
            if novo != rota.estado:
                rota.estado = novo
                if novo == "ativa":
                    self.evento("ROTA", f"servidor: a emitir para {', '.join(sorted(rota.destinos))}",
                                f"[>] servidor: passo a emitir '{rota.fluxo}' "
                                f"(destinos: {', '.join(sorted(rota.destinos))})")
                else:
                    self.evento("ROTA", "servidor: sem destinos",
                                "[>] servidor: sem destinos, deixo de emitir")
            return envios
        quer = bool(rota.destinos) or rota.local
        if quer and rota.estado != "ativa":
            rota.estado = "ativa"
            self.evento("ROTA", f"rota {rota.servidor}/{rota.fluxo} ativa",
                        f"[r] rota {rota.servidor}/{rota.fluxo} ativa (origem {rota.origem or '-'})")
            if rota.origem:
                envios.append((rota.origem, self.msg_ativar(rota)))
        elif not quer and rota.estado == "ativa":
            rota.estado = "inativa"
            self.evento("ROTA", f"rota {rota.servidor}/{rota.fluxo} inativa",
                        f"[r] rota {rota.servidor}/{rota.fluxo} inativa (sem destinos): DESATIVAR "
                        f"para {rota.origem or '-'}")
            for o in (rota.origem, rota.origem_antiga):
                if o and self.vizinhos[o]["ativo"]:
                    envios.append((o, self.msg_desativar(rota)))
            rota.origem_antiga = None
            rota.ultimo_seq = None
        return envios

    def tratar_ativar(self, msg, endereco):
        c, s, f = msg["de"], msg["servidor"], msg["fluxo"]
        caminho = msg.get("caminho") or [c]
        if c not in self.vizinhos:
            return
        agora = time.time()
        envios = []
        with self.lock:
            if self.id in caminho:
                # eu ja recebo este fluxo atraves de quem pede: seria um ciclo
                self.evento("CICLO", f"ATIVAR de {c} para {s}/{f} com caminho {caminho}",
                            f"[!] ciclo evitado: ATIVAR de {c} para {s}/{f} ja passa por mim "
                            f"(caminho {caminho}), descartado")
                return
            rota = self.rotas.get((s, f))
            if rota is None:
                if s == self.id:
                    return              # pedem um fluxo que este servidor nao tem
                rota = self.rotas[(s, f)] = Rota(s, f)
            novo = c not in rota.destinos
            rota.destinos[c] = agora
            rota.caminhos[c] = list(caminho)
            if novo:
                if s == self.id:
                    texto = f"{c} pediu '{f}': passo a enviar-lhe o video"
                else:
                    texto = f"rota {s}/{f}: novo destino {c} (caminho {caminho})"
                self.evento("ROTA", texto, "[>] " + texto)
            if c == rota.origem:
                self.acordar.set()      # a minha origem agora quer receber de mim: rever ja
            envios += self.atualizar_estado(rota, agora)
        self.enviar_varios(envios)

    def tratar_desativar(self, msg, endereco):
        c, s, f = msg["de"], msg["servidor"], msg["fluxo"]
        envios = []
        with self.lock:
            rota = self.rotas.get((s, f))
            if rota is None or c not in rota.destinos:
                return
            del rota.destinos[c]
            rota.caminhos.pop(c, None)
            self.evento("ROTA", f"rota {s}/{f}: {c} saiu (DESATIVAR)",
                        f"[<] rota {s}/{f}: {c} deixou de querer o fluxo (DESATIVAR)")
            envios += self.atualizar_estado(rota, time.time())
        self.enviar_varios(envios)

    def ciclo_controlo(self):
        """A cada 0,5 s: expira destinos, escolhe origens, ativa/inativa rotas, escolhe o servidor do
        cliente e repete os ATIVAR (estado suave)."""
        while self.a_correr:
            self.acordar.wait(CICLO_CONTROLO)
            self.acordar.clear()
            if not self.a_correr:
                break
            agora = time.time()
            envios = []
            with self.lock:
                refrescar = agora - self.ultimo_refresh >= INTERVALO_ATIVAR
                if refrescar:
                    self.ultimo_refresh = agora
                for rota in list(self.rotas.values()):
                    # 1) destinos sem ATIVAR ha 6 s saem da rota
                    for d, t in list(rota.destinos.items()):
                        if agora - t > EXPIRA_DESTINO:
                            del rota.destinos[d]
                            rota.caminhos.pop(d, None)
                            self.evento("ROTA", f"rota {rota.servidor}/{rota.fluxo}: {d} expirou",
                                        f"[<] rota {rota.servidor}/{rota.fluxo}: destino {d} retirado "
                                        f"(sem ATIVAR ha {EXPIRA_DESTINO} s)")
                    # 2) escolher a melhor origem (com histerese)
                    envios += self.reavaliar_rota(rota, agora)
                    # 3) make-before-break sem pacotes pelo caminho novo: larga a antiga na mesma
                    if rota.origem_antiga and agora > rota.troca_ate:
                        if self.vizinhos[rota.origem_antiga]["ativo"]:
                            envios.append((rota.origem_antiga, self.msg_desativar(rota)))
                        rota.origem_antiga = None
                    # 4) ativa / inativa
                    envios += self.atualizar_estado(rota, agora)
                # 5) cliente: escolher o servidor
                if self.cliente:
                    envios += self.avaliar_cliente(agora)
                # 6) estado suave: repetir ATIVAR a cada 2 s (a cada 0,5 s durante uma troca)
                for rota in self.rotas.values():
                    if rota.servidor == self.id or rota.estado != "ativa" or rota.origem is None:
                        continue
                    a_trocar = rota.origem_antiga is not None or (
                        rota.local and self.servidor_antigo is not None)
                    if refrescar or a_trocar:
                        envios.append((rota.origem, self.msg_ativar(rota)))
            self.enviar_varios(envios)

    # =====================================================================
    # Fase 4: cliente - escolha do servidor e troca sem cortes
    # =====================================================================
    def candidatos_cliente(self, agora):
        """Servidores do fluxo do cliente com rota valida: servidor -> (custo, saltos)."""
        candidatos = {}
        for (s, f), rota in self.rotas.items():
            if f != self.fluxo or s == self.id or self.suspeitos.get(s, 0) > agora:
                continue
            if self.rota_valida(rota, agora):
                candidatos[s] = (rota.custo, rota.saltos if rota.saltos is not None else 99)
        return candidatos

    def avaliar_cliente(self, agora):
        envios = []
        # 1) troca a meio que nunca recebeu frames do servidor novo: larga o antigo na mesma
        if self.servidor_antigo and agora > self.troca_cliente_ate:
            envios += self.largar_servidor(self.servidor_antigo, agora)
            self.servidor_antigo = None
        if not self.quer_ver:
            return envios
        atual = self.servidor_atual
        # 2) o servidor atual ja enviou video mas parou ha 2 s: suspeito (morreu ou caminho partido)
        if (atual and atual in self.ultimo_frame and self.servidor_antigo is None
                and agora - self.ultimo_frame[atual] > SEM_DADOS and agora - self.desde_troca > SEM_DADOS
                and self.suspeitos.get(atual, 0) <= agora):
            self.suspeitos[atual] = agora + SUSPEITO_DURACAO
            self.evento("SUSPEITO", f"{atual} sem video ha {SEM_DADOS} s",
                        f"[!] sem video de {atual} ha {SEM_DADOS} s: procuro outro servidor")
        candidatos = self.candidatos_cliente(agora)
        if not candidatos:
            return envios
        melhor = min(candidatos, key=lambda s: candidatos[s])
        if melhor == atual:
            self.cand_servidor, self.vezes_servidor = None, 0
            return envios
        if atual not in candidatos:
            motivo = "primeiro servidor" if atual is None else f"{atual} deixou de estar disponivel"
            return envios + self.trocar_servidor(melhor, agora, motivo)
        c_novo, c_atual = candidatos[melhor][0], candidatos[atual][0]
        if c_novo < HISTERESE * c_atual and c_atual - c_novo >= HISTERESE_MIN_MS:
            marca = (self.vistas.get(melhor), self.vistas.get(atual))   # uma vez por PROVA nova
            if self.cand_servidor != melhor:
                self.cand_servidor, self.vezes_servidor, self.marca_cliente = melhor, 1, marca
            elif marca != self.marca_cliente:
                self.vezes_servidor, self.marca_cliente = self.vezes_servidor + 1, marca
            if self.vezes_servidor >= HISTERESE_VEZES:
                envios += self.trocar_servidor(melhor, agora, f"{c_novo:.1f} ms contra {c_atual:.1f} ms")
        else:
            self.cand_servidor, self.vezes_servidor = None, 0
        return envios

    def trocar_servidor(self, novo, agora, motivo):
        """make-before-break do cliente: pede o fluxo ao servidor novo e so larga o antigo
        quando chegar o 1.o frame do novo (ou ao fim de TROCA_MAX s)."""
        envios = []
        antigo = self.servidor_atual
        if self.servidor_antigo and self.servidor_antigo not in (novo, antigo):
            envios += self.largar_servidor(self.servidor_antigo, agora)
        self.servidor_antigo = None
        self.servidor_atual, self.desde_troca = novo, agora
        self.cand_servidor, self.vezes_servidor = None, 0
        rota = self.rotas[(novo, self.fluxo)]
        rota.local = True
        envios += self.atualizar_estado(rota, agora)
        self.evento("SERVIDOR", f"{antigo or '-'} -> {novo} ({motivo})",
                    f"[v] servidor do video: {antigo or '-'} -> {novo} ({motivo})")
        if antigo and antigo != novo:
            if agora - self.ultimo_frame.get(antigo, 0) < SEM_DADOS:
                self.servidor_antigo, self.troca_cliente_ate = antigo, agora + TROCA_MAX
            else:
                envios += self.largar_servidor(antigo, agora)
        return envios

    def largar_servidor(self, s, agora):
        rota = self.rotas.get((s, self.fluxo))
        if rota is None:
            return []
        rota.local = False
        return self.atualizar_estado(rota, agora)

    def comando_ver(self):
        if not self.cliente:
            print("[!] este no nao e cliente (arranca-o com --cliente)")
            return
        with self.lock:
            self.quer_ver = True
        print("[v] a pedir o video...")
        self.acordar.set()

    def comando_parar(self):
        if not self.cliente:
            print("[!] este no nao e cliente (arranca-o com --cliente)")
            return
        envios = []
        with self.lock:
            self.quer_ver = False
            agora = time.time()
            for s in (self.servidor_atual, self.servidor_antigo):
                if s:
                    envios += self.largar_servidor(s, agora)
            self.servidor_atual = self.servidor_antigo = None
        self.enviar_varios(envios)
        print("[v] video parado (a = voltar a ver)")

    # =====================================================================
    # Fase 4: dados de video (emissor, reencaminhamento, entrega ao leitor)
    # =====================================================================
    def emitir(self):
        """Servidor: um frame a cada 50 ms para os destinos da sua rota (so se tiver destinos).
        O frame k e escolhido pelo relogio (k = hora / 50 ms), por isso dois servidores enviam o
        mesmo frame, com o mesmo numero de sequencia, no mesmo instante (no CORE partilham o
        relogio): o cliente pode trocar de servidor sem saltos no video."""
        rota = self.rotas[(self.id, self.fluxo)]
        ssrc = numero_no(self.id)
        nome = self.fluxo.encode()
        cabecalho = b"D" + bytes([len(nome)]) + nome
        k = int(time.time() / PERIODO_FRAME) + 1
        while self.a_correr:
            espera = k * PERIODO_FRAME - time.time()
            if espera > 0:
                time.sleep(espera)
            elif espera < -1:           # atrasou-se mais de 1 s (ex.: VM parada): ressincroniza
                k = int(time.time() / PERIODO_FRAME) + 1
                continue
            with self.lock:
                destinos = [self.endereco(d) for d in rota.destinos if self.vizinhos[d]["ativo"]]
            if destinos:
                rtp = RtpPacket()
                rtp.encode(2, 0, 0, 0, k % 65536, 0, 26, ssrc, self.frames[k % len(self.frames)])
                pacote = cabecalho + rtp.getPacket()
                for end in destinos:
                    try:
                        self.sock.sendto(pacote, end)
                    except OSError:
                        pass
                self.frames_enviados += 1
            k += 1

    def tratar_dados(self, dados, endereco):
        # formato: "D" | tamanho do nome do fluxo (1 byte) | nome do fluxo | pacote RTP
        n = dados[1]
        fluxo = dados[2:2 + n].decode(errors="replace")
        rtp = dados[2 + n:]
        if len(rtp) < 12:
            return
        seq = (rtp[2] << 8) | rtp[3]
        ssrc = int.from_bytes(rtp[8:12], "big")
        agora = time.time()
        envios = []
        with self.lock:
            v = self.por_endereco.get(endereco)     # vizinho que enviou (aprendido com os HELLO)
            s = self.ssrc_servidor.get(ssrc)        # servidor de origem (aprendido com os ANUNCIO)
            rota = self.rotas.get((s, fluxo)) if s else None
            if v is None or rota is None or s == self.id:
                return
            if v == rota.origem:
                if rota.origem_antiga:              # make-before-break: ja chega pelo caminho novo
                    if self.vizinhos[rota.origem_antiga]["ativo"]:
                        envios.append((rota.origem_antiga, self.msg_desativar(rota)))
                    self.evento("ORIGEM", f"rota {s}/{fluxo}: troca concluida por {v}",
                                f"[~] rota {s}/{fluxo}: ja chega video por {v}, "
                                f"DESATIVAR para {rota.origem_antiga}")
                    rota.origem_antiga = None
            elif not (v == rota.origem_antiga and agora < rota.troca_ate):
                rota.descartados += 1               # nao veio da origem: evita duplicados e ciclos
                return
            if (rota.ultimo_seq is not None and agora - rota.ultimo_dados < SEM_DADOS
                    and not 0 < (seq - rota.ultimo_seq) % 65536 < 32768):
                return                              # repetido (veio pelos dois caminhos) ou antigo
            rota.ultimo_seq, rota.ultimo_dados = seq, agora
            rota.pacotes += 1
            destinos = [self.endereco(d) for d in rota.destinos
                        if d != v and self.vizinhos[d]["ativo"]]
            entregar = rota.local
        for end in destinos:                        # uma copia para cada destino da rota
            try:
                self.sock.sendto(dados, end)
            except OSError:
                pass
        self.enviar_varios(envios)
        if entregar:
            self.entregar_frame(s, seq, rtp[12:], agora)

    def entregar_frame(self, s, seq, jpeg, agora):
        envios = []
        with self.lock:
            self.ultimo_frame[s] = agora
            self.horas_frames.append(agora)
            if self.servidor_antigo and s == self.servidor_atual:
                antigo, self.servidor_antigo = self.servidor_antigo, None
                envios += self.largar_servidor(antigo, agora)
                self.evento("SERVIDOR", f"troca concluida: video de {s}, larguei {antigo}",
                            f"[v] troca sem cortes concluida: ja chega video de {s}, larguei {antigo}")
        self.enviar_varios(envios)
        self.registos.escrever("rececao", ["t", "seq", "servidor"], [f"{agora:.3f}", seq, s])
        if self.fila is not None:
            try:
                self.fila.put_nowait((seq, s, jpeg))
            except queue.Full:
                pass

    def frames_por_segundo(self, janela=2.0):
        agora = time.time()
        with self.lock:
            return sum(1 for t in self.horas_frames if agora - t <= janela) / janela

    def resumo_cliente(self):
        """Para a janela: (servidor atual, [(servidor, custo, valido)])."""
        agora = time.time()
        with self.lock:
            lista = []
            for (s, f), rota in sorted(self.rotas.items()):
                if f == self.fluxo and s != self.id:
                    lista.append((s, rota.custo, self.rota_valida(rota, agora)))
            return self.servidor_atual, lista

    def ciclo_estatisticas(self):
        # so nos clientes sem janela: de 5 em 5 s diz o que esta a receber
        while self.a_correr:
            time.sleep(5)
            if self.quer_ver and self.a_correr:
                with self.lock:
                    s = self.servidor_atual
                print(f"[v] a ver '{self.fluxo}' de {s or '-'}: {self.frames_por_segundo(5):.1f} frames/s")

    # =====================================================================
    # Comandos do teclado
    # =====================================================================
    def mostrar_vizinhos(self):
        print(f"Vizinhos de {self.id}:")
        with self.lock:
            for v_id, v in self.vizinhos.items():
                estado = "ativo" if v["ativo"] else "inativo"
                atraso = f"{v['atraso']:.2f} ms" if v["atraso"] is not None else "-"
                print(f"  {v_id:4} {v['ip']:15} {estado:8} atraso HELLO: {atraso:10} quedas: {v['quedas']}")

    def mostrar_metricas(self):
        agora = time.time()
        with self.lock:
            if self.servidor:
                print(f"Sou servidor: envio uma PROVA a cada {self.intervalo:g} s")
            if not self.metricas and not self.servidor:
                print("Ainda nao chegou nenhuma PROVA")
            for s, por_vizinho in self.metricas.items():
                melhor = self.melhor_vizinho(s)
                print(f"Servidor {s}:  PROVA a cada {self.t_servidor.get(s, T_INICIAL):g} s,"
                      f"  perdas {self.perdas(s) * 100:.0f}% (ultimas {JANELA_PERDAS} PROVAs)")
                for v, m in por_vizinho.items():
                    c = self.custo(s, v, agora)
                    estado = "<- melhor" if v == melhor else ("" if c is not None else "(antiga)")
                    custo = f"{c:7.2f}" if c is not None else "      -"
                    print(f"  por {v:4} media {m['atraso']:7.2f} ms (ultima {m['amostra']:7.2f})"
                          f"  variacao {m['jitter']:5.2f}  perdas {self.perdas_vizinho(s, v) * 100:3.0f}%"
                          f"  custo {custo}  {m['saltos']} saltos  {estado}")

    def mostrar_rotas(self):
        agora = time.time()
        with self.lock:
            print(f"Tabela de rotas de {self.id} (uma entrada por fluxo):")
            if not self.rotas:
                print("  (vazia: ainda nao chegou nenhum ANUNCIO)")
            for (s, f), rota in sorted(self.rotas.items()):
                destinos = ", ".join(sorted(rota.destinos)) or "-"
                if self.cliente and rota.local:
                    destinos += " + cliente local" if rota.destinos else " (cliente local)"
                if s == self.id:
                    origem, metrica = "este no (fonte)", "0"
                else:
                    origem = rota.origem or "-"
                    saltos = f"{rota.saltos} salto(s)" if rota.saltos is not None else "? saltos"
                    custo = f"{rota.custo:.1f} ms" if rota.custo != INF else "sem medidas"
                    metrica = f"{saltos}, {custo}"
                print(f"  {{Fonte: {s}, Fluxo: {f}, Origem: {origem}, Metrica: {metrica}, "
                      f"Destinos: {destinos}, Estado: {rota.estado}}}")
                extra = []
                if s != self.id and not self.rota_valida(rota, agora):
                    extra.append("servidor retirado" if rota.retirada else "sem caminho valido")
                if rota.origem_antiga:
                    extra.append(f"a trocar: ainda aceita de {rota.origem_antiga}")
                if rota.pacotes:
                    extra.append(f"{rota.pacotes} pacotes de video reencaminhados")
                if extra:
                    print(f"      ({'; '.join(extra)})")
            if self.cliente:
                candidatos = self.candidatos_cliente(agora)
                outros = ", ".join(f"{s} {c[0]:.1f} ms" if c[0] != INF else f"{s} ?"
                                   for s, c in sorted(candidatos.items()) if s != self.servidor_atual)
                estado = "a ver" if self.quer_ver else "parado"
                print(f"Cliente ({estado}): fluxo '{self.fluxo}' do servidor {self.servidor_atual or '-'}"
                      f"  |  alternativas: {outros or '-'}  |  {self.frames_por_segundo():.1f} frames/s")

    def marcar(self):
        self.evento("MARCA", "marca do utilizador", f"[x] marca registada as {hora()}")

    def ajuda(self):
        print("Comandos: v = vizinhos, m = metricas, r = rotas, a = ver video, p = parar video,\n"
              "          x = marca no registo (ex.: instante da degradacao), q = sair")

    def ler_teclado(self):
        comandos = {"v": self.mostrar_vizinhos, "m": self.mostrar_metricas, "r": self.mostrar_rotas,
                    "a": self.comando_ver, "p": self.comando_parar, "x": self.marcar,
                    "h": self.ajuda, "?": self.ajuda}
        while self.a_correr and not self.pedido_saida:
            try:
                cmd = input().strip().lower()
            except EOFError:
                # sem teclado (ex.: arrancado em segundo plano): continua ate receber um sinal
                while self.a_correr and not self.pedido_saida:
                    time.sleep(0.5)
                return
            if cmd == "q":
                self.pedido_saida = True
                return
            funcao = comandos.get(cmd)
            if funcao:
                funcao()
            elif cmd:
                print("comando desconhecido (h = ajuda)")

    # =====================================================================
    # Arranque e saida
    # =====================================================================
    def criar_leitor(self):
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
            os.environ["DISPLAY"] = ":0"
            print("[*] DISPLAY nao estava definido: a usar :0")
        try:
            from leitor import Leitor
            return Leitor(self)
        except Exception as e:
            print(f"[!] nao consegui abrir a janela de video ({e})")
            print("    - na VM (fora do CORE) corre:   xhost +local:")
            print("    - falta alguma biblioteca?      sudo apt install python3-tk python3-pil python3-pil.imagetk")
            print("    O cliente continua a funcionar, mas so com texto.")
            return None

    def pedir_saida(self):
        self.pedido_saida = True

    def arrancar(self):
        if self.servidor:
            self.frames = carregar_frames(self.video)
            print(f"[*] video {os.path.basename(self.video)}: {len(self.frames)} frames "
                  f"({len(self.frames) * PERIODO_FRAME:.0f} s, repete em ciclo)")
        funcoes = [self.receber, self.ciclo_hello, self.vigiar, self.ciclo_controlo]
        if self.bootstrap:
            funcoes.append(self.ciclo_vivo)
        if self.servidor:
            funcoes += [self.ciclo_prova, self.ciclo_anuncio, self.emitir]
        leitor = self.criar_leitor() if (self.cliente and self.janela) else None
        if self.cliente and leitor is None:
            funcoes.append(self.ciclo_estatisticas)
        for funcao in funcoes:
            threading.Thread(target=funcao, daemon=True).start()
        papeis = (["SERVIDOR"] if self.servidor else []) + (["CLIENTE"] if self.cliente else [])
        print(f"[*] {self.id} ({' + '.join(papeis) or 'no'}) na porta UDP {self.porta}   "
              f"(v = vizinhos, m = metricas, r = rotas, h = ajuda, q = sair)")
        if leitor is not None:
            # o Tkinter tem de correr na thread principal: o teclado passa para outra thread
            signal.signal(signal.SIGINT, lambda *_: self.pedir_saida())
            signal.signal(signal.SIGTERM, lambda *_: self.pedir_saida())
            threading.Thread(target=self.ler_teclado, daemon=True).start()
            leitor.correr()
        else:
            signal.signal(signal.SIGTERM, sinal_para_sair)
            try:
                self.ler_teclado()
            except KeyboardInterrupt:
                pass
        self.sair()

    def sair(self):
        if not self.a_correr:
            return
        try:
            signal.signal(signal.SIGINT, signal.SIG_IGN)    # nao interromper a saida a meio
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
        except ValueError:
            pass
        if self.servidor:
            self.enviar_anuncio(fim=True)   # avisa ja que vai sair (os clientes trocam de servidor)
            with self.lock:
                tem_destinos = bool(self.rotas[(self.id, self.fluxo)].destinos)
            if tem_destinos:
                print(f"[*] fim anunciado; continuo a emitir {FIM_GRACA:g} s para os clientes trocarem")
                time.sleep(FIM_GRACA)
        if self.cliente:
            envios = []
            with self.lock:
                self.quer_ver = False
                agora = time.time()
                for s in (self.servidor_atual, self.servidor_antigo):
                    if s:
                        envios += self.largar_servidor(s, agora)
            self.enviar_varios(envios)
        for v_id in list(self.vizinhos):
            self.enviar(v_id, {"tipo": "ADEUS", "de": self.id})
        if self.bootstrap:
            try:
                falar_bootstrapper(self.bootstrap, {"tipo": "SAIDA", "id": self.id}, esperar_resposta=False)
            except OSError:
                pass                    # bootstrapper em baixo: nao faz mal
        self.a_correr = False
        self.acordar.set()
        try:
            self.sock.close()
        except OSError:
            pass
        print(f"[*] {self.id} terminou")


def sinal_para_sair(*_):
    raise KeyboardInterrupt


def carregar_frames(caminho):
    """Le o video todo para memoria (lista de frames JPEG), com o VideoStream do livro."""
    try:
        video = VideoStream(caminho)
    except OSError as e:
        raise SystemExit(f"[!] nao consigo abrir o video {caminho}: {e}")
    frames = []
    while True:
        frame = video.nextFrame()
        if not frame:
            break
        if len(frame) > 65000:
            print(f"[!] frame {video.frameNbr()} com {len(frame)} bytes nao cabe num datagrama UDP: ignorado")
            continue
        frames.append(frame)
    if not frames:
        raise SystemExit(f"[!] o video {caminho} nao tem frames")
    return frames


# ---------- bootstrapper (Estrategia 2) ----------
def falar_bootstrapper(endereco, msg, esperar_resposta=True):
    # abre uma ligacao TCP, envia uma linha de JSON e (opcionalmente) le a resposta
    ip, porta = separar_endereco(endereco, PORTA_BOOT)
    with socket.create_connection((ip, porta), timeout=3) as s:
        s.sendall((json.dumps(msg) + "\n").encode())
        if esperar_resposta:
            return json.loads(s.makefile("r").readline())


def pedir_vizinhos(endereco_boot, ident):
    while True:
        try:
            resp = falar_bootstrapper(endereco_boot, {"tipo": "REGISTO", "id": ident})
            if resp["tipo"] == "VIZINHOS":
                print(f"[*] registado no bootstrapper {endereco_boot}: vizinhos "
                      f"{', '.join(v['id'] for v in resp['vizinhos'])}")
                return {v["id"]: v["ip"] for v in resp["vizinhos"]}
            print(f"[!] o bootstrapper recusou: {resp.get('motivo')} (os ids comecam pela letra O)")
            raise SystemExit(1)
        except (OSError, ValueError):
            print("[!] o bootstrapper nao responde, nova tentativa em 2 s")
            time.sleep(2)


def main():
    p = argparse.ArgumentParser(description="No da rede overlay OTT (TP2 de SPM)")
    p.add_argument("--id", required=True, help="identificador do no, ex.: O5 (letra O, nao zero)")
    grupo = p.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--config", help="Estrategia 1: ler os vizinhos do ficheiro do cenario")
    grupo.add_argument("--bootstrap", help="Estrategia 2: IP do bootstrapper")
    p.add_argument("--servidor", nargs="?", const=VIDEO_POR_OMISSAO, metavar="VIDEO",
                   help="este no e um servidor de video (por omissao: video/movie.Mjpeg)")
    p.add_argument("--cliente", action="store_true", help="este no e um cliente (abre a janela)")
    p.add_argument("--sem-janela", action="store_true", help="cliente sem janela (so texto)")
    p.add_argument("--fluxo", default=FLUXO, help="nome do fluxo (por omissao: filme)")
    p.add_argument("--porta", type=int, default=PORTA, help=argparse.SUPPRESS)   # testes locais
    a = p.parse_args()

    if a.servidor and not os.path.exists(a.servidor):
        sys.exit(f"[!] nao encontro o video {a.servidor}\n"
                 f"    copia o movie.Mjpeg (do ProgEx.zip) para {os.path.join(PASTA, 'video')}")

    porta = a.porta
    if a.bootstrap:
        # Estrategia 2: pergunta os vizinhos ao bootstrapper
        vizinhos = pedir_vizinhos(a.bootstrap, a.id)
    else:
        # Estrategia 1 (manual): le os vizinhos do ficheiro do cenario
        with open(a.config) as f:
            nos = json.load(f)["nos"]
        if a.id not in nos:
            sys.exit(f"[!] o id {a.id} nao existe em {a.config} (os ids comecam pela letra O)")
        vizinhos = {v: nos[v]["ip"] for v in nos[a.id]["vizinhos"]}
        porta = separar_endereco(nos[a.id]["ip"], a.porta)[1]
    No(a.id, vizinhos, bootstrap=a.bootstrap, porta=porta, video=a.servidor, fluxo=a.fluxo,
       cliente=a.cliente, janela=not a.sem_janela).arrancar()


if __name__ == "__main__":
    main()
