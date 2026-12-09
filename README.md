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
* ✍️ **Manuella tillägg:** missade pass via en lokal kalender, och belopp (mertid, bonus, avdrag) via en tjänst.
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
**Missat pass:**
1. Skapa en kalender med integrationen *Local Calendar*.
2. Välj den som en extra kalender för jobbet under Konfigurera → Ändra ett jobb.
3. Lägg in passet i Home Assistants vanliga kalendervy.

Om samma pass senare dyker upp även i jobbkalendern räknas det bara en gång, förutsatt att start och slut är exakt lika.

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
* **Lönen kommer månaden efter:** målet gäller den månad du jobbar, och pengarna kommer på lönedagen månaden efter.
* **Detta räknas inte automatiskt:** övertid/mertid, sjuklön och jämkning. Lägg in mertid som ett manuellt belopp.
* **Skattereglerna är för 2026.** Från januari används 2026 års värden tills de uppdateras, och attributet `tax_rules_year` visar när det sker.

## Instrumentpanel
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
