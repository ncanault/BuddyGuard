#!/usr/bin/env python3
"""Assemble le guide de montage en une seule page HTML autonome.

    python3 docs/guide/build.py

Lit guide.src.html, y intègre les images du dossier img/ et la vue éclatée,
puis écrit docs/guide.html, lisible hors ligne.
"""
import base64
import re
from pathlib import Path

HERE = Path(__file__).parent
CX = 220  # axe vertical de l'empilement


def box(y, w, h, cx=CX, top="f-top"):
    """Un pavé en perspective : y est le centre de la face du dessus."""
    d = round(w * 0.35)
    pts = lambda *p: " ".join(f"{a},{b}" for a, b in p)
    return (
        f'<polygon class="f-l" points="{pts((cx - w, y), (cx, y + d), (cx, y + d + h), (cx - w, y + h))}"/>'
        f'<polygon class="f-r" points="{pts((cx, y + d), (cx + w, y), (cx + w, y + h), (cx, y + d + h))}"/>'
        f'<polygon class="{top}" points="{pts((cx - w, y), (cx, y - d), (cx + w, y), (cx, y + d))}"/>'
    )


def label(n, x, y, title, detail):
    """Une ligne de rappel vers la légende numérotée, à droite."""
    return (
        f'<line class="lead-l" x1="{x}" y1="{y}" x2="436" y2="{y}"/>'
        f'<circle class="badge" cx="450" cy="{y}" r="11"/>'
        f'<text class="badge-t" x="450" y="{y + 4}" text-anchor="middle">{n}</text>'
        f'<text class="t-b" x="470" y="{y - 1}">{title}</text>'
        f'<text class="t-s" x="470" y="{y + 14}">{detail}</text>'
    )


def exploded():
    o = 90  # place réservée au capot, tout en haut
    parts = [f'<line class="axis" x1="{CX}" y1="20" x2="{CX}" y2="{530 + o}"/>']
    # Du bas vers le haut, pour que chaque couche recouvre la précédente.
    parts += [box(440 + o, 150, 26), label(7, CX + 156, 453 + o, "Châssis à chenilles", "deux moteurs 12 V")]
    parts += [label(8, CX + 60, 512 + o, "Contacts de recharge", "sous le châssis, face à la base")]
    parts += [box(385 + o, 140, 8), label(6, CX + 146, 389 + o, "Bac du carénage", "vissé au châssis, loge tout le reste")]
    parts += [box(290 + o, 95, 40, top="f-acc"), label(5, CX + 101, 310 + o, "Batterie", "au fond du bac, au centre")]
    parts += [box(222 + o, 46, 12, cx=CX - 62), box(222 + o, 46, 12, cx=CX + 62)]
    parts += [label(4, CX + 114, 228 + o, "Carte moteur et convertisseur", "L298N à gauche, 5 V à droite")]
    parts += [box(150 + o, 75, 10), label(3, CX + 81, 155 + o, "Raspberry Pi 4", "prises USB vers l'arrière")]
    parts += [box(82 + o, 28, 22, top="f-acc"), label(2, CX + 34, 93 + o, "Caméra", "fixée dans le capot, vers l'avant")]
    parts += [box(70, 150, 30), label(1, CX + 156, 85, "Capot du carénage", "imprimé en 3D, amovible")]
    return (
        '<svg viewBox="0 0 720 640" role="img" aria-label="Vue éclatée du robot, de haut en bas : capot, caméra, '
        "Raspberry Pi, carte moteur et convertisseur, batterie, bac du carénage, châssis à chenilles, contacts de "
        'recharge sous le châssis.">' + "".join(parts) + "</svg>"
    )


def image(match):
    data = (HERE / "img" / f"{match.group(1)}.jpg").read_bytes()
    return "data:image/jpeg;base64," + base64.b64encode(data).decode()


html = (HERE / "guide.src.html").read_text(encoding="utf-8")
html = html.replace("{{SVG:eclate}}", exploded())
html = re.sub(r"\{\{IMG:([\w-]+)\}\}", image, html)
out = HERE.parent / "guide.html"
out.write_text(html, encoding="utf-8")
print(f"{out} : {len(html) // 1024} Ko")
