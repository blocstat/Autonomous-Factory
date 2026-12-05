# Température PT100 + MAX31865 : plan de première mise en route

**Statut :** plan rédigé le 3 décembre 2026, avant tout câblage et toute mesure. **Approuvé par Rami le 3 déc. 2026 à 12 h 39 (Toronto), option bus SPI séparé** (décision D3). Firmware écrit et compilé dans le cloud, **pas encore testé sur la carte** : aucun résultat de T0 à T5 n'existe encore.

**Pourquoi maintenant.** Entretien Meunier (3 déc.) : les PME repèrent déjà les problèmes par une hausse de température, un bruit anormal et les inspections pendant les arrêts. La revue d'ingénierie (18 nov.) avait reporté la PT100 (« seulement quand un test en a besoin »). Ce plan propose de lever ce report pour une étape de banc, sans toucher au flux vibratoire validé.

**Ce que ce n'est pas.** Ce n'est pas une détection de défaut par la température, ni de la maintenance prédictive. L'étape prouve seulement que la chaîne de mesure lit une température juste, à côté du flux vibratoire, sans le perturber.

Légende : **[Fait]** établi (dépôt, mesures passées, guide Adafruit) ; **[Fiche]** fiche technique MAX31865, à vérifier sur la fiche avant d'écrire le code ; **[Hyp.]** hypothèse ; **[Reco]** recommandation.

---

## 1. Ce qui est déjà en place

- **[Fait]** Carte Adafruit 3328 (MAX31865, version PT100) + sonde PT100 uxcell à 3 fils, dans la liste de pièces. Rami les a reçues.
- **[Fait]** Le guide Adafruit : résistance de référence 430 Ω 0,1 %, marquée **4300** (la version PT1000 est marquée 4301). Entrée Vin 3–5 V avec régulateur. Par défaut la carte est câblée en 4 fils ; le 3 fils demande de **souder un pont et de couper une piste**.
- **[Fait]** Le firmware actuel lit l'ADXL355 sur le bus SPI2 (GPIO 10 CS, 11 MOSI, 12 SCLK, 13 MISO) à 8 MHz, toutes les 1 ms, et envoie une ligne texte `AF,status` par seconde. L'intégrité est validée : 65 min, 0 perte, ODR 4 009,5 Hz.
- **[Fait]** La ligne `AF,status` contient déjà `temp_c` : c'est la température de la puce ADXL355. Elle n'est pas étalonnée et ne représente pas la température d'une machine.

## 2. Décision d'architecture : un bus SPI séparé [Reco]

| Option | Pour | Contre |
|---|---|---|
| **A. Bus séparé (SPI3), 4 fils de plus** (recommandé) | Le bus de l'ADXL355 reste exactement tel que validé : même câble, même horloge 8 MHz, aucun fil ajouté. Le MAX31865 peut tourner en mode SPI 1 sans gêner le mode 0 de l'ADXL355. | 4 broches de plus (il en reste beaucoup). |
| B. Partager le bus de l'ADXL355 (CS séparé) | 1 seul fil de plus (CS). | Le guide Adafruit ne dit pas si la sortie SDO de la carte se met en haute impédance quand CS est haut. Si elle ne le fait pas, elle se bat avec le MISO de l'ADXL355. Ajoute des dérivations sur un bus déjà long (ruban de 30–40 cm sur le ventilateur). |

Pourquoi A : la seule chose qui compte pour la vibration, c'est de ne pas toucher à ce qui est validé. Le coût de A est de 4 fils.

**Lecture sans bloquer le flux vibratoire [Reco].** La FIFO de l'ADXL355 ne tient que 8 ms. Une conversion « one-shot » du MAX31865 prend environ 52 ms en filtre 60 Hz **[Fiche]**. On ne l'attend donc jamais. La même tâche qui lit la FIFO avance un petit automate, une fois par seconde :
1. allumer la polarisation (Vbias) ;
2. 10 ms plus tard, lancer une conversion one-shot ;
3. 65 ms plus tard, lire le registre RTD et le registre de fautes, éteindre la polarisation.

Chaque pas est une transaction SPI de quelques octets à 1 MHz (quelques dizaines de µs).

Pourquoi one-shot plutôt que conversion continue : en continu, le courant de mesure (~4 mA, estimation à partir de ~2 V sur 430 + 100 Ω) chauffe la sonde en permanence (~1,4 mW). En one-shot à 1 Hz, la polarisation n'est allumée qu'environ 7 % du temps. C'est 20 lignes de code de plus, testables sur l'ordinateur.

**Réglages MAX31865 [Fiche] :** mode SPI 1 ; horloge 1 MHz (le max est 5 MHz) ; bit 3 fils = 1 ; filtre **60 Hz** (Québec) ; détection de fautes activée. Conversion : R = code/32768 × 430 Ω, puis Callendar-Van Dusen (IEC 60751) pour obtenir la température.

## 3. Câblage

**Sécurité :** alimentation USB seulement, câble USB débranché pendant le câblage, **3V3 et jamais 5 V**. La sonde est passive ; rien ne touche au secteur. Le bloc Mean Well 24 V reste dans sa boîte.

