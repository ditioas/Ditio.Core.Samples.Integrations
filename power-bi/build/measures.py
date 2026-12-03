"""DAX measures of the Ditio Power BI template, hosted in the Målinger table.

Each measure: (name, display folder, DAX, format string, description). Measures refer to
tables and columns by their Norwegian labels; the build checks every reference exists.
"""

HOURS = "#,0.0"
COUNT = "#,0"
PERCENT = "0.0 %"
AMOUNT = "#,0"
DATETIME = "dd.MM.yyyy HH:mm"
DATE = "dd.MM.yyyy"


def _per_table(tables, expression_for):
    """SWITCH over Datakilder[Tabell], one branch per table that has a value."""
    branches = [f'"{t["name"]}", {expression_for(t)}' for t in tables if expression_for(t)]
    return "SWITCH(SELECTEDVALUE('Datakilder'[Tabell]),\n    " + ",\n    ".join(branches) + "\n)"


def _earliest_or_latest(tables, label_of, function):
    """MIN/MAX of the date key over every registration table (blank tables are skipped)."""
    values = ", ".join(f"{function}('{t['name']}'[{label_of(t, 'dateKey')}])" for t in tables if "date_key" in t)
    return f"{function}X({{{values}}}, [Value])"


def build_measures(tables, label_of):
    """tables: every data table (spec dicts); label_of(table, api): the column's label."""

    def row_count(table):
        # + 0 so an empty table shows 0 instead of disappearing from the list.
        return f"COUNTROWS('{table['name']}') + 0"

    def last_modified(table):
        if any(api == "modifiedDateTime" for api, _, _ in table["columns"]):
            return f"MAX('{table['name']}'[{label_of(table, 'modifiedDateTime')}])"
        return None

    return [
        # --- Timer
        ("Timer totalt", "Timer", "SUM('Timeføringer'[Timer netto])", HOURS,
         "Alle registrerte timer: personer, maskiner og kjøretøy."),
        ("Persontimer", "Timer", "CALCULATE([Timer totalt], 'Ressurser'[Ressursgruppe] = \"Person\")", HOURS,
         "Timer registrert på personer."),
        ("Maskintimer", "Timer", "CALCULATE([Timer totalt], 'Ressurser'[Ressursgruppe] = \"Maskin\")", HOURS,
         "Timer registrert på maskiner."),
        ("Kjøretøytimer", "Timer", "CALCULATE([Timer totalt], 'Ressurser'[Ressursgruppe] = \"Kjøretøy\")", HOURS,
         "Timer registrert på kjøretøy."),
        ("Godkjente timer", "Timer", "CALCULATE([Timer totalt], 'Timeføringer'[Godkjent] = TRUE())", HOURS,
         "Timer som er godkjent."),
        ("Andel godkjent", "Timer", "DIVIDE([Godkjente timer], [Timer totalt])", PERCENT,
         "Godkjente timer delt på alle timer."),
        ("Ikke godkjente timer", "Timer", "CALCULATE([Timer totalt], 'Timeføringer'[Godkjent] = FALSE())", HOURS,
         "Timer som venter på godkjenning."),
        ("Ikke godkjent over 14 dager", "Timer",
         "CALCULATE([Ikke godkjente timer], 'Timeføringer'[Arbeidsdato] < TODAY() - 14)", HOURS,
         "Timer som ikke er godkjent, med arbeidsdato mer enn 14 dager tilbake."),
        ("Lønnsgodkjente timer", "Timer", "CALCULATE([Timer totalt], 'Timeføringer'[Lønnsgodkjent] = TRUE())", HOURS,
         "Timer som er godkjent for lønn."),
        ("Andel lønnsgodkjent", "Timer", "DIVIDE([Lønnsgodkjente timer], [Timer totalt])", PERCENT,
         "Lønnsgodkjente timer delt på alle timer."),
        ("Antall personer", "Timer",
         "CALCULATE(DISTINCTCOUNT('Timeføringer'[Bruker-id]), 'Ressurser'[Ressursgruppe] = \"Person\")", COUNT,
         "Personer med timer i perioden."),
        ("Låste timer", "Timer", "CALCULATE([Timer totalt], 'Timeføringer'[Låst] = TRUE())", HOURS,
         "Timer som er låst."),
        # The four age buckets add up to [Ikke godkjente timer]. Age is measured from today when the
        # report is viewed, not when it was refreshed, so frozen partitions don't hold stale ages.
        ("Ikke godkjent 0–7 dager", "Timer",
         "CALCULATE([Ikke godkjente timer], 'Timeføringer'[Arbeidsdato] >= TODAY() - 7)", HOURS,
         "Timer som ikke er godkjent, med arbeidsdato de siste 7 dagene (eller fram i tid)."),
        ("Ikke godkjent 8–14 dager", "Timer",
         "CALCULATE([Ikke godkjente timer], 'Timeføringer'[Arbeidsdato] < TODAY() - 7, "
         "'Timeføringer'[Arbeidsdato] >= TODAY() - 14)", HOURS,
         "Timer som ikke er godkjent, med arbeidsdato 8–14 dager tilbake."),
        ("Ikke godkjent 15–30 dager", "Timer",
         "CALCULATE([Ikke godkjente timer], 'Timeføringer'[Arbeidsdato] < TODAY() - 14, "
         "'Timeføringer'[Arbeidsdato] >= TODAY() - 30)", HOURS,
         "Timer som ikke er godkjent, med arbeidsdato 15–30 dager tilbake."),
        ("Ikke godkjent over 30 dager", "Timer",
         "CALCULATE([Ikke godkjente timer], 'Timeføringer'[Arbeidsdato] < TODAY() - 30)", HOURS,
         "Timer som ikke er godkjent, med arbeidsdato mer enn 30 dager tilbake."),
        ("Median godkjenningstid (dager)", "Timer",
         "MEDIANX(\n"
         "    FILTER('Timeføringer', 'Timeføringer'[Godkjent] = TRUE() && NOT ISBLANK('Timeføringer'[Godkjent dato])),\n"
         "    INT('Timeføringer'[Godkjent dato] - 'Timeføringer'[Arbeidsdato])\n"
         ")", "#,0",
         "Median antall dager fra arbeidsdato til godkjenning, per godkjent timeføring."),
        # --- Maskiner
        ("Timer maskinregistreringer", "Maskiner", "SUM('Maskinregistreringer'[Timer])", HOURS,
         "Timer fra maskinregistreringer (eget skjema, ikke timeføringer)."),
        ("Aktive maskiner", "Maskiner",
         "CALCULATE(DISTINCTCOUNT('Timeføringer'[Ressurs-id]), 'Ressurser'[Ressursgruppe] IN {\"Maskin\", \"Kjøretøy\"})",
         COUNT, "Maskiner og kjøretøy med timer i perioden."),
        ("Timer per aktiv maskin", "Maskiner", "DIVIDE([Maskintimer] + [Kjøretøytimer], [Aktive maskiner])", HOURS,
         "Maskin- og kjøretøytimer delt på antall aktive maskiner."),
        ("Maskin- og kjøretøytimer", "Maskiner", "[Maskintimer] + [Kjøretøytimer]", HOURS,
         "Timer registrert på maskiner og kjøretøy."),
        ("Aktive maskindager", "Maskiner",
         "CALCULATE(\n"
         "    COUNTROWS(SUMMARIZE('Timeføringer', 'Timeføringer'[Ressurs-id], 'Timeføringer'[Dato])),\n"
         "    'Ressurser'[Ressursgruppe] IN {\"Maskin\", \"Kjøretøy\"}\n"
         ")", COUNT,
         "Antall kombinasjoner av maskin (eller kjøretøy) og dag med timer."),
        ("Timer per aktiv maskindag", "Maskiner", "DIVIDE([Maskin- og kjøretøytimer], [Aktive maskindager])", HOURS,
         "Maskin- og kjøretøytimer delt på aktive maskindager. Erstatter utnyttelsesgrad, som krever "
         "tilgjengelige timer Ditio ikke har."),
        ("Siste timeføring", "Maskiner",
         "CALCULATE(MAX('Timeføringer'[Arbeidsdato]), 'Ressurser'[Ressursgruppe] IN {\"Maskin\", \"Kjøretøy\"})", DATE,
         "Siste arbeidsdato med timer på en maskin eller et kjøretøy. Per maskin viser den maskiner som har stått stille."),
        # --- Fravær
        ("Fraværstimer", "Fravær", "SUM('Fravær'[Timer])", HOURS, "Fravær i timer."),
        ("Fraværsdager", "Fravær", "COUNTROWS('Fravær')", COUNT, "Antall fraværsdager (én rad per person per dag)."),
        ("Godkjente fraværstimer", "Fravær", "CALCULATE([Fraværstimer], 'Fravær'[Godkjent] = TRUE())", HOURS,
         "Fravær i timer som er godkjent."),
        ("Sykefraværstimer", "Fravær", "CALCULATE([Fraværstimer], 'Fravær'[Fraværsgruppe] = \"Sykefravær\")", HOURS,
         "Fravær i timer med fraværsgruppe Sykefravær (egen- og sykemelding). Sykt barn er ikke med."),
        ("Timer sykt barn", "Fravær", "CALCULATE([Fraværstimer], 'Fravær'[Fraværsgruppe] = \"Sykt barn\")", HOURS,
         "Fravær i timer med fraværsgruppe Sykt barn."),
        ("Andel sykefravær av fravær", "Fravær", "DIVIDE([Sykefraværstimer], [Fraværstimer])", PERCENT,
         "Sykefraværstimer delt på alt fravær."),
        # NAV: lost working time / agreed working time. Ordinary hours plus all absence from the payroll
        # summary is the closest denominator the data has (no position % per employee). The payroll
        # summary has no project, so the project filter is removed from both sides: sick leave is a
        # company figure, not a project one.
        ("Sykefravær %", "Fravær",
         "CALCULATE(\n"
         "    DIVIDE(\n"
         "        [Sykefraværstimer],\n"
         "        IF([Lønnsdager] > 0, [Normaltimer] + SUM('Lønn per dag'[Fravær totalt]), [Persontimer] + [Fraværstimer])\n"
         "    ),\n"
         "    REMOVEFILTERS('Prosjekter')\n"
         ")", PERCENT,
         "Omtrentlig sykefravær: sykefraværstimer delt på normaltid pluss alt fravær fra lønnsgrunnlaget. Uten "
         "lønnsgrunnlag brukes persontimer pluss fraværstimer. Påvirkes ikke av prosjektvalg. Bygger på "
         "fraværstypenes kategori i Ditio (se Fraværsgruppe)."),
        # Ends at the last day with data, so it is not blank on an unfiltered card (the Dato table runs to the
        # end of next year) and the line stops at the last month with data.
        ("Sykefravær % siste 12 mnd", "Fravær",
         "VAR LastDataDay = CALCULATE([Data til], REMOVEFILTERS('Dato'))\n"
         "VAR LastDay = MIN(MAX('Dato'[Dato]), LastDataDay)\n"
         "RETURN\n"
         "    IF(\n"
         "        NOT ISBLANK(LastDataDay) && MIN('Dato'[Dato]) <= LastDataDay,\n"
         "        CALCULATE([Sykefravær %], DATESINPERIOD('Dato'[Dato], LastDay, -12, MONTH))\n"
         "    )", PERCENT,
         "Sykefravær % for de 12 månedene fram til siste dag i utvalget, eller siste dag med data hvis den er "
         "tidligere. Jevner ut sesong og små team."),
        # --- Lønn og overtid
        ("Lønnsdager", "Lønn og overtid", "COUNTROWS('Lønn per dag')", COUNT,
         "Antall ansatt-dager i lønnsgrunnlaget."),
        ("Timer arbeidet (lønn)", "Lønn og overtid", "SUM('Lønn per dag'[Timer arbeidet])", HOURS,
         "Arbeidede timer i lønnsgrunnlaget, med overtid og timebank, uten fravær."),
        ("Normaltimer", "Lønn og overtid", "SUM('Lønn per dag'[Normaltid])", HOURS,
         "Ordinære timer: arbeidede timer minus overtid og timebank."),
        ("Overtidstimer 50 %", "Lønn og overtid", "SUM('Lønn per dag'[Overtid 50 %])", HOURS, "Timer med 50 % overtid."),
        ("Overtidstimer 100 %", "Lønn og overtid", "SUM('Lønn per dag'[Overtid 100 %])", HOURS, "Timer med 100 % overtid."),
        ("Overtidstimer", "Lønn og overtid", "[Overtidstimer 50 %] + [Overtidstimer 100 %]", HOURS,
         "Overtid 50 % og 100 %. Andre overtidstyper er ikke med."),
        ("Overtidsandel", "Lønn og overtid", "DIVIDE([Overtidstimer], [Timer arbeidet (lønn)])", PERCENT,
         "Overtidstimer delt på arbeidede timer."),
        ("Timer til timebank", "Lønn og overtid", "SUM('Lønn per dag'[Til timebank])", HOURS,
         "Timer satt inn i timebanken."),
        ("Avspasering", "Lønn og overtid",
         "CALCULATE([Fraværstimer], 'Fravær'[Fraværsgruppe] = \"Avspasering\", REMOVEFILTERS('Prosjekter'))", HOURS,
         "Fravær i timer med fraværsgruppe Avspasering: uttak fra timebanken. Påvirkes ikke av prosjektvalg, "
         "som timebanken."),
        ("Lønnstimer verifisert", "Lønn og overtid", "SUM('Lønn per dag'[Verifisert (timer)])", HOURS,
         "Timer og fravær godkjent av leder, også på dager der ikke alt er godkjent. Inneholder fravær, så den "
         "kan være høyere enn arbeidede timer."),
        ("Lønnstimer lønnsgodkjent", "Lønn og overtid", "SUM('Lønn per dag'[Lønnsgodkjent (timer)])", HOURS,
         "Arbeidede timer på dager som er godkjent for lønn."),
        ("Lønnstimer låst", "Lønn og overtid", "SUM('Lønn per dag'[Låst (timer)])", HOURS,
         "Arbeidede timer på dager som er låst (sendt til lønn)."),
        # --- HMS og kvalitet
        ("Antall varsler", "HMS og kvalitet", "COUNTROWS('Varsler')", COUNT, "Alle varsler."),
        ("Åpne varsler", "HMS og kvalitet",
         "CALCULATE([Antall varsler], 'Varsler'[Status] IN {\"Åpen\", \"Pågår\"})", COUNT,
         "Varsler som ikke er lukket."),
        ("HMS-varsler", "HMS og kvalitet", "CALCULATE([Antall varsler], 'Varsler'[Hovedtype] = \"HMS\")", COUNT,
         "Varsler med hovedtype HMS."),
        ("Varsler per 100 000 persontimer", "HMS og kvalitet",
         "DIVIDE([Antall varsler], [Persontimer]) * 100000", "#,0.0",
         "Rapporteringsrate: varsler per 100 000 registrerte persontimer."),
        ("HMS-varsler per 100 000 persontimer", "HMS og kvalitet",
         "DIVIDE([HMS-varsler], [Persontimer]) * 100000", "#,0.0",
         "HMS-varsler per 100 000 registrerte persontimer. Ikke det samme som H1/H2, som krever fraværsskader."),
        ("Antall sjekklister", "HMS og kvalitet", "COUNTROWS('Sjekklister')", COUNT, "Alle sjekklister."),
        ("Sjekklister med avvik", "HMS og kvalitet",
         "CALCULATE([Antall sjekklister], 'Sjekklister'[Har avvik] = TRUE())", COUNT, "Sjekklister med minst ett avvik."),
        ("Avviksandel sjekklister", "HMS og kvalitet", "DIVIDE([Sjekklister med avvik], [Antall sjekklister])", PERCENT,
         "Sjekklister med avvik delt på alle sjekklister."),
        # --- Massetransport
        ("Antall turer", "Massetransport", "COUNTROWS('Massetransport')", COUNT, "Antall turer."),
        ("Mengde tonn", "Massetransport",
         "CALCULATE(SUM('Massetransport'[Mengde]), 'Massetransport'[Enhet] = \"tonn\")", "#,0.0",
         "Mengde på turer registrert i tonn."),
        ("Mengde m³", "Massetransport",
         "CALCULATE(SUM('Massetransport'[Mengde]), 'Massetransport'[Enhet] = \"m³\")", "#,0.0",
         "Mengde på turer registrert i m³."),
        ("Mengde i valgt enhet", "Massetransport",
         "IF(HASONEVALUE('Massetransport'[Enhet]), SUM('Massetransport'[Mengde]))", "#,0.0",
         "Mengde når bare én enhet er valgt. Tom når tonn og m³ er blandet, så de aldri summeres sammen."),
        ("Turer per dag", "Massetransport",
         "DIVIDE([Antall turer], DISTINCTCOUNTNOBLANK('Massetransport'[Dato]))", "#,0.0",
         "Antall turer delt på antall dager med turer."),
        ("Snitt syklustid (min)", "Massetransport",
         "DIVIDE(AVERAGE('Massetransport'[Syklustid (sek)]), 60)", "#,0.0",
         "Gjennomsnittlig syklustid per tur i minutter."),
        # --- Varer
        ("Antall varetransaksjoner", "Varer", "COUNTROWS('Varetransaksjoner')", COUNT, "Alle varetransaksjoner."),
        ("Varebeløp", "Varer", "SUM('Varetransaksjoner'[Beløp])", AMOUNT, "Beløp på varetransaksjoner."),
        ("Varekost", "Varer", "SUM('Varetransaksjoner'[Kost])", AMOUNT, "Kost på varetransaksjoner."),
        # --- Økonomi
        ("Kostbeløp", "Økonomi", "SUM('Timeføringer'[Kost])", AMOUNT, "Kost på timeføringer (mann og maskin)."),
        ("Salgsbeløp", "Økonomi", "SUM('Timeføringer'[Beløp])", AMOUNT, "Salgsbeløp på timeføringer."),
        ("Dekningsbidrag", "Økonomi", "[Salgsbeløp] - [Kostbeløp]", AMOUNT, "Salgsbeløp minus kostbeløp."),
        ("Dekningsgrad", "Økonomi", "DIVIDE([Dekningsbidrag], [Salgsbeløp])", PERCENT,
         "Dekningsbidrag delt på salgsbeløp."),
        ("Andel timer med kost", "Økonomi",
         "DIVIDE(CALCULATE([Timer totalt], 'Timeføringer'[Kost] > 0), [Timer totalt])", PERCENT,
         "Hvor stor del av timene som har kostpris. Lav andel betyr at kost- og marginstall er ufullstendige."),
        ("Andel timer med salgspris", "Økonomi",
         "DIVIDE(CALCULATE([Timer totalt], 'Timeføringer'[Beløp] > 0), [Timer totalt])", PERCENT,
         "Hvor stor del av timene som har salgspris."),
        # --- Datagrunnlag
        ("Rader", "Datagrunnlag", _per_table(tables, row_count), COUNT,
         "Antall rader lastet i tabellen. Brukes i tabellen over datakilder."),
        ("Sist endret i data", "Datagrunnlag", _per_table(tables, last_modified), DATETIME,
         "Nyeste endring i tabellens data. Viser hvor ferske dataene er."),
        ("Data fra", "Datagrunnlag", _earliest_or_latest(tables, label_of, "MIN"), DATE,
         "Første dag med registreringer i dataene som er lastet."),
        ("Data til", "Datagrunnlag", _earliest_or_latest(tables, label_of, "MAX"), DATE,
         "Siste dag med registreringer i dataene som er lastet."),
        ("Sist oppdatert (UTC)", "Datagrunnlag", "MAX('Datagrunnlag'[Oppdatert (UTC)])", DATETIME,
         "Når dataene sist ble hentet fra Ditio."),
    ]
