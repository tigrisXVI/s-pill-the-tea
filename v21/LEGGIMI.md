# S-pill the tea v2.1 – tutti i pezzi stampabili

Modello completo (22 pezzi) ricostruito dal documento "S-pill the tea v2.0 – progetto stampabile".
Ogni pezzo è 2,5D: si stampa senza supporti, già orientato, mesh chiusa e senza punti doppi.
I controlli automatici sono 84 su 84 verdi (`stl/controlli.json`).

## Cartelle

| Cartella | Cosa c'è |
| --- | --- |
| `stl/` | gli STL pronti per lo slicer, già girati sul piatto |
| `cad/spill_v21.py` | il modello parametrico: tutte le misure sono costanti in cima al file |
| `cad/controlli_v21.py` | i controlli: `python3 controlli_v21.py ../stl` rigenera e verifica tutto |
| `cad/sim_pillole_v21.py` | simulazione fisica delle pillole (Bullet) |
| `cad/simulazioni_v21.py` | croce, motore, tolleranze, pesata, stabilità, cella, temperatura, un anno di uso |
| `sim/` | risultati delle simulazioni |
| `img/` | immagini, grafici e il visore 3D (`visore.html`) |
| `firmware/prova_v21/` | firmware di prova per Arduino Uno (solo banco) |
| `firmware/spill_v21/` | **il firmware vero per ESP32-S3**, collegato a Blistra |
| `firmware/test/` | simulatore del firmware sul computer e finto Arduino per il controllo di compilazione |

Per rigenerare: `pip install manifold3d trimesh shapely numpy pybullet`.

## Ordine di stampa

1. **T0** – `00_prova_giochi_T0` (30 min). Prova viti, dado, doppia D (5,05 / 5,15 / 5,25), perno nella fessura, foro a goccia.
2. **T1** – modulo ruota sinistro: `02a`, `06a`, `18a`, `19a`, `04a`, `07a`.
3. **T2** – pesata: `01`, `15`, `16`, `14`, `24`, `17`.
4. **T3** – lato destro (`02b`, `06b`, `18b`, `19b`, `04b`, `07b`) e chiusure (`11`, `12`, `13`, `23`).

PLA per tutto; PETG per croci, manovelle e, se c'è, ruote e vaschetta. I pezzi destri sono specchiati: usa i loro STL.

## Da comprare o recuperare

- Viti M3: circa 25 × 10 mm, 10 × 16 mm, 30 dadi M3; 4 viti M2 (servo e leva).
- Barrette DVD Ø3: 2 da 28 mm (assi delle ruote), 1 da 13 mm (perno della vaschetta), 9 pezzi da 12 mm (zavorra, circa 6 g).
- 2 spezzoni di filamento da 1,75 mm lunghi 4 mm per ogni croce (perni croce-ruota), o 3 per lato.
- 2 calamite piccole Ø6 × 2 per ogni coperchio (una nel coperchio, una nella fiancata).
- Piastra d'acciaio 104 × 76 × 6 (quella che hai), 4 piedini in gomma Ø10.
- Elettronica: 2 × 28BYJ-48 + ULN2003, ESP32-S3, cella 100 g + HX711, servo SG90, OLED 0,96", pulsante Ø16, 2 microinterruttori, condensatore 470–1000 µF, 2 moduli TCRT5000 (sensore della manovella), 1 sensore di Hall A3144 o modulo KY-003 + 1 calamita Ø6 × 2 nel bicchierino. Consigliati: orologio DS3231 (circa 3 €), DFPlayer Mini + altoparlante Ø20 + microSD (voce), 1 sensore IR TCRT5000 in più sul fondo del bicchierino (vede se è rimasto pieno).

## Montaggio

1. **Piede:** piastra d'acciaio nella tasca da sotto (nastro biadesivo), piedini in gomma.
2. **Pesata:** blocchetto 15 sul piede (2 viti M3 × 16 da sotto), cella sul blocchetto, forcella 16 sull'estremo libero della cella.
3. **Vaschetta:** zavorra nella tasca della coda, poi barretta da 13 mm attraverso orecchie e forcella. A riposo la coda appoggia sul fermo della forcella.
4. **Modulo sinistro:** barretta da 28 mm a pressione nella torretta della piastra 02a; motore sinistro sulla faccia interna (2 M3 × 10 con dado); microinterruttore incollato nella tasca; manovella 19a sull'albero; ripassa con la punta da 3,2 i fori di croce e ruota; croce + ruota (perni di filamento) sulla barretta; fiancata 04a avvitata dalla faccia interna della piastra (6 viti nei dadi delle colonnine).
5. **Modulo destro:** come il sinistro, più il servo nell'intaglio della piastra 02b (2 viti M2) con la leva 24 avvitata sulla squadretta.
6. **Unione:** i due moduli si avvicinano di lato sul piede; il corpo di ogni motore entra nel foro della piastra opposta. Viti dal basso nei blocchi delle fiancate (4 M3 × 16).
7. **Elettronica** nel vano dietro, con fascette sul pannello dietro 12. Condensatore vicino ai driver.
8. **Pannelli e tetto:** pannello davanti 11 (OLED, LED), pannello dietro 12, tetto 13 con il pulsante e il cappuccio 23.
9. **Coperchi** 07 con vite M3 × 12 e rondella nel foro in alto dietro, calamite in basso davanti.

