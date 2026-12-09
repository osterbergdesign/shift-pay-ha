# Shift Pay för Home Assistant 💸

A Home Assistant integration that reads your work shifts from calendars and works out what you've earned this month. It covers base pay, OB (unsocial hours supplements), vacation pay (semesterersättning) and Swedish tax, and tells you how many more shifts you need to reach a monthly goal. It's built for hourly jobs in Sweden.

En custom integration som läser dina arbetspass från kalendrar i Home Assistant och räknar ut vad du har tjänat hittills i månaden, efter skatt. Den räknar med OB-tillägg, semesterersättning och Skatteverkets skattetabeller. Den visar också hur många pass du behöver ta för att nå ett inkomstmål.

## Funktioner
* 🗓️ **Väljer kalendrar i gränssnittet:** en eller flera per jobb, och hur många jobb som helst.
* ⏱️ **Rätt OB minut för minut,** med inbyggda regler för två avtal:
  * **Handels Detaljhandelsavtalet:** 50/70/100 % och 13 % semesterersättning.
  * **Transport Bensin- och garageavtalet:** enkelt, dubbelt och storhelgs-OB i kronor.
  * Andra avtal kan du lägga in som egna regler.
* ☕ **Obetald rast** dras automatiskt, eller per pass med `rast 30` / `rast 12:00-12:30` i kalenderhändelsen.
* 🧾 **Skatt:** Skatteverkets tabellformel för 2026 (kolumn 1) eller fast procent. Formeln är kontrollerad mot riktiga lönebesked.
* 💰 **Hittills, prognos och förra månaden:** vad du tjänat hittills, vad hela månaden blir med inbokade pass, och vad som kommer på nästa lönedag.
* 🎯 **Inkomstmål:** sätt ett nettomål och se hur många pass till som behövs på varje jobb.
* ✍️ **Missade pass:** lägg till ett pass som jobbkalendern missat direkt från instrumentpanelen. Belopp (mertid, bonus, avdrag) läggs in via en tjänst.
* 📊 **Eget kort:** `custom:shift-pay-card` följer med integrationen och visar timmar, lön, mål och alla pass.
* 🔒 **Inga personuppgifter i koden.** Timlön, skattetabell och kalendrar fyller du i vid installationen, och de sparas bara i din Home Assistant.

## Installation via HACS
1. Gå till HACS → ⋮ → **Anpassade arkiv** (Custom repositories).
2. Lägg till `https://github.com/osterbergdesign/shift-pay-ha` med typen **Integration**.
3. Sök upp **Shift Pay** i HACS, ladda ner och starta om Home Assistant.
4. Gå till **Inställningar → Enheter och tjänster → Lägg till integration → Shift Pay**.
5. Fyll i ditt första jobb: namn, kalendrar, avtal, timlön, skatt och rast. Välj sedan **Lägg till ett jobb till** eller **Klar**.

Kräver Home Assistant 2024.12 eller senare.

Jobb kan läggas till, ändras eller tas bort senare under **Shift Pay → Konfigurera**.

## Entiteter
För varje jobb skapas följande. Exemplen gäller ett jobb som heter "Butik":

| Entitet | Visar |
|---|---|
| `sensor.butik_net_pay_this_month` | Netto för arbetade timmar hittills (pågående pass räknas fram till nu) |
| `sensor.butik_gross_pay_this_month` | Brutto hittills |
| `sensor.butik_hours_this_month` | Betalda timmar hittills (rast borträknad) |
| `sensor.butik_net_pay_projected` | Netto om du jobbar alla inbokade pass |
| `sensor.butik_net_pay_last_month` | Netto för förra månadens pass, det som kommer på nästa lönedag |
| `sensor.butik_shifts_needed_for_goal` | Hur många pass till på det här jobbet som behövs för målet |

Gemensamt för alla jobb:

| Entitet | Visar |
|---|---|
| `sensor.shift_pay_total_…` | Summor för alla jobb |
| `number.shift_pay_monthly_net_goal` | Ditt nettomål för månaden. Ändras direkt på instrumentpanelen. |
| `sensor.shift_pay_goal_remaining` | Hur mycket netto som saknas efter inbokade pass |

Attributen på netto-sensorerna visar hur siffran räknats fram, så att du kan jämföra med lönebeskedet:
* grundlön, OB per nivå, semesterersättning och skatt
* en lista med alla pass
* tillägg du lagt in manuellt
* eventuella varningar

