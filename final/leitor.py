# leitor.py - janela de video do cliente (Fase 4)
#
# Adaptado da ideia do ClienteGUI.py do codigo de apoio (ProgEx), com quatro correcoes:
#   1) o Tkinter so pode ser usado na thread principal: a thread de rede poe os frames numa
#      fila (queue.Queue) e a janela vai busca-los com root.after(20, ...);
#   2) nao ha socket proprio com limite de 0,5 s: os frames chegam pelo socket do no overlay;
#   3) os numeros de sequencia comparam-se em aritmetica modular (dao a volta aos 65535);
#   4) o JPEG le-se da memoria (io.BytesIO), sem ficheiros cache-*.jpg.
# Botoes: Ver (envia ATIVAR), Parar (envia DESATIVAR) e Sair.

import io
import queue
import time
import tkinter as tk

from PIL import Image, ImageTk

INF = float("inf")


class Leitor:
    def __init__(self, no):
        self.no = no
        self.fila = queue.Queue(maxsize=200)
        no.fila = self.fila                     # o no passa a entregar os frames aqui
        self.root = tk.Tk()                     # da erro se nao houver ecra (DISPLAY)
        self.root.title(f"OTT - cliente {no.id}")
        self.root.protocol("WM_DELETE_WINDOW", self.fechar)

        self.ecra = tk.Label(self.root, text="a espera do video...", bg="black", fg="white",
                             width=48, height=16)
        self.ecra.pack(padx=6, pady=6)
        self.estado = tk.Label(self.root, text="", anchor="w", justify="left", font=("Courier", 10))
        self.estado.pack(fill="x", padx=6)
        barra = tk.Frame(self.root)
        barra.pack(pady=6)
        tk.Button(barra, text="Ver", width=10, command=self.no.comando_ver).pack(side="left", padx=3)
        tk.Button(barra, text="Parar", width=10, command=self.no.comando_parar).pack(side="left", padx=3)
        tk.Button(barra, text="Sair", width=10, command=self.fechar).pack(side="left", padx=3)

        self.ultimo = None          # numero de sequencia do frame mostrado
        self.servidor = None        # servidor de onde veio o frame mostrado
        self.hora_ultimo = 0
        self.tem_imagem = False
        self.proximo_texto = 0

    def correr(self):
        self.root.after(20, self.atualizar)
        self.root.mainloop()

    def fechar(self):
        self.no.pedir_saida()
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def atualizar(self):
        if self.no.pedido_saida or not self.no.a_correr:
            self.fechar()
            return
        agora = time.time()
        jpeg = None
        try:
            while True:
                seq, servidor, dados = self.fila.get_nowait()
                # so frames mais recentes do que o mostrado (os repetidos vem do outro servidor
                # durante uma troca, com o mesmo numero de sequencia)
                if (self.ultimo is None or agora - self.hora_ultimo > 2
                        or 0 < (seq - self.ultimo) % 65536 < 32768):
                    self.ultimo, self.servidor, self.hora_ultimo = seq, servidor, agora
                    jpeg = dados
        except queue.Empty:
            pass
        if jpeg is not None:
            try:
                foto = ImageTk.PhotoImage(Image.open(io.BytesIO(jpeg)))
                self.ecra.configure(image=foto, text="", width=foto.width(), height=foto.height())
                self.ecra.image = foto          # guardar referencia (senao o Python apaga a imagem)
                self.tem_imagem = True
            except Exception:
                pass                            # frame estragado (ex.: fragmento IP perdido)
        if agora >= self.proximo_texto:
            self.proximo_texto = agora + 0.25
            self.estado.configure(text=self.texto_estado(agora))
        self.root.after(20, self.atualizar)

    def texto_estado(self, agora):
        atual, lista = self.no.resumo_cliente()
        if not self.no.quer_ver:
            linha1 = "PARADO (carrega em Ver)"
        elif self.ultimo is None:
            linha1 = "a pedir o video..."
        elif agora - self.hora_ultimo > 1:
            linha1 = f"sem video ha {agora - self.hora_ultimo:.0f} s (servidor pedido: {atual or '-'})"
        else:
            linha1 = (f"Servidor ativo: {self.servidor}   frame {self.ultimo}   "
                      f"{self.no.frames_por_segundo():.0f} frames/s")
        custos = []
        for s, custo, valido in lista:
            valor = f"{custo:.1f} ms" if custo != INF else "?"
            marca = " <- a ver" if s == atual else ("" if valido else " (indisponivel)")
            custos.append(f"{s} {valor}{marca}")
        return linha1 + "\nCustos: " + (" | ".join(custos) or "-")
