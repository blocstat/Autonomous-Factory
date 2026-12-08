# PT100 + MAX31865 : tests de banc du 7 décembre 2026 (T0 à T5)

**Résumé.** Avec les seuils fixés avant la mesure (`docs/PHASE1_TEMPERATURE_PLAN.md`, section 5) :
**T0 réussi, T1 réussi, T5 réussi, T2 réussi sur r5, seul bain conforme au plan (glace pilée tassée)** (+0,871 °C, seuil ±1,0 °C).
T3 fait (descriptif, sans seuil). **T4 réussi** (fil retiré : 21 lectures sur 21 en faute ; fil remis : 0 faute). Aucun test ne touche une machine ; rien ici ne parle de détection de panne.

Les chiffres viennent des sorties console de `capture_adxl355.py` et `rtd_report.py`, lancés sur le Mac de Rami le 7 déc. (heure de Toronto). Rien n'est simulé. Les notes sur le bain de glace sont celles de Rami (message du 7 déc., 22 h 56).

## Mise en route et incident

- Les captures `rtd-t0` du 5 déc. à 12 h 57 et 13 h 07 (r3) et du 7 déc. à 11 h 01 (r4) affichaient `AF,rtd_id,config=0x00,expected=0x10,...,result=FAIL` (pas de réponse du MAX31865). Rami a mesuré Vin–GND = 2,05 V, puis 3,3 V après correction. Ensuite, la capture de 11 h 20 (`rtd-t0` r5) affiche `config=0x10 ... result=PASS`.
- La capture de 10 min en salle a échoué deux fois l'après-midi, avant toute mesure utile :
  - 1ʳᵉ tentative : processus arrêté à la fin de la session Claude sur le Mac, aucun fichier.
  - 2ᵉ tentative (vers 14 h 52) : aucune ligne `AF,id` / `AF,rtd_id` / `AF,stream` avant « Streaming », progression très lente (90 s de données en environ 80 min), erreurs CRC de 1 à 16. Une relance à 17 h 19 a montré les mêmes symptômes ; arrêtée à 15 s. Aucun fichier.
  - Le reset logiciel du script (RTS) n'a pas suffi. Après un **reset à la main par Rami**, la capture de 21 h 15 démarre proprement, avec 0 erreur CRC. Cause non identifiée.

## T0 : identification — RÉUSSI

Chaque capture depuis le reset de 21 h 15 affiche `AF,rtd_id,config=0x10,expected=0x10,r_ref_ohm=430.0,wires=3,filter_hz=60,mode=one_shot_1hz,result=PASS`, et `rtd_report.py` confirme `T0 register read-back: PASS`.

## T1 : pièce, 10 min — RÉUSSI

Fichier `20261207-2115_adxl355_rtd-room_desk-flat_r1.csv`, sonde à l'air libre sur le bureau.

| Mesure | Valeur |
| --- | --- |
| Lectures | 601 en 600 s, 0 en faute, 0 erreur SPI MAX31865 |
| Toute la capture | moyenne 18,605 °C, min 18,536, max 18,738 |
| 60 dernières s | moyenne 18,563 °C, écart-type **0,0170 °C** (seuil < 0,05) |
| Calcul firmware vs ordinateur | écart ≤ 0,0004 °C |

Valeur notée, sans seuil absolu (pas de thermomètre de référence). Le capteur interne de l'ADXL355, non calibré et placé ailleurs, indiquait 21,5 °C ; cet écart ne prouve rien.

## T5 : vibration intacte avec la température qui tourne — RÉUSSI

