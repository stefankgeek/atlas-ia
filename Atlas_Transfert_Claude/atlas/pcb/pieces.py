"""Composants que l'Atelier PCB sait poser : symbole et empreinte officiels de KiCad, broches, et modèle de simulation.

``pieces.json`` contient les broches et la taille de chaque empreinte, lues dans KiCad par ``outils/pcb_pieces.py`` : à relancer après
un ajout ici. Un composant absent de cette liste n'est jamais inventé : la personne le remplace, ou le dessine dans KiCad.
"""
import json
import re
from pathlib import Path

DIP = "Package_DIP:DIP-{}_W7.62mm"
TO220 = "Package_TO_SOT_THT:TO-220-3_Vertical"
TO92 = "Package_TO_SOT_THT:TO-92_Inline"
AX = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
AB = {"1": "1", "2": "2"}                                             # deux bornes sans sens : 1 et 2, comme dans les exemples
LM = {"1": "OUT1", "2": "IN1-", "3": "IN1+", "5": "IN2+", "6": "IN2-", "7": "OUT2", "4": "GND", "8": "VCC"}

# type: (nom affiché, symbole KiCad, empreinte, lettre, valeur par défaut, {numéro: nom clair}, modèle de simulation)
TABLE = {
    "resistance": ("Résistance", "Device:R", AX, "R", "10k", AB, "R"),
    "condensateur": ("Condensateur céramique", "Device:C", "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm", "C", "100n", AB, "C"),
    "condensateur_polarise": ("Condensateur chimique (polarisé)", "Device:C_Polarized", "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm", "C", "10u", {"1": "+", "2": "-"}, "C"),
    "inductance": ("Bobine (inductance)", "Device:L", "Inductor_THT:L_Radial_D7.5mm_P5.00mm_Fastron_07P", "L", "100u", AB, "L"),
    "led": ("LED 5 mm", "Device:LED", "LED_THT:LED_D5.0mm", "D", "Rouge", {"1": "K", "2": "A"}, "LED"),
    "led_adressable": ("LED adressable WS2812B", "LED:WS2812B", "LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm", "D", "WS2812B", {"1": "VDD", "2": "DOUT", "3": "GND", "4": "DIN"}, ""),
    "diode": ("Diode de redressement 1N4007", "Diode:1N4007", "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "D", "1N4007", {}, "D"),
    "diode_signal": ("Diode de signal 1N4148", "Diode:1N4148", "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", "D", "1N4148", {}, "D"),
    "diode_schottky": ("Diode Schottky 1N5819", "Diode:1N5819", "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "D", "1N5819", {}, "DS"),
    "diode_zener": ("Diode Zener", "Device:D_Zener", "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", "D", "5.1V", {}, "DZ"),
    "transistor_npn": ("Transistor NPN BC547", "Transistor_BJT:BC547", TO92, "Q", "BC547", {}, "NPN"),
    "transistor_pnp": ("Transistor PNP BC557", "Transistor_BJT:BC557", TO92, "Q", "BC557", {}, "PNP"),
    "darlington_npn": ("Transistor de puissance Darlington TIP120", "Transistor_BJT:TIP120", TO220, "Q", "TIP120", {}, "NPND"),
    "mosfet_n": ("MOSFET canal N de puissance IRLZ44N", "Transistor_FET:IRLZ44N", TO220, "Q", "IRLZ44N", {}, "NMOS"),
    "mosfet_n_petit": ("Petit MOSFET canal N 2N7000", "Transistor_FET:2N7000", TO92, "Q", "2N7000", {}, "NMOSP"),
    "mosfet_p": ("MOSFET canal P de puissance IRF9540N", "Transistor_FET:IRF9540N", TO220, "Q", "IRF9540N", {}, "PMOS"),
    "regulateur_5v": ("Régulateur 5 V L7805", "Regulator_Linear:L7805", TO220, "U", "L7805", {}, "REG5"),
    "regulateur_9v": ("Régulateur 9 V L7809", "Regulator_Linear:L7809", TO220, "U", "L7809", {}, "REG9"),
    "regulateur_12v": ("Régulateur 12 V L7812", "Regulator_Linear:L7812", TO220, "U", "L7812", {}, "REG12"),
    "regulateur_3v3": ("Régulateur 3,3 V AMS1117-3.3", "Regulator_Linear:AMS1117-3.3", "Package_TO_SOT_SMD:SOT-223-3_TabPin2", "U", "AMS1117-3.3", {"1": "GND", "2": "OUT", "3": "IN"}, "REG3.3"),
    "regulateur_reglable": ("Régulateur réglable LM317", "Regulator_Linear:LM317_TO-220", TO220, "U", "LM317", {"1": "ADJ", "2": "OUT", "3": "IN"}, "LM317"),
    "ne555": ("Minuterie NE555", "Timer:NE555P", DIP.format(8), "U", "NE555", {}, "555"),
    "ampli_op": ("Double amplificateur opérationnel LM358", "Amplifier_Operational:LM358", DIP.format(8), "U", "LM358", LM, "OPA"),
    "comparateur": ("Double comparateur LM393", "Comparator:LM393", DIP.format(8), "U", "LM393", LM, "CMP"),
    "esp32": ("Module ESP32-WROOM-32E", "RF_Module:ESP32-WROOM-32E", "RF_Module:ESP32-WROOM-32E", "U", "ESP32-WROOM-32E", {}, ""),
    "esp32c3": ("Module ESP32-C3-WROOM-02", "RF_Module:ESP32-C3-WROOM-02", "RF_Module:ESP32-C3-WROOM-02", "U", "ESP32-C3-WROOM-02", {}, ""),
    "arduino_nano": ("Arduino Nano", "MCU_Module:Arduino_Nano_v3.x", "Module:Arduino_Nano", "A", "Arduino Nano", {"27": "5V"}, ""),
    "raspberry_pico": ("Raspberry Pi Pico", "MCU_Module:RaspberryPi_Pico", "Module:RaspberryPi_Pico_Common_THT", "A", "Raspberry Pi Pico", {}, ""),
    "esp32s3": ("Module ESP32-S3-WROOM-1", "RF_Module:ESP32-S3-WROOM-1", "RF_Module:ESP32-S3-WROOM-1", "U", "ESP32-S3-WROOM-1", {}, ""),
    "esp8266": ("Module ESP8266 ESP-12F", "RF_Module:ESP-12F", "RF_Module:ESP-12E", "U", "ESP-12F", {}, ""),
    "arduino_uno": ("Arduino Uno R3 (la carte se pose dessus)", "MCU_Module:Arduino_UNO_R3", "Module:Arduino_UNO_R3", "A", "Arduino Uno R3", {}, ""),
    "raspberry_pico_w": ("Raspberry Pi Pico W (Wi-Fi)", "MCU_Module:RaspberryPi_Pico_W", "Module:RaspberryPi_Pico_Common_THT", "A", "Raspberry Pi Pico W", {}, ""),
    "raspberry_pi": ("Raspberry Pi, prise 40 broches", "Connector:Raspberry_Pi_4", "Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical", "J", "Raspberry Pi 4", {}, ""),
    "atmega328p": ("Microcontrôleur ATmega328P", "MCU_Microchip_ATmega:ATmega328P-P", DIP.format(28), "U", "ATmega328P", {}, ""),
    "attiny85": ("Microcontrôleur ATtiny85", "MCU_Microchip_ATtiny:ATtiny85-20P", DIP.format(8), "U", "ATtiny85", {}, ""),
    "dht11": ("Capteur température et humidité DHT11", "Sensor:DHT11", "Sensor:Aosong_DHT11_5.5x12.0_P2.54mm", "U", "DHT11", {}, ""),
    "ds18b20": ("Capteur de température DS18B20", "Sensor_Temperature:DS18B20", TO92, "U", "DS18B20", {}, ""),
    "photoresistance": ("Photorésistance (LDR)", "Device:R_Photo", "OptoDevice:R_LDR_5.1x4.3mm_P3.4mm_Vertical", "R", "10k", AB, "R"),
    "thermistance": ("Thermistance NTC", "Device:Thermistor_NTC", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P5.08mm_Vertical", "TH", "10k", AB, "R"),
    "potentiometre": ("Potentiomètre de réglage", "Device:R_Potentiometer", "Potentiometer_THT:Potentiometer_Bourns_3386P_Vertical", "RV", "10k", {"1": "A", "2": "CURSEUR", "3": "B"}, "POT"),
    "bouton": ("Bouton-poussoir", "Switch:SW_Push", "Button_Switch_THT:SW_PUSH_6mm", "SW", "Bouton", AB, "SW"),
    "interrupteur": ("Interrupteur à glissière", "Switch:SW_SPDT", "Button_Switch_THT:SW_Slide_SPDT_Straight_CK_OS102011MS2Q", "SW", "Interrupteur", {"1": "A", "2": "COMMUN", "3": "C"}, "SPDT"),
    "relais": ("Relais 1 inverseur SRD", "Relay:SANYOU_SRD_Form_C", "Relay_THT:Relay_SPDT_SANYOU_SRD_Series_Form_C", "K", "SRD-05VDC-SL-C", {"1": "COM", "2": "BOBINE1", "3": "NO", "4": "NC", "5": "BOBINE2"}, "RELAIS"),
    "optocoupleur": ("Optocoupleur PC817", "Isolator:PC817", "Package_DIP:DIP-4_W7.62mm", "U", "PC817", {"1": "A", "2": "K", "3": "E", "4": "C"}, "OPTO"),
    "registre_595": ("Registre à décalage 74HC595", "74xx:74HC595", DIP.format(16), "U", "74HC595", {}, ""),
    "expandeur_i2c": ("16 entrées-sorties I2C MCP23017", "Interface_Expansion:MCP23017x-x-SP", DIP.format(28), "U", "MCP23017", {"12": "SCL"}, ""),
    "pont_h": ("Commande de moteurs L293D", "Driver_Motor:L293D", DIP.format(16), "U", "L293D", {"1": "EN12", "9": "EN34"}, ""),
    "uln2003": ("7 sorties de puissance ULN2003A", "Transistor_Array:ULN2003A", DIP.format(16), "U", "ULN2003A", {}, ""),
    "rs485": ("Interface RS-485 MAX485", "Interface_UART:MAX485E", DIP.format(8), "U", "MAX485", {}, ""),
    "buzzer": ("Buzzer", "Device:Buzzer", "Buzzer_Beeper:Buzzer_12x9.5RM7.6", "BZ", "Buzzer", {}, "BUZ"),
    "quartz": ("Quartz", "Device:Crystal", "Crystal:Crystal_HC49-4H_Vertical", "Y", "16MHz", AB, ""),
    "fusible": ("Fusible réarmable", "Device:Polyfuse", "Fuse:Fuse_BelFuse_0ZRE0055FF_L14.0mm_W4.1mm", "F", "550mA", AB, "SHORT"),
    "usb_c": ("Prise USB-C (alimentation 5 V)", "Connector:USB_C_Receptacle_PowerOnly_6P", "Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal", "J", "USB-C", {}, "CONN"),
    "bornier_2": ("Bornier à vis 2 bornes", "Connector:Screw_Terminal_01x02", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", "J", "Bornier", {"1": "1", "2": "2"}, "CONN"),
    "bornier_3": ("Bornier à vis 3 bornes", "Connector:Screw_Terminal_01x03", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal", "J", "Bornier", {"1": "1", "2": "2", "3": "3"}, "CONN"),
    "fixation": ("Trou de fixation M3", "Mechanical:MountingHole", "MountingHole:MountingHole_3.2mm_M3", "H", "M3", {}, "NONE"),
}
for _n in (2, 3, 4, 5, 6, 8, 10):
    TABLE[f"connecteur_{_n}"] = (f"Connecteur {_n} broches (2,54 mm)", f"Connector_Generic:Conn_01x{_n:02d}",
                                 f"Connector_PinHeader_2.54mm:PinHeader_1x{_n:02d}_P2.54mm_Vertical", "J", f"Connecteur {_n}",
                                 {str(i): str(i) for i in range(1, _n + 1)}, "CONN")

EDGE = {"usb_c", "bornier_2", "bornier_3"} | {k for k in TABLE if k.startswith("connecteur_")}      # posés au bord de la carte
LOW_VOLTAGE = {"esp32", "esp32c3", "esp32s3", "esp8266"}                                                                  # 3,6 V au plus
DECOUPLED = {"ne555", "ampli_op", "comparateur", "esp32", "esp32c3", "esp32s3", "esp8266", "atmega328p", "attiny85", "registre_595", "expandeur_i2c", "pont_h", "rs485"}


def numbers(text):
    """« [1,15,38,39] » (broches superposées de KiCad) -> ["1", "15", "38", "39"]."""
    return text[1:-1].split(",") if text.startswith("[") and text.endswith("]") else [text]


def clean(name):
    return re.sub(r"~?_?\{([^}]*)\}", r"\1", name).strip()


def _load():
    data = json.loads(Path(__file__).with_name("pieces.json").read_text(encoding="utf-8"))
    out = {}
    for key, (label, symbol, footprint, letter, value, names, sim) in TABLE.items():
        extra = data.get(key, {"pins": [], "size": [5, 5]})
        pins = [{"num": n, "name": names.get(n) or clean(name) or n, "role": role} for n, name, role in extra["pins"]]
        out[key] = {"type": key, "label": label, "symbol": symbol, "footprint": footprint, "letter": letter, "value": value, "pins": pins,
                    "sim": sim, "size": extra["size"], "edge": key in EDGE}
    return out


def decoupled(kind):
    """Cette puce veut un petit condensateur collé à son alimentation."""
    return kind in DECOUPLED or bool(kind.startswith("kicad:") and PIECES[kind]["letter"] in ("U", "IC") and not PIECES[kind]["symbol"].startswith("Regulator"))


class Pieces(dict):
    """Composants connus d'Atlas. Ceux des bibliothèques de KiCad (« kicad:… ») sont lus à la demande par ``library`` et n'apparaissent pas dans la liste."""
    library = None

    def _other(self, key):
        return self.library.piece(key) if self.library and isinstance(key, str) and key.startswith("kicad:") else None

    def __contains__(self, key):
        return super().__contains__(key) or bool(self._other(key))

    def __missing__(self, key):
        found = self._other(key)
        if not found:
            raise KeyError(key)
        return found


PIECES = Pieces(_load() if Path(__file__).with_name("pieces.json").is_file() else {})


def find_pins(piece, wanted):
    """Numéros des broches désignées par un numéro ou un nom. Toutes les broches de même nom sont réunies (GND, VBUS…)."""
    text = clean(str(wanted)).upper().replace(" ", "")
    if any(p["num"].upper() == text for p in piece["pins"]) and not any(p["name"].upper() == text and p["num"].upper() != text for p in piece["pins"]):
        return [text if any(p["num"] == text for p in piece["pins"]) else next(p["num"] for p in piece["pins"] if p["num"].upper() == text)]
    norm = lambda s: s.upper().replace(" ", "")
    exact = [p["num"] for p in piece["pins"] if norm(p["name"]) == text]
    if exact:
        return exact
    part = [p["num"] for p in piece["pins"] if text in norm(p["name"]).split("/")]
    if part:
        return part
    same = {"VSS": "GND", "MASSE": "GND", "+5V": "5V", "ANODE": "A", "CATHODE": "K", "GATE": "G", "GRILLE": "G", "DRAIN": "D", "SOURCE": "S", "COLLECTEUR": "C", "BASE": "B",
            "EMETTEUR": "E", "ÉMETTEUR": "E", "RESET": "RST", "RST": "RESET", "VOUT": "OUT", "VIN": "IN", "3.3V": "3V3", "THR": "THRES", "THRESHOLD": "THRES", "TRIGGER": "TRIG",
            "DISCHARGE": "DISCH", "DIS": "DISCH", "CTRL": "CONT", "CV": "CONT", "VCC": "VDD", "VDD": "VCC", "3V3": "VDD", "A": "1", "B": "2"}.get(text)
    if same:
        found = [p["num"] for p in piece["pins"] if norm(p["name"]) == same]
        if found:
            return found
    if text == "VCC" and piece["type"] in LOW_VOLTAGE:
        return [p["num"] for p in piece["pins"] if p["name"] in ("VDD", "3V3")]
    return []
