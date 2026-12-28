# Sacoa Display Lock v3

Testversie voor vloer 1 met een XIAO ESP32-C3 en Sacoa Spark Output B.
De bestaande firmware v1/v2 en het bestaande Windows-script blijven ongewijzigd.

## Installatie

1. Bewaar de huidige firmware en het huidige Windows-script als terugvaloptie.
2. Selecteer in Arduino IDE hetzelfde XIAO ESP32-C3-board en dezelfde werkende USB/serial-instellingen als bij v1. Maak een aparte sketch en plak de volledige inhoud van `sacoa_serial_trigger_esp32_v3.cpp` in het .ino-bestand. Upload naar de ESP32. D1 is GPIO3 op de XIAO; de bestaande aansluiting blijft hetzelfde.
3. Kopieer `sacoa_overlay_lock_v3.py` naar de Windows-pc. Controleer `COM_PORT` (standaard COM10), baudrate 9600 en de bestaande lokale instellingen voor scherm, speeltijd en service-PIN. Installeer zo nodig `pillow` en `pyserial`.
4. Stop eerst het oude script (ook de geplande taak, indien die het opnieuw start). Sluit Arduino Serial Monitor; maar één programma mag de COM-poort gebruiken. Start met `python sacoa_overlay_lock_v3.py` voor de test. Bij succes kan Taakplanner naar de nieuwe bestandsnaam verwijzen en weer met pythonw starten.
5. Test buiten openingstijd, zonder echte klantbetalingen tijdens de test. Herhaal meerdere geautoriseerde testscans, inclusief na tien seconden, na USB-herverbinding en na herstart. Laat de vloer daarnaast langere tijd in bedrijf zonder scans om valse triggers te controleren. Houd een terugvaloptie gereed.

Gebruik de nieuwe firmware en het nieuwe PC-script samen: de oude seriële parser kan bij gemengde status- en triggerberichten berichten verliezen.

## Detectie

- Actief LOW via een spanningsvrij contact tussen D1 en GND.
- Minimaal 10 ms gemeten stabiel LOW; de ingang wordt ongeveer iedere 1 ms gelezen.
- Na een trigger is 20 ms stabiel HIGH nodig voor een nieuwe trigger; geen extra firmware-cooldown.
- Bij een LOW tijdens opstarten wordt niet ontgrendeld totdat de ingang stabiel HIGH is geweest.
- Het seriële commando blijft exact `TRIGGER\r\n`. De PC behoudt de bestaande debounce van 1 seconde en de speeltijd van 240 seconden.
- Optionele statusregel ongeveer iedere tien seconden als verzendruimte beschikbaar is. De PC waarschuwt na 35 seconden zonder status.

De filterwaarden zijn een startpunt, geen gegarandeerde oplossing voor alle ruis. Controleer de daadwerkelijk ingestelde en gemeten Sacoa-pulsduur; een stabiele ruispuls van minimaal 10 ms kan nog altijd een trigger veroorzaken. Door polling kan een puls net op de grens gemist worden. De firmware gebruikt geen ontvangstbevestiging: een verloren USB-bericht wordt niet automatisch opnieuw verstuurd.

## Diagnose

Logbestand: `%LOCALAPPDATA%\SacoaDisplayLock\display-lock-v3.log` (rotatie bij 1 MB, 3 backups).

| Log | Betekenis |
| --- | --- |
| `Serieel verbonden` | COM-poort geopend, nog geen bewijs dat ESP32 werkt. |
| `STATUS v3 raw=HIGH armed=1 triggers=... rejected=...` | Contact open / gereed; counters sinds boot. |
| `raw=LOW armed=0` blijft staan | Contact blijft gesloten of de ingang is vast LOW. |
| `rejected` loopt op | Afgebroken korte LOW-pulsen terwijl de ingang gereed is. |
| `triggers` loopt op zonder `TRIGGER ontvangen` | Firmware heeft een triggerpoging geregistreerd; onderzoek USB/serieel transport. |
| `TRIGGER ontvangen` maar niet verwerkt | Controleer PC-debounce en UI/log. |
| `TRIGGER verwerkt` | Windows heeft de ontgrendeling aangeroepen. |
| Geen status / verbindingsfouten | Controleer USB-kabel, COM-poort, firmware en voeding. |

Als bij een testscan noch de trigger- noch de reject-teller verandert, controleer Output B, bekabeling en werkelijke puls aan de ingang; dat bewijst niet automatisch dat de ESP32 defect is.

## Hardware

Gebruik uitsluitend het geïsoleerde droogcontact van Output B, geen externe spanning. Bij ruis: controleer aansluitingen, gebruik een kort getwist paar (D1 en GND), houd dit uit de buurt van motor- en voedingskabels; overweeg als aparte test een 4,7 kΩ pull-up van D1 naar 3V3 dicht bij de ESP32. Schakel apparatuur spanningsloos voordat je aansluitingen wijzigt. Meet de pulsvorm indien problemen blijven. Een ESP32-C6 met aparte USB-UART-bridge kan USB-problemen helpen isoleren maar is niet per definitie beter bestand tegen ruis op de GPIO.

## Reproduceerbare tests

Vanaf de repo-root op een computer met g++ en Python inclusief tkinter:
```sh
g++ -std=c++17 -Wall -Wextra -Werror -I SacoaDisplayLock/tests/stubs SacoaDisplayLock/tests/test_trigger_v3.cpp -o /tmp/display-lock-v3-test
/tmp/display-lock-v3-test
python -m unittest discover -s SacoaDisplayLock/tests -p 'test_serial_v3.py' -v
```

De hosttests compileren de echte firmwarebron met een gesimuleerde Arduino-interface. De Python-tests controleren de regelparser en de ontgrendel-/timerlogica met mocks. Ze vervangen geen compilatie met de ESP32 Arduino-core of fysieke Windows-/Sacoa-test.
