// S-pill the tea v2.1 - impostazioni. Copia questo file in config.h e scrivi i tuoi dati.
// NON pubblicare config.h: contiene le password.
#pragma once

// ---- Wi-Fi --------------------------------------------------------------------------------
#define WIFI_NOME        "NOME-DELLA-RETE"
#define WIFI_PASSWORD    "PASSWORD-DELLA-RETE"
#define FUSO_ORARIO      "CET-1CEST,M3.5.0,M10.5.0/3"

// ---- Blistra (0 = lavora da sola con gli orari qui sotto) --------------------------------
#define USA_BLISTRA      0
#define BLISTRA_EMAIL    "spill@esempio.it"          // account creato apposta per la S-pill, entrato nella cerchia
#define BLISTRA_PASSWORD "password-dell-account-spill"
#define BLISTRA_CERCHIA  "ID-DELLA-CERCHIA"
#define BLISTRA_SCATOLA  "ID-DELLA-S-PILL"
#define FIREBASE_API_KEY "LA-TUA-API-KEY"
#define FIREBASE_PROGETTO "blistra-64e03"
#define BATTITO_S        120                         // ogni quanto la S-pill dice "ci sono" (l'app la vede online per 4 min)

// ---- Orari (usati senza Blistra o finche' Blistra non risponde); "" = dose non usata -------
#define ORA_DOSE_1 "08:00"
#define ORA_DOSE_2 "13:00"
#define ORA_DOSE_3 "18:00"
#define ORA_DOSE_4 "22:00"
#define FINESTRA_MIN 90                              // tempo per preparare e prendere la dose dopo l'orario

// ---- Piedini (ESP32-S3 DevKitC) ------------------------------------------------------------
#define PIN_SX_1 4                                   // ULN2003 della ruota sinistra IN1..IN4
#define PIN_SX_2 5
#define PIN_SX_3 6
#define PIN_SX_4 7
#define PIN_DX_1 15                                  // ULN2003 della ruota destra IN1..IN4
#define PIN_DX_2 16
#define PIN_DX_3 17
#define PIN_DX_4 18
#define PIN_ZERO_SX 1                                // microinterruttore dello zero (camma della croce), a GND
#define PIN_ZERO_DX 2
#define PIN_MAN_SX 10                                // TCRT5000 della manovella (uscita digitale del modulo)
#define PIN_MAN_DX 11
#define PIN_HX_DT 12                                 // HX711
#define PIN_HX_SCK 13
#define PIN_SERVO 14
#define PIN_HALL 21                                  // sensore di Hall del bicchierino (A3144: LOW con la calamita)
#define PIN_BICCH_IR 47                              // TCRT5000 dentro il bicchierino (facoltativo)
#define PIN_PULSANTE 38
#define PIN_CICALINO 39
#define PIN_LED_VERDE 40
#define PIN_LED_GIALLO 41
#define PIN_LED_ROSSO 42
#define PIN_SDA 8                                    // OLED e DS3231 sullo stesso I2C
#define PIN_SCL 9
#define PIN_MP3_TX 48                                // DFPlayer Mini: basta un filo (TX dell'ESP32 -> RX del DFPlayer, con 1 kohm)
// Non usare 0, 3, 19, 20, 35-37, 43-46: avvio, USB, memoria PSRAM e seriale della scheda.

// ---- cosa c'e' montato ---------------------------------------------------------------------
#define USA_RTC 1                                    // DS3231 con la pila
#define USA_OLED 1
#define USA_VOCE 1                                   // DFPlayer Mini + scheda microSD con i file 0001.mp3 ... (vedi LEGGIMI)
#define USA_SENSORE_BICCHIERE 0                      // TCRT5000 che guarda dentro il bicchierino

// ---- meccanica (dal banco di prova) --------------------------------------------------------
#define MEZZI_PASSI_GIRO 4076                         // misurato col comando k del firmware di prova
#define US_PASSO 1500                                 // 667 mezzi passi/s
#define DOPO_SENSORE 230                              // mezzi passi da "il sensore vede il braccio" a meta' sosta
#define INDIETRO_SBLOCCO 1711                         // la ruota torna indietro di 5 gradi
#define DIREZIONE_SX 1
#define DIREZIONE_DX -1                               // la ruota destra e' specchiata
#define SERVO_RIPOSO 20
#define SERVO_VERSA 50

// ---- pesata --------------------------------------------------------------------------------
#define SCALA_INIZIALE 13.0f                          // conteggi per mg, si misura col comando c
