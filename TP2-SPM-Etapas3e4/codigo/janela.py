# janela.py - janela de video do cliente (Fase 4, passo 2)
#
# Baseado na ideia do ClienteGUI.py do codigo de apoio (ProgEx):
#   - a thread de rede (tratar_dados) poe os frames numa fila;
#   - a janela vai busca-los a cada 20 ms e mostra o mais recente.
# O Tkinter so pode ser usado na thread principal, por isso a janela corre la
# e o teclado passa para outra thread (ver No.arrancar).

import io
import queue
import tkinter as tk

from PIL import Image, ImageTk


class Janela:
    def __init__(self, no):
        self.no = no
        self.fila = queue.Queue(maxsize=100)
        no.fila = self.fila                     # o no passa a entregar os frames aqui
        self.root = tk.Tk()                     # da erro se nao houver ecra (DISPLAY)
        self.root.title(f"OTT - cliente {no.id}")
        self.root.protocol("WM_DELETE_WINDOW", self.fechar)
        self.ecra = tk.Label(self.root, text="escreve 'p filme' no terminal para ver",
                             bg="black", fg="white", width=48, height=16)
        self.ecra.pack(padx=6, pady=6)
        self.estado = tk.Label(self.root, text="", anchor="w", font=("Courier", 10))
        self.estado.pack(fill="x", padx=6, pady=(0, 6))

    def correr(self):
        self.root.after(20, self.atualizar)
        self.root.mainloop()

    def fechar(self):
        self.no.quer_sair = True
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def atualizar(self):
        if self.no.quer_sair:
            self.fechar()
            return
        # tirar da fila todos os frames que chegaram e ficar so com o mais recente
        ultimo = None
        try:
            while True:
                ultimo = self.fila.get_nowait()
        except queue.Empty:
            pass
        if ultimo is not None:
            seq, servidor, jpeg = ultimo
            try:
                foto = ImageTk.PhotoImage(Image.open(io.BytesIO(jpeg)))
                self.ecra.configure(image=foto, text="", width=foto.width(), height=foto.height())
                self.ecra.image = foto          # guardar a referencia (senao a imagem desaparece)
                self.estado.configure(text=f"servidor {servidor}   frame {seq}")
            except Exception:
                pass                            # frame estragado (ex.: perdeu-se um fragmento)
        self.root.after(20, self.atualizar)
