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
| Caméra | Raspberry Pi Camera Module 3 NoIR Wide : capteur Sony IMX708 de 12 mégapixels, mise au point automatique, champ de 120° en diagonale, sans filtre infrarouge ; carte de 25 × 24 mm | Vidéo de jour, et de nuit avec un éclairage infrarouge | Retenue ; image en direct validée, aucune sous-tension. Une caméra « vision de nuit » à capteur OV5647 a été essayée et écartée (sous-tension du Pi) ; ses deux LED infrarouges seront réutilisées, alimentées à part (3,21 V mesurés entre leurs deux pattes, le plus sur la patte voisine du capteur de luminosité ; lentille d'environ 20,5 mm, deux pattes de fixation M2). Mise au point automatique essayée : fonctionne |
| Contrôleur moteurs | DFRobot DRI0002 (puce L298, 2 A par moteur), bornes E1, M1, E2, M2 ; carte de 47 × 53 mm (relevés sur photo), 26,6 mm de haut (mesuré), ailettes dépassant d'environ 3 mm | Pilote les deux moteurs | Reçu |
| Châssis | DFRobot Black Gladiator (ROB0153) : chenilles, deux moteurs 12 V 320 tr/min (33GB-520) sans codeur, plaque de 139 × 76 × 2 mm, dessus à 52 mm du sol ; 200 × 175 mm hors tout, chenilles de 60 mm de haut | Propulsion | Reçu, monté, mesuré |
| Alimentation du Pi | Convertisseur abaisseur 5 V / 5 A à sortie USB (type XY-3606), entrée 20 V ou plus | Fournit le 5 V depuis la batterie | Commandé |
| Protection | Porte-fusible en ligne et fusible plat 5 A | Protège le câblage en sortie de batterie | Commandé |
| Câble | USB-A vers USB-C, 30 cm | Relie le convertisseur au Pi | Commandé |
| Batterie | Eremit 12 V 4 Ah LiFePO4 (12,8 V, ~50 Wh), protection intégrée, prise Power Pole (akku-king.ch) ; 80 × 74 × 38 mm, 12 A continus, charge 2 A conseillés (4 A max) | Énergie des moteurs et du Pi | Commandée |
| Chargeur | Chargeur secteur LiFePO4 12 V, 14,4–14,6 V, 2 A (4 A max) | Charge sur table, hors du robot | Commandé |
| Recharge | Base imprimée à deux plages sur ressort, languette entre les chenilles, panneau à repère, logement d'interrupteur magnétique ; adaptateur secteur du Dyson (17,85 V / 3 A mesurés) ; à bord : diode et module abaisseur réglé à 14,4 V / 2 A | Recharge du robot posé sur sa base | Dessinée en 3D ; partie électrique à concevoir |
| Recharge à bord | Module abaisseur XL4015 à limitation de courant, diode Schottky 1N5822 | Charge la batterie depuis les contacts | Commandé |
| Jauge de batterie | Module INA219 (I2C), sur le fil plus de la batterie | Niveau de la batterie, détection de la charge | Commandé ; logiciel écrit, pas encore essayé sur le robot |
| Barre de niveau de batterie | Barrette de 8 LED adressables WS2812 RGB (Purecrea Neopixel Stick, 54 × 10 × 3,5 mm), 5 V, données sur la broche 19 (GPIO10) | Affiche le niveau de la batterie à l'arrière de la coque | Commandée ; logiciel écrit, essayé en simulation seulement ; l'installation active le bus SPI |
| Alimentation des lampes infrarouges | Convertisseur DFRobot DC-DC Multi-Output, sortie fixe 3,3 V (pastille à ponter), 3 A, entrée 7,5 à 30 V | Alimente les deux lampes infrarouges depuis la batterie, sans passer par le Pi | Commandé |
| Microphone | Module SPH0645 (I2S), environ 17 × 13 mm : 3V sur 3,3 V, GND, BCLK broche 12 (GPIO18), LRCL broche 35 (GPIO19), DOUT broche 38 (GPIO20), SEL non branché | Capter les sons de la pièce, robot à l'arrêt | Reporté : introuvable en Suisse à prix raisonnable ; la loge est prévue dans la jambe avant, sous le nez |
| Capteurs de vide | Quatre capteurs de distance à temps de vol VL53L0X (DFRobot Gravity, [Galaxus](https://www.galaxus.ch/en/s1/product/dfrobot-gravity-vl53l0x-tof-distance-sensor-up-to-2m-development-boards-kits-24873481), lien non vérifié), deux à l'avant et deux à l'arrière dans la coque ; bus I2C partagé avec la jauge, plus un fil chacun vers le Pi (XSHUT) ; 8 vis M2 à confirmer | Voir le sol quelques centimètres au-delà des chenilles, pour détecter une marche | À acheter plus tard (non commandés). Logements dessinés, cotes de la carte supposées. **Logiciel non écrit : tant qu'il n'est pas écrit et essayé, rien n'arrête le robot au bord d'un escalier ou d'une marche** |
| Anciens capteurs de vide | Quatre TCRT5000 (portée 25 mm) | Plus utilisés | Commandés ; en réserve |
| Capteur de proximité | Ultrasons HC-SR04, à l'avant de la coque | Obstacles | Déjà là |
| Ventilateur | 5 V, 30 × 30 × 7 mm, commandé par un transistor ; deux emplacements à l'arrière de la coque | Extrait l'air chaud par l'arrière | Un commandé |
| Câblage | Fil silicone 18 AWG, bornes à levier Wago 221, connecteurs groupés au pas de 2,54 mm, gaine thermorétractable, colliers ; fil silicone souple et prise sur tout ce qui relie le capot au plancher (microrupteur STOP, lidar plus tard), avec une dizaine de centimètres de mou ; une dizaine de petits colliers pour les arches | Câblage propre dans la coque : couloir de puissance de 12,5 mm le long de la batterie côté carte moteur, couloir de signaux de 8 mm le long du flanc opposé, fils du capot vers une prise à l'avant ; trois arches à collier, une grille devant chaque ventilateur et un logement de prise imprimés avec le plancher | Commandé |
| Interrupteur général | À bascule, pour courant continu (modèle à choisir), après le fusible ; découpe d'environ 19 × 13 mm | Arrêt complet : coupe la batterie. Logé au milieu du dessous de la queue, à la place de l'ancienne patte arrière des capteurs de vide, bascule vers le bas, hors de vue ; à utiliser robot arrêté | À acheter plus tard (non commandé) |
| Panneau STOP | Panneau du toit de 98,6 × 30,3 mm, une butée de chaque côté, derrière le lidar, affleurant, imprimé avec le capot, charnière cachée ; microrupteur Goobay à long levier à galet (Galaxus 14170082), borne C sur la broche 30 (masse), borne NC sur la broche 29 (GPIO5) ; 2 vis et 2 écrous à prévoir selon ses trous | Arrêt du mouvement seulement, par le logiciel du Pi ; pilotage bloqué jusqu'au relâchement et au réarmement dans l'interface | Microrupteur commandé, dimensions à mesurer à l'arrivée ; logiciel écrit, essayé en simulation seulement, désactivé d'origine (`BUDDYGUARD_STOP_BUTTON_PIN=5`) |
| Prises de batterie | Anderson Power Pole, côté robot | Relie la batterie au robot | À acheter, selon le contenu du colis de la batterie |
| Carénage | Coque imprimée en PETG, large et basse au-dessus des chenilles, sur quatre pieds de 12 mm imprimés avec le plancher, tenus chacun par une vis M4 × 10 mm et un écrou M4 (à acheter : 4 vis, 4 écrous, 4 rondelles fines ; les entretoises M3 ne sont plus nécessaires, les entretoises M2 reçues servent à la caméra, aux lampes et à la jauge) ; batterie et cartes à l'intérieur, capot amovible par quatre vis, lidar au centre du toit, panneau STOP derrière lui ; interrupteur général sous la queue, caméra seule dans un petit logement sur le nez (sommet à 118,5 mm du sol, objectif à 100,5 mm), capteur à ultrasons juste en dessous, deux lampes infrarouges à la place des phares aux coins bas du nez, loge de microphone dans la jambe avant ; 204 × 176 × 160 mm avec lidar : élargie de 12 mm de chaque côté pour le passage des fils, elle dépasse les chenilles de 2 mm de chaque côté ; capot et plancher tiennent chacun sur un plateau de 256 × 256 mm | Habillage et support de l'électronique | Concept V1 dessiné, pas prêt à imprimer |
| Lidar et centrale inertielle | RPLIDAR C1 retenu (repli noté : Waveshare D500), MPU-6050 | Cartographie | Étape 2 ; lidar en rupture de stock, on attend son retour |

Également disponibles pour la suite : un capteur à ultrasons HC-SR04
(détection d'obstacles), un servomoteur SG90 (inclinaison de la caméra), un
module relais et un kit de capteurs (température pour la V2).

## Cotes mesurées du châssis

Relevées à la règle, robot posé sur ses chenilles.

| Cote | Valeur |
|---|---|
| Largeur hors tout | 200 mm |
| Longueur hors tout | 175 mm |
| Chenille : hauteur, largeur | 60 mm, 45 mm |
| Espace entre les chenilles | 110 mm |
| Plaque | 139 × 76 mm, épaisse de 2 mm, dessus à 52 mm du sol |
| Dépassement des chenilles devant et derrière la plaque | 19 mm de chaque côté |
| Trous de la plaque | 4 mm, entraxe de 110 mm en longueur et 55 mm en largeur |
| Point le plus haut | Le sommet des chenilles, 8 mm au-dessus de la plaque |
| Place sous les moteurs | Environ 20 mm |

## Points encore ouverts

- **Base de recharge** : dessinée en 3D. Restent le circuit de
  l'interrupteur magnétique (il doit commander un transistor ou un relais),
  le porte-fusible et un moyen d'empêcher la base de glisser.
- **Carénage** : concept V1 dessiné. Restent à mesurer l'entraxe des trous de
  la carte moteur, le dessous du châssis (position des moteurs par rapport
  aux quatre têtes de vis) et le microrupteur du panneau STOP à son
  arrivée ; tenue des pieds imprimés ni
  calculée ni essayée ; jeux serrés à reprendre ; pas de
  poignées ; revue de sécurité à refaire.
- **Capteurs de vide dessinés, ni achetés ni programmés** : le robot ne
  doit pas rouler près d'un escalier ou d'une marche tant qu'ils ne sont
  pas montés, leur logiciel écrit et essayé sur une vraie marche, ou
  qu'une autre protection n'existe pas. La V1 se pilote à la main, sur un
  seul étage.
- **Deux niveaux d'arrêt** : le panneau STOP du dessus n'arrête que le
  mouvement, par le logiciel (il ne coupe rien si le Pi est figé) ;
  l'interrupteur sous la queue coupe tout, robot à l'arrêt. Ni l'un ni
  l'autre n'est essayé.
- **Logiciel encore à écrire** : détection du soulèvement (les chenilles
  continuent de tourner si on soulève le robot piloté), arrêt sur blocage,
  plafond de vitesse.
- **Lampes infrarouges** : alimentées à part en 3,3 V, sans commande par le
  logiciel en V1 (elles s'allument seules dans le noir) ; aucun transistor
  adapté trouvé ; échauffement et exposition des yeux non évalués.
- **Alimentation d'essai** : un chargeur USB-C de 96 W n'a pas démarré le
  Pi (particularité connue du Pi 4 avec les câbles à puce).
- **Capteurs d'ambiance** (température, humidité) : prévus plus tard, dans
  une cage sous la plaque ; logiciel à écrire.
- **Filament** : du PETG ordinaire est commandé avec l'imprimante. Une
  version en PETG ignifugé (V-0) reste à envisager pour la coque définitive.
- **Liste de courses complète**, avec les pièces du carénage, de la recharge
  et l'imprimante : voir la section « Matériel » du guide (`docs/guide.html`).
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
varier légèrement d'une carte à l'autre.

La carte moteur est une DFRobot DRI0002. Elle n'a pas de bornes `IN1` à
`IN4` : chaque moteur a une borne de sens (`M`) et une borne de vitesse (`E`).
Le service installé est réglé pour elle (`BUDDYGUARD_MOTOR_BOARD=dir_pwm`).

Alimentation :

| De | Vers |
|---|---|
| Plus de la batterie | Porte-fusible 5 A, puis borne `VS` de la carte moteur **et** entrée + du convertisseur |
| Moins de la batterie | Borne `GND` de la carte moteur **et** entrée − du convertisseur |
| Sortie USB du convertisseur | Prise USB-C du Pi |
| Borne `VD` de la carte moteur | Alimentation de la logique, 6,5 à 12 V (voir les points d'attention) |

Jauge de batterie (module INA219) :

| Borne du module | Reliée à |
|---|---|
| `IN+` | Plus de la batterie, après le fusible |
| `IN−` | Tout le reste : carte moteur, convertisseur, sortie du module de charge |
| `VCC` | 3,3 V du Pi (broche 1), jamais le 5 V |
| `GND` | GND du Pi (broche 9) |
| `SDA`, `SCL` | Broches 3 et 5 du Pi |

Le schéma de numérotation des broches est dans `docs/images/broches-pi.png`.

Commande :

| Carte moteur | Relié à |
|---|---|
| `M1` (sens, moteur gauche) | GPIO 17 (broche 11) |
| `E1` (vitesse, moteur gauche) | GPIO 27 (broche 13) |
| `M2` (sens, moteur droit) | GPIO 22 (broche 15) |
| `E2` (vitesse, moteur droit) | GPIO 23 (broche 16) |
| Borne `GND` | GND du Pi (broche 6), en plus du moins de la batterie |
| Bornier de gauche | Moteur gauche |
| Bornier de droite | Moteur droit |

Points d'attention :

- **Retirer les cavaliers posés sur `E1`, `M1`, `E2` et `M2`** et brancher
  les fils du Pi sur la rangée marquée `E` et `M`, jamais sur la rangée
  marquée `5V` : le Pi ne supporte que 3,3 V sur ses broches.
- **Cavalier `VD=VS`** : en place, il alimente la logique de la carte depuis
  l'alimentation des moteurs. Le fabricant ne l'autorise que jusqu'à 12 V.
  Au-delà (adaptateur de 17,85 V, batterie en charge à 14,4 V), le retirer
  et alimenter `VD` à part, entre 6,5 et 12 V. La solution à bord du robot
  reste à choisir.
- Le fusible se place au plus près de la batterie, sur le fil du plus.
- Régler et mesurer la sortie du convertisseur (5,0 à 5,2 V) avant d'y
  brancher le Pi.
- La masse (`GND`) doit être commune entre le Pi, la carte moteur et la batterie.
- Ne pas souder sur les fils de la batterie ni l'ouvrir : on s'y connecte par sa prise Power Pole.
- Premier essai robot surélevé, chenilles dans le vide.
- Si un côté tourne à l'envers, inverser ses deux fils sur le bornier (ou
  échanger les deux numéros de broche dans la configuration).
- La caméra se branche sur le port CSI du Pi avec sa nappe, Pi éteint.

## Principes de câblage

- Deux familles de fils sur deux chemins séparés : la puissance au fond du
  bac le long d'un flanc, les signaux en hauteur le long de l'autre.
- Un seul point de distribution du plus et de la masse, juste après la
  jauge : batterie, fusible, jauge, distribution, modules.
- Des nappes à connecteur groupé plutôt que des fils volants.
- Une prise sur tout ce qui se démonte : batterie, moteurs.
- Câblage en vrac sur la table pour valider, puis câblage propre une seule
  fois, dans la coque définitive.

## Outils

Tournevis, fer à souder pour les raccords de puissance, multimètre pour
vérifier chaque tension et chaque polarité avant de brancher.
