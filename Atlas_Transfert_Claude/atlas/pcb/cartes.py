"""Cartes et puces programmables que l'atelier sait poser et simuler électriquement : niveaux, courants, broches à éviter.

Le programme n'est pas exécuté. Atlas simule ce que la carte fait au reste du circuit : elle consomme, ses sorties fournissent une tension avec
une résistance interne, ses entrées lisent un niveau. Valeurs prises dans les fiches des fabricants, arrondies par prudence.
"""
import re

# type: niveau (V), résistance de sortie (Ω), courant conseillé et maximal par broche (A), consommation habituelle et maximale (A), broches d'alimentation, tension maximale (V), conseil pour l'IA
BOARDS = {
    "esp32": {"nom": "l'ESP32", "niveau": 3.3, "ohms": 30, "conseille": 0.020, "maximum": 0.040, "habituel": 0.080, "pointe": 0.5, "alim": ("VDD",), "limite": 3.6, "adc": 4095,
              "conseil": "sorties (LED, relais, moteur) sur IO16 à IO19, IO21 à IO23, IO25 à IO27, IO32, IO33. IO34, IO35, SENSOR_VP et SENSOR_VN sont seulement des entrées. "
                         "I2C : SDA sur IO21, SCL sur IO22. N'utilise ni IO12, ni IO2, ni IO15 sans raison. EN par 10k à 3V3 et 1u à GND. Alimentation 3,3 V, jamais 5 V."},
    "esp32c3": {"nom": "l'ESP32-C3", "niveau": 3.3, "ohms": 30, "conseille": 0.020, "maximum": 0.040, "habituel": 0.060, "pointe": 0.35, "alim": ("3V3",), "limite": 3.6, "adc": 4095,
                "conseil": "évite IO2, IO8 et IO9 (choix du démarrage). EN par 10k à 3V3. Alimentation 3,3 V, jamais 5 V."},
    "esp32s3": {"nom": "l'ESP32-S3", "niveau": 3.3, "ohms": 30, "conseille": 0.020, "maximum": 0.040, "habituel": 0.080, "pointe": 0.5, "alim": ("3V3",), "limite": 3.6, "adc": 4095,
                "conseil": "évite IO0, IO3, IO45 et IO46 (choix du démarrage), IO19 et IO20 (USB), IO35 à IO37 (mémoire de certains modules). EN par 10k à 3V3. Alimentation 3,3 V, jamais 5 V."},
    "esp8266": {"nom": "l'ESP8266", "niveau": 3.3, "ohms": 60, "conseille": 0.006, "maximum": 0.012, "habituel": 0.070, "pointe": 0.35, "alim": ("VCC",), "limite": 3.6, "adc": 1023,
                "conseil": "sorties et boutons sur GPIO4, GPIO5, GPIO12, GPIO13, GPIO14. EN, GPIO0 et GPIO2 par 10k à 3V3, GPIO15 par 10k à GND. L'entrée ADC supporte 1 V au plus. Alimentation 3,3 V, jamais 5 V."},
    "arduino_nano": {"nom": "l'Arduino Nano", "niveau": 5, "ohms": 25, "conseille": 0.020, "maximum": 0.040, "habituel": 0.020, "pointe": 0.045, "alim": ("5V",), "limite": 5.5, "adc": 1023, "fournit": {"5V": 5, "3V3": 3.3},
                     "conseil": "sorties sur D2 à D13, variation de vitesse ou de lumière sur D3, D5, D6, D9, D10, D11. Mesures sur A0 à A7. I2C : SDA sur A4, SCL sur A5. Évite D0 et D1 (USB)."},
    "arduino_uno": {"nom": "l'Arduino Uno", "niveau": 5, "ohms": 25, "conseille": 0.020, "maximum": 0.040, "habituel": 0.045, "pointe": 0.08, "alim": ("+5V",), "limite": 5.5, "adc": 1023, "fournit": {"+5V": 5, "3V3": 3.3},
                    "conseil": "la carte se branche sur l'Uno. Sorties sur D2 à D13, variation sur D3, D5, D6, D9, D10, D11. Mesures sur A0 à A5. I2C : SDA sur A4, SCL sur A5. Évite D0 et D1 (USB)."},
    "raspberry_pico": {"nom": "le Pico", "niveau": 3.3, "ohms": 40, "conseille": 0.008, "maximum": 0.012, "habituel": 0.030, "pointe": 0.1, "alim": ("VSYS", "VBUS"), "limite": 5.5, "adc": 4095, "fournit": {"3V3": 3.3, "VBUS": 5},
                       "conseil": "toutes les broches GPIO servent d'entrée ou de sortie en 3,3 V. Mesures sur GPIO26_ADC0 à GPIO28_ADC2. I2C : SDA sur GPIO4, SCL sur GPIO5. Aucune entrée ne supporte 5 V."},
    "raspberry_pico_w": {"nom": "le Pico W", "niveau": 3.3, "ohms": 40, "conseille": 0.008, "maximum": 0.012, "habituel": 0.060, "pointe": 0.3, "alim": ("VSYS", "VBUS"), "limite": 5.5, "adc": 4095, "fournit": {"3V3": 3.3, "VBUS": 5},
                         "conseil": "comme le Pico, avec le Wi-Fi. Mesures sur GPIO26_ADC0 à GPIO28_ADC2. I2C : SDA sur GPIO4, SCL sur GPIO5. Aucune entrée ne supporte 5 V."},
    "raspberry_pi": {"nom": "le Raspberry Pi", "niveau": 3.3, "ohms": 40, "conseille": 0.008, "maximum": 0.016, "habituel": 0.0, "pointe": 0.0, "alim": ("5V",), "limite": 5.25, "adc": 0, "fournit": {"5V": 5, "3V3": 3.3},
                     "conseil": "la carte se branche sur les 40 broches du Raspberry Pi, qui garde sa propre alimentation. Broches en 3,3 V : aucune entrée ne supporte 5 V. Pas de mesure analogique."},
    "atmega328p": {"nom": "l'ATmega328P", "niveau": 5, "ohms": 25, "conseille": 0.020, "maximum": 0.040, "habituel": 0.012, "pointe": 0.02, "alim": ("VCC", "AVCC"), "limite": 5.5, "adc": 1023,
                   "conseil": "RESET par 10k à 5V. 100n entre VCC et GND. AVCC toujours relié à 5V."},
    "attiny85": {"nom": "l'ATtiny85", "niveau": 5, "ohms": 25, "conseille": 0.020, "maximum": 0.040, "habituel": 0.006, "pointe": 0.01, "alim": ("VCC",), "limite": 5.5, "adc": 1023,
                 "conseil": "RESET par 10k à 5V. Cinq broches utilisables : PB0 à PB4."},
}
ESP = {k for k in BOARDS if k.startswith("esp")}
INPUT_ONLY = {"esp32": {"IO34", "IO35", "SENSOR_VP", "SENSOR_VN"}, "esp8266": {"ADC"}}
# Régulateurs : tension perdue au minimum (V), courant maximal (A), échauffement sans radiateur (°C par watt)
REGULATORS = {"regulateur_5v": (5, 2.0, 1.5, 50), "regulateur_9v": (9, 2.0, 1.5, 50), "regulateur_12v": (12, 2.0, 1.5, 50), "regulateur_3v3": (3.3, 1.1, 0.8, 90), "regulateur_reglable": (0, 2.0, 1.5, 50)}
# Consommation de ce qui n'est pas simulé autrement (A)
IDLE = {"dht11": 0.001, "ds18b20": 0.001, "led_adressable": 0.020, "registre_595": 0.001, "expandeur_i2c": 0.001, "rs485": 0.001}


def supply_pins(kind, pins):
    """Numéros des broches où cette carte reçoit son alimentation, la préférée d'abord."""
    names = BOARDS[kind]["alim"]
    return [p["num"] for n in names for p in pins if p["name"] == n]


def is_signal(pin):
    """Broche commandée par le programme : ni alimentation, ni masse, ni remise à zéro."""
    return pin["role"] in ("bidirectional", "input", "output") and not re.search(r"(?i)^(?:~?reset|rst|en|run|aref|adc_vref|global_en|3v3_en|ioref)$", pin["name"])
