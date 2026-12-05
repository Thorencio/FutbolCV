"""Geometría de la cancha y homografía (píxeles del video -> metros en la cancha).

Sistema de coordenadas en metros:
    - Origen (0, 0) en una esquina de la cancha.
    - X recorre el largo (0 .. largo), de un arco al otro.
    - Y recorre el ancho (0 .. ancho), de una banda a la otra.
Visto en el minimapa, (0, 0) es la esquina superior izquierda.
"""
import json
import math

import cv2
import numpy as np


class Cancha:
    def __init__(self, largo=105.0, ancho=68.0):
        self.largo = float(largo)
        self.ancho = float(ancho)

    # ------------------------------------------------------------------ líneas
    def lineas(self):
        """Lista de polilíneas (arrays Nx2 en metros) con todas las marcas de la cancha."""
        L, A = self.largo, self.ancho
        cy = A / 2
        lineas = [
            np.array([(0, 0), (L, 0), (L, A), (0, A), (0, 0)], float),
            np.array([(L / 2, 0), (L / 2, A)], float),
            _circulo((L / 2, cy), 9.15),
        ]
        theta0 = math.acos(5.5 / 9.15)  # donde el arco del penal corta el área grande
        for x0, s in ((0.0, 1), (L, -1)):
            lineas.append(np.array([(x0, cy - 20.16), (x0 + s * 16.5, cy - 20.16),
                                    (x0 + s * 16.5, cy + 20.16), (x0, cy + 20.16)], float))
            lineas.append(np.array([(x0, cy - 9.16), (x0 + s * 5.5, cy - 9.16),
                                    (x0 + s * 5.5, cy + 9.16), (x0, cy + 9.16)], float))
            centro = (x0 + s * 11.0, cy)
            if s == 1:
                lineas.append(_arco(centro, 9.15, -theta0, theta0))
            else:
                lineas.append(_arco(centro, 9.15, math.pi - theta0, math.pi + theta0))
        return lineas

    # ------------------------------------------------------ puntos de referencia
    def puntos_referencia(self):
        """Puntos fáciles de identificar en el video, con sus coordenadas en metros."""
        L, A = self.largo, self.ancho
        cy = A / 2
        p = {
            "Esquina superior izquierda": (0, 0),
            "Esquina inferior izquierda": (0, A),
            "Esquina superior derecha": (L, 0),
            "Esquina inferior derecha": (L, A),
            "Mitad de cancha - banda superior": (L / 2, 0),
            "Mitad de cancha - banda inferior": (L / 2, A),
            "Centro de la cancha": (L / 2, cy),
            "Círculo central - arriba": (L / 2, cy - 9.15),
            "Círculo central - abajo": (L / 2, cy + 9.15),
        }
        for lado, x0, s in (("izquierda", 0.0, 1), ("derecha", L, -1)):
            p[f"Área grande {lado} - esquina en línea de fondo arriba"] = (x0, cy - 20.16)
            p[f"Área grande {lado} - esquina en línea de fondo abajo"] = (x0, cy + 20.16)
            p[f"Área grande {lado} - esquina frontal arriba"] = (x0 + s * 16.5, cy - 20.16)
            p[f"Área grande {lado} - esquina frontal abajo"] = (x0 + s * 16.5, cy + 20.16)
            p[f"Área chica {lado} - esquina frontal arriba"] = (x0 + s * 5.5, cy - 9.16)
            p[f"Área chica {lado} - esquina frontal abajo"] = (x0 + s * 5.5, cy + 9.16)
            p[f"Punto penal {lado}"] = (x0 + s * 11.0, cy)
        return [(nombre, (float(x), float(y))) for nombre, (x, y) in p.items()]

    # ---------------------------------------------------------------- minimapa
    def minimapa_base(self, px_por_metro=6, margen=3.0):
        """Imagen BGR de la cancha vista desde arriba y función metros -> píxeles."""
        w = int((self.largo + 2 * margen) * px_por_metro)
        h = int((self.ancho + 2 * margen) * px_por_metro)
        img = np.full((h, w, 3), (60, 140, 60), np.uint8)

        def a_px(x, y):
            return (int(round((x + margen) * px_por_metro)),
                    int(round((y + margen) * px_por_metro)))

        for linea in self.lineas():
            pts = np.array([a_px(x, y) for x, y in linea], np.int32)
            cv2.polylines(img, [pts], False, (235, 235, 235), 1, cv2.LINE_AA)
        return img, a_px


def _circulo(centro, r, n=64):
    return _arco(centro, r, 0, 2 * math.pi, n)


def _arco(centro, r, a0, a1, n=32):
    ang = np.linspace(a0, a1, n)
    return np.stack([centro[0] + r * np.cos(ang), centro[1] + r * np.sin(ang)], axis=1)


class Homografia:
    """Transforma puntos entre la imagen del video y la cancha (metros)."""

    def __init__(self, pts_imagen, pts_cancha):
        pts_imagen = np.asarray(pts_imagen, np.float32)
        pts_cancha = np.asarray(pts_cancha, np.float32)
        if len(pts_imagen) < 4:
            raise ValueError("Se necesitan al menos 4 puntos para calcular la homografía.")
        metodo = 0 if len(pts_imagen) == 4 else cv2.RANSAC
        H, _ = cv2.findHomography(pts_imagen, pts_cancha, metodo, 3.0)
        if H is None:
            raise ValueError("No se pudo calcular la homografía (¿puntos alineados o repetidos?).")
        self.H = H
        self.H_inv = np.linalg.inv(H)
        self.pts_imagen = pts_imagen
        self.pts_cancha = pts_cancha

    @classmethod
    def desde_json(cls, ruta):
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        img = [p["imagen"] for p in datos["puntos"]]
        cancha = [p["cancha"] for p in datos["puntos"]]
        h = cls(img, cancha)
        h.largo = datos.get("largo", 105.0)
        h.ancho = datos.get("ancho", 68.0)
        return h

    def a_cancha(self, pts):
        pts = np.asarray(pts, np.float32).reshape(-1, 1, 2)
        if len(pts) == 0:
            return np.empty((0, 2), np.float32)
        return cv2.perspectiveTransform(pts, self.H).reshape(-1, 2)

    def a_imagen(self, pts):
        pts = np.asarray(pts, np.float32).reshape(-1, 1, 2)
        if len(pts) == 0:
            return np.empty((0, 2), np.float32)
        return cv2.perspectiveTransform(pts, self.H_inv).reshape(-1, 2)

    def error_reproyeccion(self):
        """Error medio (en metros) de los puntos de calibración."""
        est = self.a_cancha(self.pts_imagen)
        return float(np.mean(np.linalg.norm(est - self.pts_cancha, axis=1)))

    def dibujar_lineas(self, frame, cancha, color=(0, 255, 255), grosor=2):
        """Proyecta las líneas de la cancha sobre el frame (sirve para verificar la calibración)."""
        h, w = frame.shape[:2]
        for linea in cancha.lineas():
            # densificar para que la proyección de rectas largas se vea bien
            densa = []
            for a, b in zip(linea[:-1], linea[1:]):
                for t in np.linspace(0, 1, 20, endpoint=False):
                    densa.append(a + (b - a) * t)
            densa.append(linea[-1])
            pts = self.a_imagen(np.array(densa))
            pts = np.clip(pts, -4 * w, 5 * w).astype(np.int32)
            cv2.polylines(frame, [pts], False, color, grosor, cv2.LINE_AA)
        return frame