## Tarature (dal documento, capitolo 13)

- Doppia D e foro autofilettante dal pezzo T0; se cambiano, aggiorna `SHAFT_D`, `SHAFT_FLAT`, `M3_TAP` e rigenera.
- Mezzi passi per giro: comando `k` del firmware.
- Fermi della cella: quello basso deve toccare con circa 130 g (strisce di nastro da 0,1 mm se serve); quello alto: avvita finché tocca, poi mezzo giro indietro.
- Servo: `SERVO_RIPOSO` con la leva 3,5 mm sotto la coda; `SERVO_VERSA` = riposo + 30°.

## Regole di carico (dalle simulazioni)

- Al massimo una compressa grande (tipo Augmentin) per scomparto: due non ci stanno e si incastrano.
- Se la dose ha compresse grandi e una compressina leggera, la compressina va nell'altra ruota: altrimenti la bilancia non si accorge se manca.

## Limiti

La simulazione usa forme semplificate e attrito costante: dice quali scelte sono sbagliate, non sostituisce la prova con pillole vere. Il firmware di prova non è stato compilato qui. Misure della cella, del pulsante e del microinterruttore da controllare sui pezzi arrivati.

Non è un dispositivo medico: è un organizer con promemoria e controllo del peso.

## Firmware ESP32-S3 (`firmware/spill_v21/`)

1. Copia `config.example.h` in `config.h` e riempilo: Wi-Fi, account Blistra della S-pill, ID della cerchia e della scatola, orari. **`config.h` contiene le password: non va mai caricato su GitHub** (c'è già il `.gitignore`).
2. Arduino IDE, scheda "ESP32S3 Dev Module" (core esp32 3.x), USB CDC On Boot: Enabled. Librerie: ArduinoJson 7, U8g2, ESP32Servo, RTClib, DFRobotDFPlayerMini.
3. Al banco, dal monitor seriale (115200): `s` sensori, `k0`/`k1` misura i mezzi passi per giro (metti il numero in `MEZZI_PASSI_GIRO`), `t` tara, `c8.5` taratura con un peso da 8,5 g, `g0`/`g1` un giro, `v` versa, `j` giornale.

**Pulsante:** breve = prendi la dose; 5 s = chi aiuta risolve un blocco (le dosi saltate cadono nel bicchierino, da togliere); 10 s a riposo = ricarica (le ruote tornano a zero, carichi, poi un tocco).

**Cosa fa:** prima di muovere scrive nel giornale (memoria NVS) cosa sta per fare, quindi dopo un blackout a metà giro finisce quel giro e basta: mai due dosi. Pesa ogni dose prima di versarla, versa solo se il bicchierino c'è ed è vuoto, avvisa l'app Blistra (stato ogni 2 minuti, dosi saltate, peso sbagliato) e segna le dosi prese nel registro con "by: box". La connessione con Firebase è cifrata e verificata con i certificati radice di Google (`certificati.h`, validi fino al 2036). Legge dei farmaci solo persona, orari, giorni, unità e scorta, non i nomi.

**Collegamenti (GPIO):**

| Cosa | Pin |
| --- | --- |
| Motore sinistro IN1–IN4 / destro IN1–IN4 | 4 5 6 7 / 15 16 17 18 |
| Microinterruttori dello zero sx / dx | 1 / 2 |
| TCRT5000 manovella sx / dx (uscita D0) | 10 / 11 |
| HX711 DT / SCK | 12 / 13 |
| Servo SG90 | 14 |
| Hall del bicchierino / IR del fondo | 21 / 47 |
| Pulsante (verso GND) | 38 |
| Cicalino / LED verde, giallo, rosso | 39 / 40 41 42 |
| I2C SDA / SCL (OLED, DS3231) | 8 / 9 |
| DFPlayer RX (con resistenza 1 kΩ) | 48 |

Non usare 0, 3, 19, 20, 35–37, 43–46 (avvio, USB, memoria PSRAM, seriale).

**Voce (microSD del DFPlayer, cartella `mp3/`):** `0001.mp3` "È ora delle medicine, premi il pulsante" · `0002` "Metti il bicchierino" · `0003` "Svuota il bicchierino" · `0004` "Dose pronta" · `0005` "C'è un problema, chiama chi ti aiuta" · `0006` "Una dose è stata saltata" · `0007` "Fatto, buona giornata" · `0008` "Non so che ora è" · `0009` "Da ricaricare". Si registrano con la voce di un familiare.

**Provato solo sul computer:** la logica gira nel simulatore (`firmware/test/sim_firmware.cpp`, 50 anni per scenario) e il programma compila senza avvisi con la vera ArduinoJson e un finto Arduino. Sulla scheda vera non è ancora stato caricato: prima prova al banco con le ruote vuote.
