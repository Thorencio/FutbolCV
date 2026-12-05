"""Separación de jugadores por equipo según el color de la camiseta.

Para cada jugador detectado se toma la zona del torso, se descartan los píxeles
verdes (pasto) y se calcula el color mediano en espacio LAB. Con muestras de
varios frames se entrena un K-means de 2 grupos (los dos equipos). Las
detecciones muy lejanas a ambos grupos (árbitros, arqueros) quedan como "otro".
"""
import cv2
import numpy as np
from sklearn.cluster import KMeans

OTRO = -1
NOMBRES = {0: "A", 1: "B", OTRO: "otro"}


class ClasificadorEquipos:
    def __init__(self, umbral_otro=None):
        self.kmeans = None
        self.umbral_otro = umbral_otro
        self.umbral = None

    @property
    def listo(self):
        return self.kmeans is not None

    @staticmethod
    def extraer(frame, box):
        """Color representativo (LAB) de la camiseta del jugador en `box` = (x1, y1, x2, y2)."""
        h_img, w_img = frame.shape[:2]
        x1, y1, x2, y2 = [int(v) for v in box]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w_img, x2), min(h_img, y2)
        h, w = y2 - y1, x2 - x1
        if h < 20 or w < 8:
            return None
        torso = frame[y1 + int(0.15 * h): y1 + int(0.55 * h),
                      x1 + int(0.2 * w): x2 - int(0.2 * w)]
        if torso.size == 0:
            return None
        hsv = cv2.cvtColor(torso, cv2.COLOR_BGR2HSV)
        hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        verde = (hue >= 35) & (hue <= 85) & (sat > 50) & (val > 40)
        lab = cv2.cvtColor(torso, cv2.COLOR_BGR2LAB).reshape(-1, 3)[~verde.ravel()]
        if len(lab) < 15:
            return None
        return np.median(lab, axis=0).astype(np.float32)

    def ajustar(self, muestras):
        X = np.asarray([m for m in muestras if m is not None], np.float32)
        if len(X) < 10:
            self.kmeans = None
            return False
        self.kmeans = KMeans(n_clusters=2, n_init=10, random_state=0).fit(X)
        d = np.linalg.norm(X - self.kmeans.cluster_centers_[self.kmeans.labels_], axis=1)
        self.umbral = self.umbral_otro or max(3.0 * float(np.median(d)), 20.0)
        return True

    def predecir(self, color):
        if not self.listo or color is None:
            return None
        d = np.linalg.norm(self.kmeans.cluster_centers_ - color, axis=1)
        k = int(np.argmin(d))
        return k if d[k] <= self.umbral else OTRO

    def colores_bgr(self):
        """Color BGR de cada equipo (el centro de cada grupo), útil para dibujar."""
        if not self.listo:
            return {}
        lab = np.clip(self.kmeans.cluster_centers_, 0, 255).astype(np.uint8).reshape(1, -1, 3)
        bgr = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR).reshape(-1, 3)
        return {i: tuple(int(c) for c in bgr[i]) for i in range(len(bgr))}