**3a. La sonde (avant de souder, au multimètre, sonde débranchée) :**
- Trouver la paire de fils reliés directement (quelques ohms au plus ; souvent les deux de même couleur).
- Entre un fil de la paire et le 3ᵉ fil : la PT100 elle-même. Valeur attendue de la norme (pas une mesure) : environ 107,8 Ω à 20 °C, 109,7 Ω à 25 °C.
- Lire le marquage de la résistance de référence : **4300** attendu (430 Ω, version PT100).
- **Noter les trois valeurs lues**, avec la température de la pièce.

**3b. La carte en 3 fils** : suivre la section « 3-wire » du guide Adafruit (souder le pont « 2/3 Wire », couper la fine piste du pont à 2 voies au-dessus de Rref, souder le côté « 3 »). Le guide décrit ce geste de deux façons un peu différentes : **envoyer une photo de la carte avant de couper**, je la vérifierai. Paire de fils → bornes **F+** et **RTD+** ; 3ᵉ fil → **F−/RTD−**.

**3c. Vers l'ESP32-S3** (bus SPI3 par la matrice GPIO ; [Hyp.] broches libres sur J1, vérifier la sérigraphie de ce clone avant de brancher) :

| Carte MAX31865 | ESP32-S3 | Broche J1 |
|---|---|---|
| Vin | 3V3 | 2 (l'ADXL355 utilise la 1) |
| GND | GND | J3 broche 1, marquée G (l'ADXL355 utilise J1 22) |
| CLK | GPIO 5 | 5 |
| SDI | GPIO 6 | 6 |
| SDO | GPIO 7 | 7 |
| CS | GPIO 15 | 8 (pas GPIO 4 : réservé au fil DRDY optionnel de l'ADXL355) |
| RDY | non branché | — |

Fils courts (moins de 15 cm). Avec Vin = 3,3 V, toute la logique est en 3,3 V.

**Matériel requis :** fer à souder (les broches et le pont 3 fils doivent être soudés), multimètre, glace, eau tiède, un verre. **[Hyp.] Aucun achat** si Rami a déjà un fer à souder.

## 4. Flux de données (USB série)

- **Aucun changement au format binaire** des trames vibratoires (version 1 inchangée).
- Une nouvelle ligne texte par seconde, à côté de `AF,status` :
  `AF,rtd,uptime_us=…,n=…,code=…,ohms=…,temp_c=…,fault=0x00,fault_bit=0,spi_errors=0`
  Au démarrage, une ligne `AF,rtd_id,config=0x10,expected=0x10,…,result=PASS` donne le résultat de T0. Sans MAX31865 branché, elle dit `FAIL` et le flux vibratoire part quand même, comme avant.
  Environ 60 octets/s, à comparer aux ~92 ko/s du lien et aux ~40 ko/s du flux.
- En cas de faute (fil coupé, court-circuit), `temp_c=nan` et `fault` non nul. On n'invente jamais une valeur.
- Côté Python : le lecteur garde les lignes `AF,rtd` dans la capture ; le script de capture ne les affiche plus à l'écran ; un petit analyseur sort la série de température d'une capture.
- Tests sur l'ordinateur (sans carte) : conversion code → ohms → °C sur des valeurs connues de la norme (100,00 Ω → 0 °C ; 138,51 Ω → 100 °C) ; automate one-shot (ordre et délais des pas) ; décodage des fautes ; analyse des lignes `AF,rtd`.

## 5. Tests de banc (aucune machine)

Les seuils ci-dessous sont **proposés avant toute mesure**. Rami peut les changer avant la première lecture, pas après.

| # | Test | Comment | Réussite |
|---|---|---|---|
| T0 | Identification | Au démarrage, le firmware relit le registre de configuration | Valeur relue = valeur écrite ; `fault=0x00` |
| T1 | Pièce, 10 min | Sonde à l'air libre, sur la table, loin de l'ordinateur | Aucune faute ; écart-type sur 60 s < 0,05 °C ; valeur notée (pas de seuil absolu, faute de référence) |
| T2 | **Eau glacée** | Verre rempli de glace pilée + un peu d'eau, remuer, sonde au centre, attendre 3 min, enregistrer 2 min. Seule la gaine métallique dans l'eau, jamais la jonction gaine/câble. | Moyenne entre **−1,0 et +1,0 °C** ; l'écart mesuré devient la correction de décalage notée pour cette sonde |
| T3 | Eau tiède | Eau du robinet tiède (pas plus chaude que la main ne le supporte confortablement ; **pas d'eau bouillante**) | La lecture monte, se stabilise, puis redescend à l'air. On note le temps pour atteindre 63 % du saut. Pas de seuil. |
| T4 | Faute | USB débranché, retirer le 3ᵉ fil de sa borne, rebrancher l'USB, capturer 20 s. Puis USB débranché, remettre le fil, rebrancher, capturer 20 s. On ne touche jamais au bornier sous tension. | Sans le fil : chaque lecture a `fault` non nul et `temp_c=nan`. Avec le fil : aucune faute. |
| T5 | **Vibration intacte** | Capture de 10 min ADXL355 avec la lecture de température qui tourne, capteur à plat sur le bureau | 0 perte, 0 trame corrompue, 0 débordement FIFO, 0 erreur SPI ; ODR entre 4 005 et 4 015 Hz ; bruit x/y/z dans ±20 % des valeurs du 23 nov. (12–13 µg/√Hz x/y, 16–17 z) |

D'où vient ±1,0 °C pour T2 : classe de la sonde uxcell inconnue (la classe B tolère ±0,3 °C à 0 °C), Rref 0,1 % (environ ±0,26 °C), plus l'erreur du MAX31865 et le déséquilibre des fils en 3 fils. C'est une estimation, pas une mesure.

**Commandes** (depuis la racine du dépôt ; le port et les options sont ceux des sessions précédentes) :
```
# Firmware
cd firmware && rm -f sdkconfig && idf.py set-target esp32s3 && idf.py build
idf.py -p /dev/cu.usbserial-0001 -b 115200 flash
cd ..

# Tests sur l'ordinateur (sans carte)
c++ -std=c++17 -Wall -Wextra -I firmware/main firmware/test/host/test_max31865.cpp -o /tmp/test_max31865 && /tmp/test_max31865
cd python && python -m pytest -q && cd ..

# T0 + T1 (pièce, 10 min)
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --seconds 600 --condition rtd-room --mount desk-flat --repeat 1
python python/scripts/rtd_report.py data/measured/adxl355/raw/<fichier>.csv --test room

# T2 (eau glacée : 3 min d'attente, puis 2 min d'enregistrement au moins)
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --seconds 300 --condition rtd-ice --mount desk-flat --repeat 1
python python/scripts/rtd_report.py data/measured/adxl355/raw/<fichier>.csv --test ice

# T3 (eau tiède : démarrer la capture, sonde à l'air 20 s, puis dans l'eau)
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --seconds 180 --condition rtd-warm --mount desk-flat --repeat 1
python python/scripts/rtd_report.py data/measured/adxl355/raw/<fichier>.csv --test warm

# T4 (faute) : USB débranché, retirer le 3e fil, rebrancher l'USB, capturer 20 s
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --seconds 20 --condition rtd-wire-out --mount desk-flat --repeat 1
python python/scripts/rtd_report.py data/measured/adxl355/raw/<fichier>.csv --test fault
# puis USB débranché, remettre le fil, rebrancher l'USB, capturer 20 s : 0 faute attendue
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --seconds 20 --condition rtd-wire-back --mount desk-flat --repeat 1
python python/scripts/rtd_report.py data/measured/adxl355/raw/<fichier>.csv

# T5 : la capture T1 de 10 min sert aussi pour la vibration ; le script de capture
# affiche déjà les vérifications d'intégrité et de bruit à la fin.
```

## 6. Et la visite 2 du ventilateur d'extraction ?

**Décision de Rami (4 déc. 2026) : la PT100 accompagne la visite 2, en lecture descriptive seulement, si les tests de banc réussissent.** Cette décision remplace la recommandation du 3 déc. (« visite 2 en vibration seulement »).
- **Condition :** T0 à T5 réussis, surtout T5 (vibration intacte avec la température qui tourne). Si T5 échoue, la visite 2 se fait en vibration seulement, avec le firmware de la visite 1.
- **Placement :** sonde collée au ruban sur la plaque d'acier, à quelques cm de l'aimant. Jamais sur le moteur ni sur la grille, ni près de l'ouverture de la grille. Câble de sonde attaché comme le ruban, loin des pales.
- **Ce que la lecture dit :** la température de la plaque, surtout celle de la pièce. C'est du contexte, sans règle de verdict. Elle ne change pas la règle de comparaison vibratoire de la visite 2.
- Le moteur reste hors de portée (règle du site), donc ce n'est pas une mesure de la température du moteur.

La température prend son sens sur un moteur dont le carter est accessible sans danger, par exemple sur un banc d'essai chez LM 1947 ou Meunier. C'est là qu'elle complète la vibration, et c'est ce que l'entretien Meunier suggère de vérifier.

## 7. Temps et étapes

| Étape | Qui | Temps |
|---|---|---|
| Firmware (automate one-shot, bus SPI3, ligne `AF,rtd`) + tests sur l'ordinateur + lecteur Python | Claude | une PR |
| Multimètre, soudure des broches et du pont 3 fils (photo avant la coupe) | Rami | ~45 min |
| Câblage, flash, T0–T4 | Rami | ~45 min |
| T5 (10 min de capture + analyse) | Rami | ~20 min |

Total pour Rami : environ 2 h, dans une semaine de 14 h.

Après validation : mettre à jour `DECISIONS.md` (« PT100 reportée » → « PT100 ajoutée au banc ») et le guide de mise en route.

**Sources :** [guide Adafruit MAX31865](https://learn.adafruit.com/adafruit-max31865-rtd-pt100-amplifier), fiche technique MAX31865 (Analog Devices / Maxim) à relire pour les points marqués [Fiche].
