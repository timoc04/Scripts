# Sacoa Display Lock v3

Firmware voor de Seeed Studio XIAO ESP32-C3, gebaseerd op v1.
Het bestaande Windows-programma `sacoa_overlay_lock.py` blijft ongewijzigd.

- D1 met `INPUT_PULLUP`, hetzelfde spanningsvrije Sacoa-contact als bij v1.
- 9600 baud en uitsluitend het bericht `TRIGGER` met regeleinde.
- Dezelfde debounce van 150 ms als v1.
- Nieuw: een LOW-puls moet minimaal 50 ms aaneengesloten worden waargenomen.
- Geen extra cooldown, vrijgavetijd, statusberichten of logging.

Selecteer hetzelfde XIAO-board en dezelfde USB-instellingen als bij v1 in Arduino IDE.
Upload de inhoud van `sacoa_serial_trigger_esp32_v3.cpp` als aparte sketch. Gebruik het
bestaande Windows-programma en de bestaande COM-poort. Test eerst buiten openingstijd
met geautoriseerde testscans en controleer ook op ongewenste ontgrendelingen.

De 50 ms-filter is een startwaarde: kortere echte pulsen kunnen worden gemist en
langere ruispulsen kunnen nog steeds worden geaccepteerd. De daadwerkelijke Sacoa-puls
en USB-verbinding moeten op locatie worden getest.
