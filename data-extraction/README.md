# 10 — Data extraction (out of Ditio)

The recommended way to pull data **out** of Ditio in bulk. Paginated **reporting API** on a different host **and** scope than the integration API:

- **Base:** `https://core-api.ditio.app/reporting` (test: `https://core-api.ditio.dev/reporting`)
- **Scope:** `reportingapiv1`

```bash
REPORTING_URL=https://core-api.ditio.app/reporting   # test: https://core-api.ditio.dev/reporting
TOKEN=$(curl -s -X POST $IDENTITY/connect/token \
  -d "grant_type=client_credentials" -d "client_id=YOUR_CLIENT_ID" -d "client_secret=YOUR_CLIENT_SECRET" \
  -d "scope=reportingapiv1" | jq -r '.access_token')
```

## Endpoints

| Data | Endpoint |
|------|----------|
| Projects | `GET $REPORTING_URL/v1/project` |
| Work orders (WBS) | `GET $REPORTING_URL/v1/project/work-breakdown-structure` |
| Users | `GET $REPORTING_URL/v1/user` |
| User tags (including payroll tag periods) | `GET $REPORTING_URL/v1/user-tag` — one record per tag assignment, administrators only. Tag changes don't change the user record, so sync it alongside `v1/user` and join on `companyProfileId` (= `id` in `v1/user`) or `userId` (= `identityUserId`). See [User Tags](https://docs.ditio.app/guides/user-tags/). |
| Resources (machines) | `GET $REPORTING_URL/v1/resource` |
| Checklists | `GET $REPORTING_URL/v1/checklist-registrations` (add `includeMachineChecklists=true` to include machine checklists — see [Machine checklists](https://docs.ditio.app/guides/safety-reporting/#machine-checklists)) |
| Alerts (incidents) | `GET $REPORTING_URL/v1/incident-registrations` |
| Project transactions (time) | `GET $REPORTING_URL/v1/time-registrations` |
| Crew-list passages (including open check-ins) | `GET $REPORTING_URL/v1/crew-list-registrations` |
| Machine registrations | `GET $REPORTING_URL/v1/machine-registrations` |
| Absences | `GET $REPORTING_URL/v1/absence-registrations` — each row carries `absenceCategory` (see [Absence category](#absence-category)) |
| Payroll lines | `GET $REPORTING_URL/v1/payroll-lines` (and [`/v1/payroll-lines-extended`](#payroll-lines-and-payroll-lines-extended), which adds `overtimeLines`) |
| Item lines (materials, km, machine hours) | `GET $REPORTING_URL/v1/item-registrations` — see [Item Data](https://docs.ditio.app/guides/item-data/). The Power BI template uses the text export `/v1/item-registrations/web-query` instead. |
| Images | `GET $REPORTING_URL/v1/images` |
| Machine checklists / incidents | `GET $REPORTING_URL/v1/machine-checklist-registrations`, `/v1/machine-incident-registrations` |
| Ditio Flow (locations, mass types, trips) | `GET $REPORTING_URL/v1/flow-locations`, `/v1/flow-mass-types`, `/v1/flow-trip-registrations` |

Example:

```bash
curl "$REPORTING_URL/v1/checklist-registrations" -H "Authorization: Bearer $TOKEN"
```

## Pagination

Responses are paged. When more data is available, the response includes a `continuationToken`; pass it back to fetch the next page until it is empty:

```bash
curl "$REPORTING_URL/v1/project?continuationToken=THE_TOKEN" -H "Authorization: Bearer $TOKEN"
```

Most endpoints accept date-window filters (`modifiedSince` / `modifiedBefore`, `fromDateTime` / `toDateTime`) for incremental sync. See Swagger for each endpoint's filter.

## Work order on checklist registrations

Each checklist on `v1/checklist-registrations` carries the work order it was registered against:

| Field | Meaning |
|-------|---------|
| `activityId` | Ditio id of the work order. |
| `activityNumber` | The work order's **production code** — its external id, labelled "Arbeidsordrenummer" by default and "Produksjonskode" or "WBS" for some companies. Falls back to the work order's chapter number when it has no external id. `null` when the checklist has no work order. |
| `activityName` | The work order's description. |

`v1/images` exposes the same fields on checklist-sourced rows.

> **Fixed September 2026.** `activityNumber` previously returned the work order's chapter number, or nothing at all, instead of the production code. If you built a mapping against the old values, re-sync: the endpoints map on read, so an ordinary `modifiedSince` pull returns the corrected value for historical checklists too — no backfill request needed.

## Payroll lines and payroll lines (extended)

`v1/payroll-lines` is the recommended way to pull payroll data into an accounting or payroll system: send
`ExportFilter=Approved` (the default, `All`, includes unapproved data) and follow the `continuationToken`.
Each row carries `payrollValuesAsExportLines`, ready to map to your payroll codes.
`v1/payroll-lines-extended` takes the same parameters and returns the full payroll summary — approval,
verification and lock status, the quantity breakdown and `overtimeLines` — the same summaries as the
older Integration API [`GET api/payroll-export/`](../payroll-export/README.md). Reading these endpoints
never locks data; see [`../payroll-export/README.md`](../payroll-export/README.md#locking).

Each summary carries `overtimeLines`: one entry per overtime payroll type booked on the day, instead of
just the fixed `overtime50Qty` / `overtime100Qty` fields — a company can configure any number of
overtime types.

| Field | Type | Description |
|-------|------|--------------|
| `payrollTypeId` | string | Ditio payroll type ID |
| `name` | string | Payroll type name |
| `lineType` | int | `20`, `30`, `40` = overtime levels 1/2/3. `41` = a manually registered overtime type (any number of these). |
| `overtimeType` | int | `0` = Overtime — deducted from ordinary hours. `1` = OvertimeAddition — paid on top, never deducted. |
| `sorting` | number | The type's sorting in Ditio's payroll setup |
| `qty` | number | Hours on the day, rounded to 2 decimals |

Entries are ordered by `lineType`, then `sorting`, then `name`. Existing fields are unchanged — see
[`../payroll-export/README.md`](../payroll-export/README.md#overtimelines) for the full field
description and an example payload.

## Absence category

Each row on `v1/absence-registrations`, and each entry in `absenceGroups[]` on `v1/payroll-lines-extended`, carries
`absenceCategory`: the absence type's category, one of `Sick`, `Vacation`, `Leave`, `Timebank`, `BankHoliday`, `SickChild` or `Other`. Use it to tell sick leave, vacation and
time off in lieu apart instead of matching on the absence type's name, which each company chooses itself.

- An unknown category is reported as `Other`.
- `Timebank` is time off in lieu (*avspasering*).

`absenceCategory` is `null` only in these cases:

- **`v1/absence-registrations`:** on deleted (tombstone) rows in an incremental sync (`isDeleted: true`). Every other row has a category.
- **`absenceGroups[]` on `v1/payroll-lines-extended`:** when the entry's absence type no longer exists in Ditio.
- **Rows you stored before the field existed:** an incremental sync only re-reads rows changed since your last run, so absence rows you synced before the API returned `absenceCategory` keep a null category until they change or you run one full sync. In the [`data-extraction-sync`](../data-extraction-sync/README.md) sample, set `ForceFullSync` to `true` for a single run.

```json
{ "absenceTypeCode": "S1", "absenceTypeName": "Egenmelding", "absenceCategory": "Sick", "qty": 7.5 }
```

## Generated PDFs (`pdfUrl`)

Ditio generates PDFs for checklists, alerts (incidents) and absences. Each record on these endpoints carries a `pdfUrl` — an **absolute** link to the rendered PDF:

| PDF | Endpoint | Field |
|-----|----------|-------|
| Checklist / form | `v1/checklist-registrations`, `v1/machine-checklist-registrations` | `pdfUrl` |
| Alert / incident | `v1/incident-registrations`, `v1/machine-incident-registrations` | `pdfUrl` |
| Absence | `v1/absence-registrations` | `pdfUrl` |

Combine with `modifiedSince` for incremental sync, then download each non-null `pdfUrl`:

```bash
curl -s "$REPORTING_URL/v1/checklist-registrations?ProjectId=$PROJECT_ID&modifiedSince=2026-06-01T00:00:00Z" \
  -H "Authorization: Bearer $TOKEN" \
| jq -r '.data[] | select(.pdfUrl != null) | .pdfUrl' \
| while read -r url; do curl -sL -H "Authorization: Bearer $TOKEN" -O "$url"; done
```

`pdfUrl` is `null` until the PDF has been generated (on submit/report) — skip those records and pick them up on a later sync. Checklists also expose files attached inside the checklist via `sections[].attachments[].url` and `sections[].images[].url`.

**Keeping in sync with regenerated PDFs.** A record's PDF is regenerated whenever its status changes (submitted, reported, approved, rejected), synchronously as part of that change — so the record reappears in your next `modifiedSince` pull with its `pdfUrl` already pointing at the current PDF. Sync on `modifiedSince` and re-fetch `pdfUrl` each time a record reappears.

> A generic documents extractor (`v1/documents`, arbitrary non-image files) is planned but not yet available.

**C#:** [`DataExtractionExample.cs`](DataExtractionExample.cs) — fetches the first page of each endpoint (including `v1/payroll-lines-extended`, printing its `overtimeLines`), demonstrates paging, and downloads checklist/alert/absence PDFs via `pdfUrl`.
