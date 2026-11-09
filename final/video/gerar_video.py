#!/usr/bin/env python3
# gerar_video.py - gera um video de TESTE no mesmo formato do movie.Mjpeg
#
# Cada frame mostra o seu numero em grande e uma barra a andar. Serve para ver na janela
# do cliente se o video passa sem saltos quando o cliente troca de servidor.
# (O video oficial dos testes continua a ser o movie.Mjpeg do ProgEx.zip.)
#
# Uso:  python3 gerar_video.py                 -> cria teste.Mjpeg (500 frames, 25 s)
#       python3 gerar_video.py outro.Mjpeg 200 -> 200 frames
# Precisa do PIL:  sudo apt install python3-pil

import os
import sys
import io

from PIL import Image, ImageDraw

LARGURA, ALTURA = 384, 288


def texto_grande(texto, escala):
    """Desenha texto com a letra por omissao do PIL e amplia-o (funciona sem fontes instaladas)."""
    pequeno = Image.new("L", (8 * len(texto) + 4, 14), 0)
    ImageDraw.Draw(pequeno).text((2, 1), texto, fill=255)
    return pequeno.resize((pequeno.width * escala, pequeno.height * escala), Image.NEAREST)


def frame(i, total):
    cor = (30 + (i * 3) % 80, 40, 90 + (i * 5) % 120)
    img = Image.new("RGB", (LARGURA, ALTURA), cor)
    d = ImageDraw.Draw(img)
    x = int(i / total * (LARGURA - 40))
    d.rectangle([x, ALTURA - 40, x + 40, ALTURA - 20], fill=(255, 200, 0))     # barra a andar
    d.rectangle([0, ALTURA - 12, int((i + 1) / total * LARGURA), ALTURA], fill=(0, 220, 120))
    numero = texto_grande(f"{i:03d}", 8)
    img.paste((255, 255, 255), ((LARGURA - numero.width) // 2, 70), numero)
    rotulo = texto_grande("video de teste OTT", 2)
    img.paste((220, 220, 220), ((LARGURA - rotulo.width) // 2, 20), rotulo)
    saida = io.BytesIO()
    img.save(saida, "JPEG", quality=70)
    return saida.getvalue()


def main():
    pasta = os.path.dirname(os.path.abspath(__file__))
    nome = sys.argv[1] if len(sys.argv) > 1 else os.path.join(pasta, "teste.Mjpeg")
    total = int(sys.argv[2]) if len(sys.argv) > 2 else 500
    tamanhos = []
    with open(nome, "wb") as f:
        for i in range(total):
            jpeg = frame(i, total)
            f.write(b"%05d" % len(jpeg))       # 5 digitos com o tamanho, como o movie.Mjpeg
            f.write(jpeg)
            tamanhos.append(len(jpeg))
    print(f"{nome}: {total} frames, {min(tamanhos)} a {max(tamanhos)} bytes "
          f"(media {sum(tamanhos) // total} bytes)")


if __name__ == "__main__":
    main()
