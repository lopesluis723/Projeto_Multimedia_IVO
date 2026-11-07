# teste.py - Etapa 0: cliente/servidor UDP simples (full-duplex)
# Uso: python3 teste.py   e depois escrever "IP mensagem"
import socket
import threading

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(("", 5000))

def recebe():
    while True:
        msg, addr = s.recvfrom(1024)
        print("Recebi de " + addr[0] + ": " + msg.decode())

t = threading.Thread(target=recebe)
t.daemon = True
t.start()

while True:
    linha = input()
    if " " not in linha:
        print("Formato: IP mensagem")
        continue
    ip, texto = linha.split(" ", 1)
    s.sendto(texto.encode(), (ip, 5000))
