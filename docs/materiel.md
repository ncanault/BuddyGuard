# Matériel du prototype

La liste de courses complète, avec prix indicatifs et pièces du carénage, est
dans le guide (`docs/guide.html`, section « Matériel »). Cette page suit l'état
du prototype et son câblage.

Le robot roule sur un châssis à chenilles du commerce et tire toute son
énergie d'une seule batterie LiFePO4 de 12,8 V, rechargée sur une base à
contacts. Le projet est parti d'un aspirateur robot Dyson 360 Eye hors
d'usage : il n'en reste que l'adaptateur secteur (voir plus bas).

## Composants

| Composant | Modèle | Rôle | État |
|---|---|---|---|
| Ordinateur | Raspberry Pi 4 | Cerveau du robot | Installé, logiciel en service |
| Carte microSD | 32 Go | Système et logiciel | En place |
| Caméra | Module pour port CSI | Vidéo | Commandée |
| Contrôleur moteurs | L298N | Pilote les deux moteurs | Disponible |
| Châssis | DFRobot Black Gladiator (ROB0153) : chenilles, deux moteurs 12 V 320 tr/min (33GB-520) sans codeur, plaque d'environ 139 × 76 × 2 mm, dessus à 52 mm du sol | Propulsion | Reçu, monté |
| Alimentation du Pi | Convertisseur abaisseur 5 V / 5 A à sortie USB (type XY-3606), entrée 20 V ou plus | Fournit le 5 V depuis la batterie | Commandé |
| Protection | Porte-fusible en ligne et fusible plat 5 A | Protège le câblage en sortie de batterie | Commandé |
| Câble | USB-A vers USB-C, 30 cm | Relie le convertisseur au Pi | Commandé |
| Batterie | Eremit 12 V 4 Ah LiFePO4 (12,8 V, ~50 Wh), protection intégrée, prise Power Pole (akku-king.ch) ; 80 × 74 × 38 mm, 12 A continus, charge 2 A conseillés (4 A max) | Énergie des moteurs et du Pi | Commandée |
| Chargeur | Chargeur secteur LiFePO4 12 V, 14,4–14,6 V, 2 A (4 A max) | Charge sur table, hors du robot | Commandé |
| Recharge | Base imprimée à deux plages, adaptateur secteur du Dyson (17,85 V / 3 A mesurés) ; à bord : diode et module abaisseur réglé à 14,4 V / 2 A | Recharge du robot posé sur sa base | À concevoir |
| Capteurs | Quatre de vide, deux de proximité | Marches et obstacles | À vérifier sur le Dyson, sinon à acheter |
| Carénage | Coque imprimée en PETG ignifugé V-0, avec caméra fixe intégrée et socle de lidar au sommet | Habillage et protection | Concept, cotes à valider |
| Lidar et centrale inertielle | Type RPLIDAR C1 ou LD19, MPU-6050 | Cartographie | Étape 2 |

Également disponibles pour la suite : un capteur à ultrasons HC-SR04
(détection d'obstacles), un servomoteur SG90 (inclinaison de la caméra), un
module relais et un kit de capteurs (température pour la V2).

## Points encore ouverts

- **Base de recharge à dessiner** : plages de contact en retrait, fusible,
  repère de visée. Les plages sont sous tension en permanence tant qu'un
  interrupteur magnétique n'est pas ajouté.
- **Logement de la batterie** à redessiner pour le pack de 80 × 74 × 38 mm.
- **Liste de courses complète**, avec les pièces du carénage, de la recharge
  et l'imprimante : voir la section « Matériel » du guide (`docs/guide.html`).
- **Contacts de recharge** : à redessiner avec la nouvelle base, montés sur
  ressort.
- **Imprimante 3D** : Bambu Lab P2S Combo commandée (volume de 256 mm de
  côté). Les grandes pièces de la coque y tiennent en un seul morceau.

## Pourquoi ces choix

- **Châssis du commerce plutôt que les chenilles du Dyson** : les moteurs du
  Dyson ne sont reliés que par une nappe à contacts fins, sans brochage
  connu, signe d'une électronique intégrée que le L298N ne sait pas piloter.
  Le Black Gladiator a des moteurs classiques à deux fils.
- **Batterie du commerce plutôt que celle du Dyson** : sortie du robot, la
  batterie RB01 a coupé sa sortie, et la base ne met ses lames sous tension
  qu'après un dialogue avec la carte mère (elle envoie des impulsions
  d'environ 0,5 V et attend une réponse). L'adaptateur, lui, fournit
  17,85 V en permanence : on le garde pour alimenter notre base.
- **LiFePO4** : la chimie au lithium la moins sujette à l'emballement, pour
  un robot qui se recharge seul. Le pack accepte tout chargeur de 14 à 30 V
  d'après son fabricant ; le module à bord limite le courant à 2 A.
- **Moteurs 12 V sur une batterie de 12,8 V** : plus besoin de les brider.
  La limite logicielle de 70 % (`BUDDYGUARD_MAX_SPEED`) reste la valeur de
  départ.
- **Pi 4** : la nappe de la caméra s'y branche directement et il encode la
  vidéo en H.264 matériellement.

## Câblage

Numéros de broches du connecteur 40 broches du Pi ; les GPIO sont en
numérotation BCM (celle utilisée par le logiciel). Les inscriptions peuvent
varier légèrement d'une carte L298N à l'autre.

Alimentation :

| De | Vers |
|---|---|
| Plus de la batterie | Porte-fusible 5 A, puis bornier `+12V` (ou `VS`) du L298N **et** entrée + du convertisseur |
| Moins de la batterie | Bornier `GND` du L298N **et** entrée − du convertisseur |
| Sortie USB du convertisseur | Prise USB-C du Pi |
| Bornier `+5V` du L298N | Broche 5 V du Pi (broche 2), cavalier du régulateur retiré |

Commande :

| L298N | Relié à |
|---|---|
| `IN1` | GPIO 17 (broche 11) |
| `IN2` | GPIO 27 (broche 13) |
| `IN3` | GPIO 22 (broche 15) |
| `IN4` | GPIO 23 (broche 16) |
| `ENA`, `ENB` | Laisser les cavaliers en place |
| Bornier `GND` | GND du Pi (broche 6), en plus du moins de la batterie |
| `OUT1`, `OUT2` | Moteur gauche |
| `OUT3`, `OUT4` | Moteur droit |

Points d'attention :

- **Retirer le cavalier du régulateur 5 V du L298N** (souvent marqué `5V EN`,
  près du bornier). La batterie pleine dépasse 12 V, ce que ce régulateur supporte mal ; sans le
  cavalier, la logique de la carte doit recevoir son 5 V par le bornier
  `+5V`, d'où la liaison vers le Pi.
- Le fusible se place au plus près de la batterie, sur le fil du plus.
- Régler et mesurer la sortie du convertisseur (5,0 à 5,2 V) avant d'y
  brancher le Pi.
- La masse (`GND`) doit être commune entre le Pi, le L298N et la batterie.
- Ne pas souder sur les fils de la batterie ni l'ouvrir : on s'y connecte par sa prise Power Pole.
- Premier essai robot surélevé, chenilles dans le vide.
- Si un côté tourne à l'envers, inverser ses deux fils sur le bornier (ou
  échanger les deux numéros de broche dans la configuration).
- La caméra se branche sur le port CSI du Pi avec sa nappe, Pi éteint.

## Outils

Tournevis, fer à souder pour les raccords de puissance, multimètre pour
vérifier chaque tension et chaque polarité avant de brancher.
