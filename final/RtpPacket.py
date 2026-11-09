# RtpPacket.py - pacote RTP (RFC 3550, cabecalho fixo de 12 bytes)
#
# Baseado no codigo de apoio do livro "Computer Networking: A Top-Down Approach"
# (Kurose & Ross), distribuido na UC no ProgEx.zip. Mantem a mesma interface
# (encode / decode / seqNum / timestamp / getPayload / getPacket), por isso pode
# ser trocado pelo ficheiro original sem mexer no resto do codigo.
#
# Cabecalho RTP (12 bytes):
#   byte 0:      V(2 bits) P(1) X(1) CC(4)
#   byte 1:      M(1) PT(7)              PT = 26 -> JPEG
#   bytes 2-3:   numero de sequencia     (0 a 65535, depois da a volta)
#   bytes 4-7:   timestamp               (aqui: segundos inteiros, como no original)
#   bytes 8-11:  SSRC                    (aqui: numero do servidor, 1 para O1, 12 para O12)

from time import time

HEADER_SIZE = 12


class RtpPacket:
    def __init__(self):
        self.header = bytearray(HEADER_SIZE)
        self.payload = b""

    def encode(self, version, padding, extension, cc, seqnum, marker, pt, ssrc, payload):
        """Preenche o cabecalho RTP e guarda a carga (payload)."""
        timestamp = int(time())
        header = bytearray(HEADER_SIZE)
        header[0] = ((version & 0x03) << 6) | ((padding & 0x01) << 5) | ((extension & 0x01) << 4) | (cc & 0x0F)
        header[1] = ((marker & 0x01) << 7) | (pt & 0x7F)
        header[2] = (seqnum >> 8) & 0xFF
        header[3] = seqnum & 0xFF
        header[4] = (timestamp >> 24) & 0xFF
        header[5] = (timestamp >> 16) & 0xFF
        header[6] = (timestamp >> 8) & 0xFF
        header[7] = timestamp & 0xFF
        header[8] = (ssrc >> 24) & 0xFF
        header[9] = (ssrc >> 16) & 0xFF
        header[10] = (ssrc >> 8) & 0xFF
        header[11] = ssrc & 0xFF
        self.header = header
        self.payload = payload

    def decode(self, byteStream):
        """Separa um pacote recebido em cabecalho e carga."""
        self.header = bytearray(byteStream[:HEADER_SIZE])
        self.payload = byteStream[HEADER_SIZE:]

    def version(self):
        return int(self.header[0] >> 6)

    def seqNum(self):
        return int(self.header[2] << 8 | self.header[3])

    def timestamp(self):
        return int(self.header[4] << 24 | self.header[5] << 16 | self.header[6] << 8 | self.header[7])

    def payloadType(self):
        return int(self.header[1] & 127)

    def ssrc(self):
        return int(self.header[8] << 24 | self.header[9] << 16 | self.header[10] << 8 | self.header[11])

    def getPayload(self):
        return self.payload

    def getPacket(self):
        return bytes(self.header) + bytes(self.payload)