## Missade pass och manuella belopp
**Missat pass:** tryck på **Lägg till pass** i kortet, eller anropa tjänsten:

```yaml
action: shift_pay.add_shift
data:
  job: Butik
  date: "2026-12-04"
  start: "17:00"
  end: "22:30"        # före start = slutar efter midnatt
  break: 30           # minuter obetald rast; utelämna för jobbets regler, 0 = ingen rast
  description: Hoppade in för en kollega
```

Passet räknas precis som ett kalenderpass, med OB, rast, semesterersättning och skatt. Det sparas i Home Assistant (`.storage/shift_pay.adjustments`). Om samma pass senare dyker upp i jobbkalendern, med exakt samma start och slut, räknas det bara en gång, och kortet visar att din kopia kan tas bort. Ta bort ett pass med papperskorgen i kortet eller `shift_pay.remove_shift` (id:t står i attributet `manual_shifts`).

Det går fortfarande att använda en kalender från *Local Calendar* som extra kalender för jobbet, om du hellre vill det.

**Belopp** som kalendern inte kan visa:

```yaml
action: shift_pay.add_adjustment
data:
  job: Butik
  date: "2026-12-04"
  amount: 500            # brutto i kronor, negativt för avdrag
  description: Mertidstillägg
  vacation_pay: true     # ger även semesterersättning
```

Ta bort ett belopp med `shift_pay.remove_adjustment`. Id:t står i attributen.

## Bra att veta
* **Två arbetsgivare som båda drar enligt skattetabell** drar tillsammans för lite skatt, eftersom båda ger dig grundavdrag och jobbskatteavdrag. Netto-sensorerna för totalen visar då `possible_underwithholding`, alltså ungefär hur mycket du kan få betala tillbaka per månad.
* **Lönen kommer månaden efter:** målet gäller den period du jobbar, och pengarna kommer på lönedagen månaden efter. Ställ in två saker per jobb:
  * **Löneperioden börjar dag:** första dagen som lönebeskedet täcker, inte lönedagen. 1 om perioden är en kalendermånad (december jobbas, betalas i januari).
  * **Lönedag:** dagen lönen kommer månaden efter perioden (standard 25). Faller den på en helg, helgdag, julafton, nyårsafton eller midsommarafton räknas vardagen före.
  * Skatten dras med skattetabellen för lönedagens år, så decemberpass som betalas i januari skattas med det nya årets tabell. Attributet `payday` visar datumet.
* **Detta räknas inte automatiskt:** övertid/mertid, sjuklön och jämkning. Lägg in mertid som ett manuellt belopp.
* **Skattereglerna är för 2026.** Från januari används 2026 års värden tills de uppdateras, och attributet `tax_rules_year` visar när det sker.

## Instrumentpanel
Kortet laddas automatiskt av integrationen, så du behöver inte lägga till någon resurs:

```yaml
type: custom:shift-pay-card
title: Lön          # valfritt: stor rubrik ovanför kortet, bra på mobilen
```

Det visar hur mycket du har jobbat och tjänat hittills, vad alla inbokade pass ger, hur mycket som saknas till målet och hur många pass till som behövs. Tryck på målet för att ändra det. Passen listas som kommande och jobbade, och de du lagt till själv kan tas bort.

Med pilarna högst upp bläddrar du mellan löneperioder: förra perioden (märkt *Nästa lönedag* tills den är utbetald), tidigare månader och kommande. För varje period visas timmar, brutto, skatt och netto, lönedagen och alla pass. **Lägg till pass** föreslår då ett datum i den perioden, och *Lägg till & nästa* låter dig lägga in flera pass i rad.

Samma siffror finns som tjänst:

```yaml
action: shift_pay.get_period
data:
  offset: -1      # 0 = nuvarande period, -1 = förra (nästa lönedag), 1 = nästa
response_variable: lon
```

Eller med vanliga kort:

```yaml
type: entities
title: Lön den här månaden
entities:
  - entity: number.shift_pay_monthly_net_goal
    name: Mål (netto)
  - entity: sensor.shift_pay_goal_remaining
    name: Saknas
  - entity: sensor.shift_pay_total_net_pay_this_month
    name: Netto hittills
  - entity: sensor.shift_pay_total_net_pay_projected
    name: Netto med alla inbokade pass
  - entity: sensor.shift_pay_total_net_pay_last_month
    name: Kommer på lönedagen
```
