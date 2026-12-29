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
    parts = [f'<line class="axis" x1="{CX}" y1="40" x2="{CX}" y2="530"/>']
    # Du bas vers le haut, pour que chaque couche recouvre la précédente.
    parts += [box(440, 150, 26), label(6, CX + 156, 453, "Châssis à chenilles", "deux moteurs 12 V")]
    parts += [label(7, CX + 60, 512, "Contacts de recharge", "sous le châssis, face à la base")]
    parts += [box(352, 95, 40, top="f-acc"), label(5, CX + 101, 372, "Batterie", "au centre, le plus bas possible")]
    parts += [box(280, 140, 8), label(4, CX + 146, 284, "Plateau", "porte les cartes, sur entretoises")]
    parts += [box(222, 46, 12, cx=CX - 62), box(222, 46, 12, cx=CX + 62)]
    parts += [label(3, CX + 114, 228, "Carte moteur et convertisseur", "L298N à gauche, 5 V à droite")]
    parts += [box(150, 75, 10), label(2, CX + 81, 155, "Raspberry Pi 4", "prises USB vers l'arrière")]
    parts += [box(82, 28, 22, top="f-acc"), label(1, CX + 34, 93, "Caméra", "en haut, tournée vers l'avant")]
    return (
        '<svg viewBox="0 0 720 550" role="img" aria-label="Vue éclatée du robot, de haut en bas : caméra, '
        "Raspberry Pi, carte moteur et convertisseur, plateau, batterie, châssis à chenilles, contacts de "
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
