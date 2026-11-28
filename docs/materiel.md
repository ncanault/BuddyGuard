# Liste de matériel de la V1

Les prix sont des ordres de grandeur (France, fin 2026) et varient selon le
revendeur. Budget total : environ 150 €, moins si tu as déjà un Pi.

## À acheter

| # | Composant | Recommandation | Prix indicatif |
|---|---|---|---|
| 1 | Ordinateur | Raspberry Pi 4 modèle B, 2 Go | 50 € |
| 2 | Caméra | Raspberry Pi Camera Module 3 **Wide** (120°) | 40 € |
| 3 | Carte microSD | 32 Go, classe A1 (SanDisk, Samsung) | 8 € |
| 4 | Châssis | Kit châssis robot 2WD : 2 moteurs « TT » jaunes, 2 roues, 1 roue folle | 15 € |
| 5 | Contrôleur moteurs | Module DRV8833 | 3 € |
| 6 | Alimentation du Pi | Batterie externe USB 10 000 mAh, sortie 5 V / 3 A | 20 € |
| 7 | Alimentation des moteurs | Boîtier 4 piles AA avec interrupteur + 4 accus NiMH | 15 € |
| 8 | Câblage | Fils Dupont femelle-femelle et mâle-femelle, câble USB-C court | 6 € |
| 9 | Fixation | Entretoises M2.5, colliers, adhésif double face | 5 € |

## Pourquoi ces choix

- **Pi 4 plutôt que Pi 5** : le Pi 4 encode la vidéo en H.264 matériellement,
  le Pi 5 non. Il consomme aussi moins. Un **Pi Zero 2 W** (environ 18 €)
  fonctionne également et consomme encore moins, mais il est plus lent à
  installer et demande un câble caméra spécifique (connecteur 22 broches).
- **Caméra grand-angle** : avec 120° de champ, on voit les obstacles sur les
  côtés et on pilote beaucoup plus facilement. La version **NoIR** associée à
  des LED infrarouges permettrait de voir dans le noir (prévu en V2).
- **DRV8833 plutôt que L298N** : le L298N, très répandu dans les kits, perd
  environ 2 V en chaleur, ce qui est énorme sur 5 V de piles. Le DRV8833 est
  plus petit, plus efficace et se pilote avec seulement 4 fils.
- **Deux alimentations séparées** : les moteurs créent des chutes de tension
  qui feraient redémarrer le Pi s'ils partageaient sa batterie. C'est la
  solution la plus simple et la plus sûre pour débuter. La V3 (base de
  recharge) passera à une batterie unique.
- **Batterie externe** : vérifier qu'elle délivre bien 3 A et qu'elle accepte
  d'être chargée pendant qu'elle alimente (« pass-through »), pour laisser le
  robot branché pendant une absence.

## Câblage

Numéros de broches du connecteur 40 broches du Pi ; les GPIO sont en
numérotation BCM (celle utilisée par le logiciel).

| DRV8833 | Relié à |
|---|---|
| `AIN1` | GPIO 17 (broche 11) |
| `AIN2` | GPIO 27 (broche 13) |
| `BIN1` | GPIO 22 (broche 15) |
| `BIN2` | GPIO 23 (broche 16) |
| `GND` | GND du Pi (broche 6) **et** pôle − du boîtier de piles |
| `VM` (ou `VCC`) | Pôle + du boîtier de piles |
| `SLP` (ou `EEP`) | 3,3 V du Pi (broche 1), si le module ne l'active pas déjà |
| `AOUT1`, `AOUT2` | Moteur gauche |
| `BOUT1`, `BOUT2` | Moteur droit |

Points d'attention :

- La masse (`GND`) doit être commune entre le Pi, le DRV8833 et les piles,
  sinon les moteurs ne répondent pas.
- Ne jamais relier le + des piles au Pi.
- Si un moteur tourne à l'envers, inverser ses deux fils sur le DRV8833 (ou
  échanger les deux numéros de broche dans la configuration).
- La caméra se branche sur le port CSI du Pi avec sa nappe, Pi éteint.

## Outils

Un petit tournevis cruciforme suffit si le module DRV8833 est vendu avec ses
broches déjà soudées. Sinon, il faut un fer à souder pour les broches du
module et les fils des moteurs (les moteurs TT sont souvent livrés sans fils).
