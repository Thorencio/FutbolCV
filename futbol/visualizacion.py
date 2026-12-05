"""Dibujo de anotaciones sobre el video y del minimapa."""
import cv2
import numpy as np

COLOR_OTRO = (0, 215, 255)       # amarillo: árbitros / arqueros / sin clasificar
COLOR_SIN_EQUIPO = (200, 200, 200)
COLOR_RESALTADO = (255, 0, 255)  # magenta para el jugador seleccionado
COLOR_PELOTA = (0, 255, 255)


def color_texto(bgr):
    b, g, r = bgr
    return (0, 0, 0) if (0.299 * r + 0.587 * g + 0.114 * b) > 140 else (255, 255, 255)


def dibujar_jugador(frame, box, tid, color, resaltado=False):
    x1, y1, x2, y2 = [int(v) for v in box]
    cx, w = (x1 + x2) // 2, min(60, max(10, x2 - x1))
    if resaltado:
        cv2.ellipse(frame, (cx, y2), (int(w * 0.75), int(w * 0.25)), 0, 0, 360,
                    COLOR_RESALTADO, 3, cv2.LINE_AA)
        tri = np.array([(cx, y1 - 6), (cx - 9, y1 - 22), (cx + 9, y1 - 22)], np.int32)
        cv2.fillPoly(frame, [tri], COLOR_RESALTADO)
    cv2.ellipse(frame, (cx, y2), (int(w * 0.6), int(w * 0.18)), 0, -45, 235,
                color, 2, cv2.LINE_AA)
    texto = str(tid)
    (tw, th), _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    rx1, ry1 = cx - tw // 2 - 4, y2 + int(w * 0.18) + 2
    cv2.rectangle(frame, (rx1, ry1), (rx1 + tw + 8, ry1 + th + 6), color, -1)
    cv2.putText(frame, texto, (rx1 + 4, ry1 + th + 2), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                color_texto(color), 1, cv2.LINE_AA)


def dibujar_pelota(frame, box):
    x1, y1, x2, _ = [int(v) for v in box]
    cx = (x1 + x2) // 2
    tri = np.array([(cx, y1 - 4), (cx - 8, y1 - 18), (cx + 8, y1 - 18)], np.int32)
    cv2.fillPoly(frame, [tri], COLOR_PELOTA)
    cv2.polylines(frame, [tri], True, (0, 0, 0), 1, cv2.LINE_AA)


def dibujar_estela(frame, puntos, color=COLOR_RESALTADO):
    if len(puntos) < 2:
        return
    pts = np.array(puntos, np.int32)
    for i in range(1, len(pts)):
        grosor = 1 + int(3 * i / len(pts))
        cv2.line(frame, tuple(pts[i - 1]), tuple(pts[i]), color, grosor, cv2.LINE_AA)


def dibujar_minimapa(base, a_px, jugadores, pelota=None):
    """jugadores: lista de (x_m, y_m, color_bgr, resaltado)."""
    img = base.copy()
    for x, y, color, resaltado in jugadores:
        p = a_px(x, y)
        if resaltado:
            cv2.circle(img, p, 9, COLOR_RESALTADO, 2, cv2.LINE_AA)
        cv2.circle(img, p, 5, color, -1, cv2.LINE_AA)
        cv2.circle(img, p, 5, (0, 0, 0), 1, cv2.LINE_AA)
    if pelota is not None:
        p = a_px(*pelota)
        cv2.circle(img, p, 4, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(img, p, 4, (0, 0, 0), 1, cv2.LINE_AA)
    return img


def superponer(frame, mini, ancho_rel=0.3, alpha=0.85, margen=15):
    """Pega el minimapa en la esquina inferior derecha del frame."""
    h, w = frame.shape[:2]
    mw = int(w * ancho_rel)
    mh = int(mini.shape[0] * mw / mini.shape[1])
    if mh >= h - 2 * margen:
        return frame
    mini = cv2.resize(mini, (mw, mh), interpolation=cv2.INTER_AREA)
    y0, x0 = h - mh - margen, w - mw - margen
    roi = frame[y0:y0 + mh, x0:x0 + mw]
    frame[y0:y0 + mh, x0:x0 + mw] = cv2.addWeighted(mini, alpha, roi, 1 - alpha, 0)
    return frame


def leyenda(frame, colores_equipo, n_frame, t):
    y = 25
    cv2.rectangle(frame, (10, 5), (300, 35 + 22 * len(colores_equipo)), (0, 0, 0), -1)
    cv2.putText(frame, f"frame {n_frame}  t={t:6.1f}s", (18, y), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (255, 255, 255), 1, cv2.LINE_AA)
    for nombre, color in colores_equipo.items():
        y += 22
        cv2.circle(frame, (25, y - 5), 7, color, -1)
        cv2.putText(frame, nombre, (40, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (255, 255, 255), 1, cv2.LINE_AA)
