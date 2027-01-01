# Matériel du prototype

La liste de courses complète, avec prix indicatifs et pièces du carénage, est
dans le guide (`docs/guide.html`, section « Matériel »). Cette page suit l'état
du prototype et son câblage.

Le robot roule sur un châssis à chenilles du commerce et tire toute son
énergie d'une seule batterie. La batterie et la base de recharge proviennent
d'un aspirateur robot Dyson 360 Eye hors d'usage ; ses chenilles n'ont pas pu
être réutilisées (voir plus bas).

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
| Batterie | Dyson RB01, 14,8 V, 5300 mAh, 78 Wh (12 cellules 18650) | Énergie des moteurs et du Pi | Récupérée, **à valider** |
| Prise batterie | Petite carte à quatre lames (J1 à J4) du Dyson | Connexion à la batterie | Récupérée |
| Recharge | Base Dyson, adaptateur 17,8 V / 3 A, barrette de contacts | Recharge du robot posé sur sa base | Récupérée, **à valider** |
| Carte de charge | Module Li-ion 4S, 16,8 V, 1 à 2 A | Arrête la charge à 16,8 V | À acheter |
| Diode | Schottky 5 A, 40 V | Contacts inactifs hors de la base | À acheter |
| Ventilateur | 40 × 40 × 10 mm, 5 V, avec transistor de commande | Refroidit l'électronique dans le carénage | À acheter |
| Servomoteur | SG90 | En réserve : la caméra est fixe pour l'instant | Disponible |
| Capteurs | Quatre de vide, deux de proximité | Marches et obstacles | À vérifier sur le Dyson, sinon à acheter |
| Carénage | Coque imprimée en PETG ignifugé V-0, avec caméra fixe intégrée et socle de lidar au sommet | Habillage et protection | Concept, cotes à valider |
| Lidar et centrale inertielle | Type RPLIDAR C1 ou LD19, MPU-6050 | Cartographie | Étape 2 |

Également disponibles pour la suite : un capteur à ultrasons HC-SR04
(détection d'obstacles), un servomoteur SG90 (inclinaison de la caméra), un
module relais et un kit de capteurs (température pour la V2).

## Points encore ouverts

- **La batterie a coupé sa sortie.** Elle délivrait 16,1 V à sa sortie du
  robot, puis plus rien sur aucune paire de broches : son électronique
  interne s'est mise en veille ou en sécurité. Reste à vérifier qu'une
  remise en charge sur la base la réveille. Sinon, il faudra une batterie de
  remplacement et son chargeur.
- **Rôle des quatre broches.** Dans le robot, J1 portait un fil rouge, J2 un
  fil violet (signal), J3 un fil noir réservé au moteur d'aspiration, J4 un
  fil noir et un jaune. Le fil de la base de recharge arrivait directement
  sur J1 et J4. Cela ne prouve pas que la batterie gère elle-même sa
  charge : 17,8 V sur quatre cellules en série, c'est 4,45 V par cellule
  pour une limite à 4,20 V. Tant qu'une mesure n'a pas montré que la charge
  s'arrête à 16,8 V, prévoir une carte de charge 4S (16,8 V, 1 à 2 A) et
  une diode en série sur les contacts.
- **Tenue de la batterie sur le châssis.** Son logement est moulé dans le
  corps du Dyson : il faut le découper, ou la maintenir par des sangles.
- **Liste de courses complète**, avec les pièces du carénage, de la recharge
  et l'imprimante : voir la section « Matériel » du guide (`docs/guide.html`).
- **Contacts de recharge** : ils doivent se trouver au niveau du sol, face
  aux lames de la base. Le concept de carénage les place trop haut et mal
  orientés : à redessiner avec la base sous les yeux.
- **Imprimante 3D** : Bambu Lab P2S Combo commandée (volume de 256 mm de
  côté). Les grandes pièces de la coque y tiennent en un seul morceau.

## Pourquoi ces choix

- **Châssis du commerce plutôt que les chenilles du Dyson** : les moteurs du
  Dyson ne sont reliés que par une nappe à contacts fins, sans brochage
  connu, signe d'une électronique intégrée que le L298N ne sait pas piloter.
  Le Black Gladiator a des moteurs classiques à deux fils.
- **Une seule batterie** : 78 Wh à l'état neuf, soit plusieurs heures pour
  un Pi 4 et deux petits moteurs, et une seule chose à recharger.
- **Moteurs 12 V sur une batterie de 16 V** : le L298N perd environ 2 V, et
  le logiciel limite la puissance à 70 % (`BUDDYGUARD_MAX_SPEED`), ce qui
  ramène la tension moyenne des moteurs autour de 10 V. Ne pas dépasser
  0.85.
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
  près du bornier). Au-dessus de 12 V ce régulateur surchauffe ; sans le
  cavalier, la logique de la carte doit recevoir son 5 V par le bornier
  `+5V`, d'où la liaison vers le Pi.
- Le fusible se place au plus près de la batterie, sur le fil du plus.
- Régler et mesurer la sortie du convertisseur (5,0 à 5,2 V) avant d'y
  brancher le Pi.
- La masse (`GND`) doit être commune entre le Pi, le L298N et la batterie.
- Ne pas souder sur la batterie ni l'ouvrir : on s'y connecte par sa prise.
- Premier essai robot surélevé, chenilles dans le vide.
- Si un côté tourne à l'envers, inverser ses deux fils sur le bornier (ou
  échanger les deux numéros de broche dans la configuration).
- La caméra se branche sur le port CSI du Pi avec sa nappe, Pi éteint.

## Outils

Tournevis, fer à souder pour les raccords de puissance, multimètre pour
vérifier chaque tension et chaque polarité avant de brancher.
