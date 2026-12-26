"""Circuits modèles : tous fabriqués jusqu'aux Gerber et contrôlés par KiCad (``outils/pcb_essai.py``) avant chaque version."""
import re
import unicodedata

R = lambda ref, value: {"ref": ref, "type": "resistance", "valeur": value}
P = lambda ref, kind, value="": {"ref": ref, "type": kind, **({"valeur": value} if value else {})}

MODELES = {
    "clignotant": {
        "nom": "Clignotant à NE555", "mots": "clignotant clignoter led ne555 555 minuterie oscillateur",
        "description": "Une LED clignote environ une fois par seconde, sans programme. Alimentation 5 à 12 V.",
        "composants": [P("U1", "ne555"), R("R1", "10k"), R("R2", "68k"), R("R3", "470"), P("C1", "condensateur_polarise", "10u"), P("C2", "condensateur", "10n"),
                       P("C3", "condensateur", "100n"), P("D1", "led", "Rouge"), P("J1", "bornier_2", "9 V")],
        "liaisons": {"9V": ["J1.1", "U1.VCC", "U1.RST", "R1.1", "C3.1"], "GND": ["J1.2", "U1.GND", "C1.-", "C2.2", "C3.2", "D1.K"], "DECHARGE": ["R1.2", "R2.1", "U1.DISCH"],
                     "SEUIL": ["R2.2", "U1.THRES", "U1.TRIG", "C1.+"], "CTRL": ["U1.CONT", "C2.1"], "SORTIE": ["U1.OUT", "R3.1"], "LED": ["R3.2", "D1.A"]}},
    "alim_5v": {
        "nom": "Alimentation 5 V", "mots": "alimentation 5v régulateur 7805 12v convertir tension",
        "description": "Transforme 7 à 15 V continus en 5 V, 0,5 A avec un radiateur ou 0,2 A sans, avec protection contre l'inversion et témoin lumineux.",
        "composants": [P("U1", "regulateur_5v"), P("D1", "diode"), P("C1", "condensateur_polarise", "100u"), P("C2", "condensateur", "330n"), P("C3", "condensateur", "100n"),
                       P("C4", "condensateur_polarise", "10u"), R("R1", "1k"), P("D2", "led", "Verte"), P("J1", "bornier_2", "Entrée 7-15 V"), P("J2", "bornier_2", "Sortie 5 V")],
        "liaisons": {"ENTREE": ["J1.1", "D1.A"], "VIN": ["D1.K", "U1.IN", "C1.+", "C2.1"], "5V": ["U1.OUT", "C3.1", "C4.+", "R1.1", "J2.1"], "TEMOIN": ["R1.2", "D2.A"],
                     "GND": ["J1.2", "J2.2", "U1.GND", "C1.-", "C2.2", "C3.2", "C4.-", "D2.K"]},
        "courants": {"ENTREE": 0.6, "VIN": 0.6, "5V": 0.5, "GND": 0.6}, "tensions": {"ENTREE": 12}},
    "usb_5v": {
        "nom": "Prise USB-C 5 V", "mots": "usb usb-c 5v alimentation prise",
        "description": "Prend 5 V sur un chargeur USB-C et les donne sur un bornier, avec fusible réarmable et témoin.",
        "composants": [P("J1", "usb_c"), R("R1", "5.1k"), R("R2", "5.1k"), P("F1", "fusible"), P("C1", "condensateur_polarise", "10u"), R("R3", "1k"), P("D1", "led", "Verte"),
                       P("J2", "bornier_2", "Sortie 5 V")],
        "liaisons": {"VBUS": ["J1.VBUS", "F1.1"], "5V": ["F1.2", "C1.+", "R3.1", "J2.1"], "CC1": ["J1.CC1", "R1.1"], "CC2": ["J1.CC2", "R2.1"], "TEMOIN": ["R3.2", "D1.A"],
                     "GND": ["J1.GND", "J1.SHIELD", "R1.2", "R2.2", "C1.-", "D1.K", "J2.2"]},
        "courants": {"VBUS": 0.5, "5V": 0.5}, "tensions": {"VBUS": 5}},
    "esp32_dht": {
        "nom": "ESP32 avec capteur DHT11", "mots": "esp32 wifi capteur température humidité dht11 dht22",
        "description": "Module ESP32 alimenté en 5 V, capteur DHT11, boutons de démarrage et prise série pour le programmer.",
        "composants": [P("U1", "esp32"), P("U2", "regulateur_3v3"), P("U3", "dht11"), P("C1", "condensateur_polarise", "10u"), P("C2", "condensateur_polarise", "22u"),
                       P("C3", "condensateur", "100n"), P("C4", "condensateur", "1u"), R("R1", "10k"), R("R2", "10k"), R("R3", "10k"), P("SW1", "bouton", "RESET"), P("SW2", "bouton", "BOOT"),
                       P("J1", "bornier_2", "5 V"), P("J2", "connecteur_3", "Série")],
        "liaisons": {"5V": ["J1.1", "U2.IN", "C1.+"], "3V3": ["U2.OUT", "U1.VDD", "C2.+", "C3.1", "R1.1", "R2.1", "R3.1", "U3.VDD"], "EN": ["U1.EN", "R1.2", "SW1.1", "C4.1"],
                     "BOOT": ["U1.IO0", "R2.2", "SW2.1"], "DHT": ["U3.DATA", "U1.IO4", "R3.2"], "TX": ["U1.TXD0", "J2.1"], "RX": ["U1.RXD0", "J2.2"],
                     "GND": ["J1.2", "J2.3", "U2.GND", "U1.GND", "U3.GND", "C1.-", "C2.-", "C3.2", "C4.2", "SW1.2", "SW2.2"]},
        "courants": {"5V": 0.5, "3V3": 0.5}},
    "relais": {
        "nom": "Commande de relais 5 V", "mots": "relais commande arduino transistor bobine",
        "description": "Un signal de 3,3 ou 5 V commande un relais. Contacts prévus ici pour la très basse tension seulement.",
        "composants": [P("K1", "relais"), P("Q1", "transistor_npn"), P("D1", "diode_signal"), R("R1", "1k"), R("R2", "1k"), P("D2", "led", "Rouge"), P("J1", "connecteur_3", "Commande"),
                       P("J2", "bornier_3", "Contacts")],
        "liaisons": {"5V": ["J1.1", "K1.BOBINE1", "D1.K", "R2.1"], "SIGNAL": ["J1.2", "R1.1"], "BASE": ["R1.2", "Q1.B"], "BOBINE": ["Q1.C", "K1.BOBINE2", "D1.A", "D2.K"],
                     "TEMOIN": ["R2.2", "D2.A"], "GND": ["J1.3", "Q1.E"], "NO": ["K1.NO", "J2.1"], "COM": ["K1.COM", "J2.2"], "NC": ["K1.NC", "J2.3"]},
        "courants": {"NO": 2, "COM": 2, "NC": 2}, "tensions": {"SIGNAL": 5}},
    "esp32_relais": {
        "nom": "ESP32 avec capteur et relais", "mots": "esp32 relais commande capteur dht11 température wifi domotique thermostat",
        "description": "Module ESP32 alimenté en 5 V, capteur DHT11 et relais 5 V commandé par un transistor. Contacts pour la très basse tension seulement.",
        "composants": [P("U1", "esp32"), P("U2", "regulateur_3v3"), P("U3", "dht11"), P("K1", "relais"), P("Q1", "transistor_npn"), P("D1", "diode_signal"), P("C1", "condensateur_polarise", "100u"),
                       P("C2", "condensateur_polarise", "22u"), P("C3", "condensateur", "100n"), P("C4", "condensateur", "1u"), R("R1", "10k"), R("R2", "10k"), R("R3", "10k"), R("R4", "470"),
                       P("SW1", "bouton", "RESET"), P("SW2", "bouton", "BOOT"), P("J1", "bornier_2", "5 V"), P("J2", "connecteur_3", "Série"), P("J3", "bornier_3", "Contacts")],
        "liaisons": {"5V": ["J1.1", "U2.IN", "C1.+", "K1.BOBINE1", "D1.K"], "3V3": ["U2.OUT", "U1.VDD", "C2.+", "C3.1", "R1.1", "R2.1", "R3.1", "U3.VDD"], "EN": ["U1.EN", "R1.2", "SW1.1", "C4.1"],
                     "BOOT": ["U1.IO0", "R2.2", "SW2.1"], "DHT": ["U3.DATA", "U1.IO4", "R3.2"], "RELAIS": ["U1.IO26", "R4.1"], "BASE": ["R4.2", "Q1.B"], "BOBINE": ["Q1.C", "K1.BOBINE2", "D1.A"],
                     "TX": ["U1.TXD0", "J2.1"], "RX": ["U1.RXD0", "J2.2"], "NO": ["K1.NO", "J3.1"], "COM": ["K1.COM", "J3.2"], "NC": ["K1.NC", "J3.3"],
                     "GND": ["J1.2", "J2.3", "U2.GND", "U1.GND", "U3.GND", "Q1.E", "C1.-", "C2.-", "C3.2", "C4.2", "SW1.2", "SW2.2"]},
        "courants": {"5V": 0.6, "3V3": 0.5, "NO": 2, "COM": 2, "NC": 2}},
    "uno_moteur": {
        "nom": "Arduino Uno, deux moteurs", "mots": "arduino uno robot voiture l293d pont shield marche arrière roues",
        "description": "Carte à poser sur un Arduino Uno pour piloter deux petits moteurs dans les deux sens, 0,6 A au plus chacun, avec un L293D.",
        "composants": [P("A1", "arduino_uno"), P("U1", "pont_h"), P("C1", "condensateur_polarise", "100u"), P("C2", "condensateur", "100n"), P("C3", "condensateur", "100n"),
                       P("J1", "bornier_2", "Moteurs 6 V"), P("J2", "bornier_2", "Moteur gauche"), P("J3", "bornier_2", "Moteur droit")],
        "liaisons": {"5V": ["A1.+5V", "U1.VCC1", "C2.1"], "6V": ["J1.1", "U1.VCC2", "C1.+", "C3.1"], "VITESSE_G": ["A1.D5", "U1.EN12"], "VITESSE_D": ["A1.D6", "U1.EN34"], "AVANT_G": ["A1.D7", "U1.1A"],
                     "ARRIERE_G": ["A1.D8", "U1.2A"], "AVANT_D": ["A1.D9", "U1.3A"], "ARRIERE_D": ["A1.D10", "U1.4A"], "G1": ["U1.1Y", "J2.1"], "G2": ["U1.2Y", "J2.2"], "D1": ["U1.3Y", "J3.1"],
                     "D2": ["U1.4Y", "J3.2"], "GND": ["A1.GND", "U1.GND", "J1.2", "C1.-", "C2.2", "C3.2"]},
        "courants": {"6V": 1.2, "G1": 0.6, "G2": 0.6, "D1": 0.6, "D2": 0.6}},
    "pico_capteurs": {
        "nom": "Raspberry Pi Pico, lumière et bouton", "mots": "raspberry pico rp2040 capteur lumière bouton led buzzer micropython",
        "description": "Raspberry Pi Pico avec une photorésistance, un bouton, une LED et un buzzer. Alimenté par sa prise USB.",
        "composants": [P("A1", "raspberry_pico"), P("R1", "photoresistance", "10k"), R("R2", "10k"), R("R3", "330"), R("R4", "1k"), P("D1", "led", "Rouge"), P("SW1", "bouton"), P("Q1", "transistor_npn"),
                       P("BZ1", "buzzer"), P("C1", "condensateur", "100n")],
        "liaisons": {"3V3": ["A1.3V3", "R1.1", "BZ1.+", "C1.1"], "LUMIERE": ["R1.2", "R2.1", "A1.GPIO26_ADC0"], "BOUTON": ["A1.GPIO14", "SW1.1"], "LED": ["A1.GPIO15", "R3.1"], "LED_A": ["R3.2", "D1.A"],
                     "SON": ["A1.GPIO16", "R4.1"], "BASE": ["R4.2", "Q1.B"], "BUZZER": ["BZ1.-", "Q1.C"], "GND": ["A1.GND", "R2.2", "SW1.2", "D1.K", "Q1.E", "C1.2"]}},
    "pi_boutons": {
        "nom": "Raspberry Pi, bouton et LED", "mots": "raspberry pi 4 5 3 zero gpio hat bouton led",
        "description": "Petite carte à poser sur les 40 broches d'un Raspberry Pi : deux LED et un bouton. Le Raspberry Pi garde sa propre alimentation.",
        "composants": [P("J1", "raspberry_pi"), R("R1", "330"), R("R2", "330"), R("R3", "10k"), R("R4", "1k"), P("D1", "led", "Verte"), P("D2", "led", "Rouge"), P("SW1", "bouton")],
        "liaisons": {"3V3": ["J1.3V3", "R3.1"], "LED_V": ["J1.GPIO17", "R1.1"], "LED_R": ["J1.GPIO27", "R2.1"], "VERTE": ["R1.2", "D1.A"], "ROUGE": ["R2.2", "D2.A"], "BOUTON": ["R3.2", "SW1.1", "R4.1"],
                     "ENTREE_GPIO": ["R4.2", "J1.GPIO22"], "GND": ["J1.GND", "D1.K", "D2.K", "SW1.2"]}},
    "moteur": {
        "nom": "Commande de moteur par MOSFET", "mots": "moteur ventilateur pompe mosfet vitesse pwm",
        "description": "Un microcontrôleur règle la vitesse d'un petit moteur de 5 à 12 V, 2 A au plus.",
        "composants": [P("Q1", "mosfet_n"), R("R1", "220"), R("R2", "10k"), P("D1", "diode_schottky"), P("C1", "condensateur_polarise", "100u"), P("J1", "bornier_2", "12 V"),
                       P("J2", "bornier_2", "Moteur"), P("J3", "connecteur_2", "Signal")],
        "liaisons": {"12V": ["J1.1", "J2.1", "D1.K", "C1.+"], "MOTEUR": ["J2.2", "Q1.D", "D1.A"], "SIGNAL": ["J3.1", "R1.1"], "GRILLE": ["R1.2", "Q1.G", "R2.1"],
                     "GND": ["J1.2", "J3.2", "Q1.S", "R2.2", "C1.-"]},
        "courants": {"12V": 2, "MOTEUR": 2, "GND": 2}, "tensions": {"SIGNAL": 5}},
    "lumiere": {
        "nom": "Détecteur de nuit", "mots": "lumière nuit photorésistance ldr comparateur capteur lm393",
        "description": "Une LED s'allume quand il fait sombre. Le potentiomètre règle le seuil. Aucun programme.",
        "composants": [P("U1", "comparateur"), P("R1", "photoresistance", "10k"), R("R2", "10k"), P("RV1", "potentiometre", "10k"), R("R3", "470"), P("D1", "led", "Blanche"),
                       P("C1", "condensateur", "100n"), P("J1", "bornier_2", "5 V")],
        "liaisons": {"5V": ["J1.1", "U1.VCC", "R2.1", "RV1.1", "R3.1", "C1.1"], "LUMIERE": ["R2.2", "R1.1", "U1.IN1-"], "SEUIL": ["RV1.2", "U1.IN1+"], "LED_A": ["R3.2", "D1.A"],
                     "SORTIE": ["D1.K", "U1.OUT1"], "GND": ["J1.2", "U1.GND", "R1.2", "RV1.3", "C1.2", "U1.IN2+", "U1.IN2-"]}},
    "nano_sonde": {
        "nom": "Arduino Nano, sonde et bouton", "mots": "arduino nano ds18b20 température sonde bouton led",
        "description": "Arduino Nano avec une sonde de température DS18B20, un bouton et une LED.",
        "composants": [P("A1", "arduino_nano"), P("U1", "ds18b20"), R("R1", "4.7k"), R("R2", "330"), P("D1", "led", "Verte"), P("SW1", "bouton"), P("C1", "condensateur", "100n"),
                       P("J1", "connecteur_4", "Écran I2C")],
        "liaisons": {"5V": ["A1.5V", "U1.VDD", "R1.1", "C1.1", "J1.1"], "SONDE": ["A1.D2", "U1.DQ", "R1.2"], "BOUTON": ["A1.D3", "SW1.1"], "LED": ["A1.D5", "R2.1"], "LED_A": ["R2.2", "D1.A"],
                     "SDA": ["A1.A4", "J1.3"], "SCL": ["A1.A5", "J1.4"], "GND": ["A1.GND", "U1.GND", "D1.K", "SW1.2", "C1.2", "J1.2"]}},
}


COMMON = {"led", "capteur", "alimentation", "5v", "12v", "bouton", "commande", "prise", "tension", "sonde", "transistor"}        # présents dans trop de circuits pour décider seuls


def _roots(text):
    """Débuts de mots sans accents : « clignote » et « clignotant » se rejoignent."""
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return {w[:6] for w in re.findall(r"[a-z0-9]{2,}", plain)}


def closest(text, sure=False):
    """Modèle le plus proche de la demande, ou None. ``sure`` : seulement s'il partage un mot qui lui est propre."""
    words, common = _roots(text), _roots(" ".join(COMMON))
    score, key = max(((sum(1 if w in common else 3 for w in words & _roots(m["mots"])), k) for k, m in MODELES.items()), key=lambda x: x[0])
    return key if score >= (3 if sure else 1) else None