Même capture de 10 min que T1 (le plan prévoit qu'elle serve aux deux). Seuils de la section 5 du plan :

| Critère | Seuil | Mesure |
| --- | --- | --- |
| Pertes (trous dans l'index) | 0 | 0 |
| Trames corrompues (CRC) | 0 | 0 |
| Débordements FIFO / mots perdus | 0 | 0 / 0 |
| Erreurs SPI (ADXL355) | 0 | 0 |
| ODR | 4 005–4 015 Hz | 4 009,0 Hz (2 410 336 jeux sur 601,23 s) |
| Bruit x / y | 12–13 µg/√Hz ±20 % | 12,5 / 12,2 µg/√Hz |
| Bruit z | 16–17 µg/√Hz ±20 % | 16,4 µg/√Hz |

Le script de capture donne aussi `OVERALL: PASS` (gravité au repos 0,9960 g).

## T2 : eau glacée — RÉUSSI sur r5, seul bain conforme au plan (glace pilée tassée)

Score de `rtd_report.py --test ice` : moyenne des 120 dernières secondes d'une capture de 300 s, seuil −1,0 à +1,0 °C, aucune faute. La sonde est restée dans le verre de r2 à r5.

| Capture | Heure | Bain (notes de Rami) | Moyenne 120 s | Écart-type | Résultat |
| --- | --- | --- | --- | --- | --- |
| r1 | 22 h 03 | lancée avant que la sonde soit en place | +3,806 °C | 0,6852 | non valide (sonde en train de refroidir) |
| r2 | 22 h 08 | 3 glaçons dans l'eau | +2,639 °C | 0,0360 | ÉCHEC |
| r3 | 22 h 20 | plus de glaçons, plus petits | +1,244 °C | 0,0324 | ÉCHEC |
| r4 | 22 h 32 | tous les glaçons écrasés | +1,038 °C | 0,0219 | ÉCHEC (de 0,038 °C) |
| r5 | 22 h 44 | glace pilée tassée autour de la sonde | **+0,871 °C** | 0,0173 | **RÉUSSI** |

Dans toutes les captures : 0 lecture en faute, 0 erreur SPI MAX31865, 0 erreur CRC.

**Déviation (à lire avec le résultat).** r4 avait été convenue d'avance comme la dernière capture T2, et elle a été notée ÉCHEC (+1,038 °C). r5 est une capture supplémentaire, demandée ensuite par Rami. Les notes de Rami sur la préparation de chaque bain n'ont été données qu'une fois toutes les captures terminées. r5 a été retenue comme la capture qui compte après que sa lecture a été vue, au motif que c'est la seule dont le bain suit l'étape 1 du plan (verre rempli de glace pilée, un peu d'eau). r2 à r4 ne testent donc pas la sonde contre un bain à 0 °C. Par ailleurs, l'attente de 3 min prévue par le plan avant l'enregistrement était trop courte : un prochain test à la glace devrait fixer d'avance une attente plus longue (par exemple 15 min dans de la glace pilée tassée et remuée).

**Lecture [Interprétation, pas une mesure] :**
- Chaque pas vers un vrai bain de point de glace (plus de surface de glace, moins d'eau libre, glace au contact de la gaine) a fait baisser la lecture. L'essentiel de l'écart de r2 venait donc du bain, pas de la sonde ni du câblage.
- r5 commence à 1,025 °C (fin de r4) et finit entre 0,857 et 0,891 °C (un pas d'ADC, ≈ 0,034 °C), encore en légère baisse. +0,871 °C est donc une **borne haute** du décalage de la sonde, pas une valeur précise.
- De r3 à r5, la sonde trempait aussi depuis plus longtemps : « meilleur bain » et « plus de temps » sont confondus.
- Rien ne fixe le bain à 0,0 °C (pas de thermomètre de référence). La correction **−0,871 °C** est notée pour cette sonde, **non appliquée** dans le firmware ni dans le code Python. Ce n'est pas une calibration.

## T3 : eau tiède — descriptif, sans seuil

Fichier `20261207-2300_adxl355_rtd-warm_desk-flat_r1.csv`, capture de 180 s lancée à 23 h 00 au « go » de Rami ; sonde passée dans l'eau du robinet tiède environ 40 s plus tard.

| Mesure | Valeur |
| --- | --- |
| Lectures | 181 en 180 s, 0 en faute, 0 erreur SPI MAX31865 |
| Toute la capture | moyenne 33,712 °C, min 1,059, max 46,913 |
| Sortie de `rtd_report.py --test warm` | `T3 warm: 1.09 -> 46.10 degC, 63 % reached 16 s after the change began (at 37 s)` |

Lectures (n = numéro de lecture, une par seconde) autour du saut : 37 : 1,294 · 40 : 1,361 · 42 : 1,395 · 43 : 1,630 · 44 : 4,722 · 45 : 8,591 · 46 : 12,464 · 48 : 19,380 · 50 : 24,956 · 52 : 29,424 · 53 : 31,288 · 55 : 34,610 · 60 : 40,212 · 70 : 45,177 · 80 : 46,539 · 95 : 46,879 (max 46,913) · 180 : 45,994.

**Lecture [Interprétation, pas une mesure] :**
- Le script compte les 16 s à partir de 37 s, où la lecture commence à monter lentement (1,29 → 1,40 °C) : sonde sortie de la glace, à l'air. Le saut franc commence à la lecture 43–44. Le seuil de 63 % (≈ 29,4 °C) est atteint entre les lectures 52 et 53, soit **environ 9–10 s après l'entrée dans l'eau**. Avec une lecture par seconde, la résolution est d'environ 1 s.
- Après le maximum (46,9 °C vers 95 s), la lecture redescend lentement jusqu'à 46,0 °C à 180 s : la sonde est restée dans l'eau, qui refroidissait. La redescente à l'air prévue par le plan n'est pas dans cette capture.
- Le bruit vibratoire reste dans les seuils (`OVERALL: PASS`, 0 erreur CRC, ODR 4 009,2 Hz).

**Déviation.** La sonde est partie du bain de glace et non de l'air de la pièce, pour donner un saut plus net. Test descriptif seulement, sans critère de réussite.

## T4 : faute — RÉUSSI

Le 3ᵉ fil de la sonde n'a été retiré puis remis qu'avec **l'USB débranché** ; l'USB a été rebranché avant chaque capture. Personne n'a touché au bornier sous tension.

**A. Fil retiré** (`20261207-2307_adxl355_rtd-wire-out_desk-flat_r1.csv`, 20 s, `rtd_report.py --test fault`) :

| Mesure | Valeur |
| --- | --- |
| Lectures | 21 en 20 s, **21 en faute**, 0 erreur SPI MAX31865 |
| Code de faute | `fault=0x80`, `fault_bit=1` sur les 21 lectures |
| Température | `temp_c=nan` sur les 21 lectures |
| Brut | `code=32767` (pleine échelle), `ohms=429.987` sur les 21 lectures |
| Verdict du script | `PASS every reading faulted 21 of 21; fault codes 0x80`, `PASS temperature is NaN on every fault`, `RESULT: PASS` |

**B. Fil remis** (`20261207-2309_adxl355_rtd-wire-back_desk-flat_r1.csv`, 20 s, `rtd_report.py` sans `--test`) :

| Mesure | Valeur |
| --- | --- |
| Lectures | 21 en 20 s, **0 en faute** (`fault=0x00` partout), 0 erreur SPI MAX31865 |
| Température | moyenne 19,425 °C, min 19,076, max 19,785 |

Dans les deux captures : T0 relu (`config=0x10`), flux vibratoire `OVERALL: PASS`, 0 erreur CRC, ODR 4 009,3 et 4 009,4 Hz.

**Lecture [Interprétation, pas une mesure] :**
- Fil retiré : l'ADC à pleine échelle (résistance lue = Rref, 430 Ω) correspond à un circuit de sonde ouvert. Le bit 0x80 est, d'après la fiche technique du MAX31865, le seuil haut RTD : le drapeau attendu pour une sonde ouverte.
- Fil remis : la lecture monte régulièrement de 19,08 à 19,79 °C en 20 s ; elle n'était pas stabilisée (sonde sortie de l'eau tiède de T3 puis manipulée). Elle est proche de la pièce (T1 : 18,6 °C), ce qui suffit pour ce test.

## Fichiers

Dans `data/measured/adxl355/raw/` sur le Mac (non ajoutés au dépôt avec ce document : 30–60 Mo chacun) :

- `20261207-2115_adxl355_rtd-room_desk-flat_r1.csv` (T0, T1, T5)
- `20261207-2203_adxl355_rtd-ice_desk-flat_r1.csv` (non valide)
- `20261207-2208_adxl355_rtd-ice_desk-flat_r2.csv`, `…2220…_r3.csv`, `…2232…_r4.csv`, `…2244…_r5.csv` (T2)
- `20261207-2300_adxl355_rtd-warm_desk-flat_r1.csv` (T3)
- `20261207-2307_adxl355_rtd-wire-out_desk-flat_r1.csv`, `20261207-2309_adxl355_rtd-wire-back_desk-flat_r1.csv` (T4)

Graphiques correspondants (`*_noise.png`, `*_rtd.png`) dans `data/measured/adxl355/out/`.

## Reste à faire

- T0–T5 sont faits. Après accord de Rami : mettre à jour `DECISIONS.md` (« PT100 reportée » → « PT100 ajoutée au banc »), comme prévu dans le plan, section 7.
