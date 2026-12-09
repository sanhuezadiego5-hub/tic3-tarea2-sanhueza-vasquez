"""Ventanas de 400 XYZ cada 200 muestras nuevas; sin interpolar."""
from collections import deque


class WindowBuffer:
    def __init__(self):
        self.reset()

    def reset(self):
        self.rows = deque(maxlen=400)
        self.expected = None
        self.identity = None
        self.count = 0

    def push(self, identity, sequence, xyz):
        """Retorna (secuencia final, ventana) solo en 400, 600, 800, ...

        Un salto, reinicio o cambio de sesión empieza un calentamiento nuevo.
        Los reenvíos se deduplican antes de llegar a este buffer.
        """
        if self.identity != identity or (self.expected is not None and sequence != self.expected):
            self.reset()
            self.identity = identity
        self.rows.append(tuple(xyz))
        self.expected = (sequence + 1) & 0xffffffff
        self.count += 1
        if self.count >= 400 and (self.count - 400) % 200 == 0:
            return sequence, list(self.rows)
        return None
