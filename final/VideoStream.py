# VideoStream.py - le um ficheiro MJPEG, um frame de cada vez
#
# Baseado no codigo de apoio do livro "Computer Networking: A Top-Down Approach"
# (Kurose & Ross), distribuido na UC no ProgEx.zip. Mesma interface do original.
#
# Formato do ficheiro (movie.Mjpeg): para cada frame, 5 digitos em ASCII com o
# tamanho do frame em bytes (ex.: b"08533"), seguidos do proprio frame JPEG.


class VideoStream:
    def __init__(self, filename):
        self.filename = filename
        self.file = open(filename, "rb")    # da erro (OSError) se o ficheiro nao existir
        self.frameNum = 0

    def nextFrame(self):
        """Devolve o proximo frame (bytes JPEG), ou b"" no fim do ficheiro."""
        data = self.file.read(5)            # os 5 primeiros bytes dizem o tamanho do frame
        if data:
            framelength = int(data)
            data = self.file.read(framelength)
            self.frameNum += 1
        return data

    def frameNbr(self):
        return self.frameNum
