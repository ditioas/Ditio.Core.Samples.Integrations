# 17 — Absences

Push absences that have already been granted in your payroll or HR system into Ditio, **in one call**.

`api/integration/absences` · scope `ditioapiv3`. Set `$BASE_URL` / `$TOKEN` first — see [`../authentication`](../authentication). Runnable C# example: [`AbsencesExample.cs`](AbsencesExample.cs).

**There is no `PUT` or `PATCH`, and none is missing.** `POST` is an upsert — push the same `externalId` again and it updates in place, returning `200` instead of `201`, so a `PUT` would be a second way to spell one operation. `PATCH` is not offered because you always hold the whole absence: partial update earns its place when a client has only a fragment, and a payroll feed has the complete record every time. (The [Employees API](../employees-v5) does have true `PATCH` — that is why you might expect one here.)


You send the identifiers you already hold — an employee number, a payroll code, a project number, a date range. Ditio resolves its own internal ids, expands the period into days, and runs the same validation an absence created in the app goes through. **You never look up a Ditio id.**

> **Auth:** every request needs a Bearer token with the `ditioapiv3` scope. Your API client must have **Administrator** access. A token with the wrong scope returns **401**, not 403 — the scope is validated as the token's audience.

> **Read-only access groups (403):** when the token resolves to a user (a user token, or a client using `UserToEmulate` / `x-session-userid`) whose access group marks the **hours** module read-only, write requests (POST/PUT/PATCH/DELETE) on this API are refused with **403 Forbidden**. Tokens that do not resolve to a company user (plain client-credential tokens) are not affected. Request and response shapes are unchanged.

## Before you start

Two ordering dependencies, not code problems:

1. **The employees must exist in Ditio**, with the same employee numbers your payroll system uses — see [`../employees-v5`](../employees-v5).
2. **The projects must exist**, if your absences are booked against projects — see [`../projects`](../projects).

Absence types need no setup: `absenceTypeCode` matches the payroll code they already carry.

## Create or update

```bash
curl -X POST "$BASE_URL/api/integration/absences" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "externalId": "884213/1/7",
    "employeeNumber": "1042",
    "absenceTypeCode": "505",
    "startDate": "2026-09-14",
    "endDate": "2026-09-18",
    "projectNumber": "6040-110",
    "hoursPerDay": 7.5,
    "comment": "Innvilget i lønnssystemet"
  }'
```

`201 Created` on the first push, `200 OK` when an existing absence was updated.

The response echoes back names as well as ids — `userName`, `absenceTypeName`, `projectName` — so you can confirm the absence landed on the person and project you meant without a second lookup.

## `externalId` is the whole contract

It is what makes a repeated push **update** rather than duplicate, and what lets you change or cancel the absence later.

> **Use an id that survives an edit.** Do not build it from the absence's own dates, employee and type. That dedupes a replayed push, but the moment the period changes in your system the key changes too — the update arrives looking like a brand new absence, and you end up with two overlapping absences instead of one corrected one.
>
> Use whatever stable id your system assigns the absence itself: a record id, a case id, the id of the leave application.

Surrounding whitespace is trimmed. Nothing else is changed — including **case**, so `ABC-1` and `abc-1` are two different absences.

## Absence types

`absenceTypeCode` matches the **payroll code the absence type already carries** — the wage type (*lønnsart*) your payroll system already uses. No translation table on your side, and nothing extra for a Ditio administrator to configure.

> **A payroll code is a rollup, not an identifier.** Ditio models finer absence types than payroll pays on — "blood donation", "dentist" and "funeral" may all export as one welfare-leave code. Where a code does not identify exactly one active type the request is **refused**, and the error lists the candidate types with their ids. Send `absenceTypeId` for those.

Sending both `absenceTypeCode` and `absenceTypeId` is fine; the id wins.

To tell sick leave, vacation and time off in lieu apart when you read absences back through the Data Extraction API, use `absenceCategory` (one of `Sick`, `Vacation`, `Leave`, `Timebank`, `BankHoliday`, `SickChild` or `Other`) on each `v1/absence-registrations` row instead of matching on the type's name. See [`../data-extraction`](../data-extraction/README.md#absence-category).

## Projects

Send one `projectNumber` — whatever number you use. Which of Ditio's fields it corresponds to (project number, external project number, external dimension) is a Ditio-side setup detail you have no way of knowing, so we match against all of them at once. If it identifies more than one project the request is refused rather than resolved, and the error says which projects and which of those numbers were involved.

In a parent / project-company structure the same number is commonly reused across project companies. If it matches in more than one, the request is rejected naming the companies — send `projectCompanyId` to say which you mean.

## Adjusting individual days

The period defines the absence: `startDate`..`endDate` is expanded to **work days**, each at `hoursPerDay`. Send `days` only for days that differ.

| Entry | Effect |
|-------|--------|
| A date the period already books | Sets that day's hours |
| A date the period skipped — a weekend inside the range | Adds that day |
| `"qty": 0` | Removes that day (the person worked) |
| A date outside `startDate`..`endDate` | Ignored |

A day is `{ "date", "qty" }` in both directions — the same shape you send comes back in `days`.

> **`days` does not replace the period.** Listing one day adjusts one day; it does not narrow the absence to that day. If the absence really is a single day, say so with `startDate` and `endDate`.

**Always check `daysQty` in the response against what you expected** — a Monday-to-Sunday absence is five days, not seven.

## Read back and cancel

```bash
curl "$BASE_URL/api/integration/absences/884213/1/7" -H "Authorization: Bearer $TOKEN"

curl -X DELETE "$BASE_URL/api/integration/absences/884213/1/7" -H "Authorization: Bearer $TOKEN"
```

`DELETE` returns `204 No Content`, or `404` if no absence is held under that id.

Only absences created through this endpoint are reachable by `externalId`. One a person registered in the app carries no `externalId`, so it cannot be found, changed or deleted by it — that falls out of the key rather than a permission check. It can still be read in the [period list](#list-absences-for-a-period).

## List absences for a period

```bash
curl "$BASE_URL/api/integration/absences?fromDate=2026-10-01&toDate=2026-10-31" -H "Authorization: Bearer $TOKEN"

curl "$BASE_URL/api/integration/absences?fromDate=2026-10-01&toDate=2026-10-31&externalOnly=true" -H "Authorization: Bearer $TOKEN"
```

Returns every absence that overlaps the period, as an array of the same objects the read-back above returns, ordered by start date. Use it to reconcile what Ditio holds against your own records.

| Parameter | |
|-----------|---|
| `fromDate` | **Required.** First day of the period, inclusive. A plain date, e.g. `2026-10-01` |
| `toDate` | **Required.** Last day of the period, inclusive. At most 92 days after `fromDate` counted inclusively — read a longer history one period at a time |
| `externalOnly` | Optional, default `false`. `true` returns only the absences pushed through this API |

Things to know:

- **All absences, by default.** An absence registered in the app or the backoffice is included too, with `externalId: null`. Those can be read here but not changed or cancelled through this API — only absences you pushed, under your `externalId`, can be. Send `externalOnly=true` to see only your own.
- **Overlap, not containment.** An absence running from 28 September to 3 October is returned for October, with all of its `days` — filter the days yourself if you only want the ones inside the period.
- **Across your structure.** When your API client is on a parent company with project companies, absences in those project companies are included. Each absence carries its `companyId`, the company it belongs to; reading, changing or cancelling it by `externalId` has to happen in that company. A project company sees only its own.
- **Deleted absences are not returned.** A cancellation removes the absence, so an `externalId` missing from a period it used to be in has either been cancelled — in Ditio or through this API — or had its dates moved outside that period. `GET /api/integration/absences/{externalId}` tells the two apart.

A missing `fromDate` or `toDate`, a date that is not a plain `yyyy-MM-dd` date, a `toDate` before `fromDate`, a period longer than 92 days, or an `externalOnly` other than `true`/`false` returns `400` with a message naming the problem.

## Days payroll has settled are frozen

A day approved for payroll or locked has been paid on, so it must come back from your push with the same date and the same hours or the push is refused. **Everything else stays editable** — the comment, the project, hours on days payroll has not reached, extending the period — with one exception for a client that emulates a user, under [Approval](#approval).

Cancelling is different: `DELETE` removes every day, so an absence with any settled day cannot be cancelled at all.

Stricter than what a person can do in Ditio, on purpose: an administrator overriding a settled day can see what they are overriding, while a feed re-pushes on a schedule and would repeat the change every run.

Handle the correction in payroll, or have the period reopened in Ditio and re-push — your `externalId` means the retry updates rather than duplicates.

## Approval

`approved: true` marks the absence approved at the moment it is **created**.

On a later push the flag is ignored **in both directions**: it cannot approve an existing absence, and omitting it cannot revoke an approval granted in Ditio. Approval belongs to Ditio once the absence exists.

**When the company forbids approving your own absence.** A company can set its payroll setup so that people may not approve their own hours or absences. If your API client emulates a user (see [Users](../users/README.md)) and the absence belongs to that user, a push that would approve their absence or change what was approved is refused with `400`: creating it with `approved: true`, adding days to an absence of theirs that is already approved (a day added by a push inherits the approval), or changing what was approved on it (an approved day left out or sent with other hours, another absence type or grade). A push that keeps the stored days of an approved absence, or that concerns someone else's absence, is not affected. A refused push stores neither the absence nor its days. To recover: for a new absence, push it without `approved`, and have a person other than its owner approve it in Ditio. A push to an absence that is already approved keeps that approval, so days it adds would be approved too, and changing its approved days, type or grade is refused: send extra days as a separate absence, or have a person other than the owner remove the approval in Ditio first, push, and approve again. The absence's project is not part of what was approved and stays editable. A `DELETE` of that person's approved absence is not refused by this setting: it approves nothing. Under the default setting nothing changes.

## What else can refuse a backdated push

Clearing the employment check does not on its own mean a backdated absence is written. The same rules apply as to an absence registered in Ditio, and two bite on the past:

- **Payroll already approved or locked** for any day in the period. Retroactive pushes hit this most often, because a leaver's final month is usually the month payroll has closed.
- **The absence itself is locked.**

Absence-type thresholds (quota per year, maximum consecutive days) are evaluated on every push.

## Full reference

The complete field list, error table, and the parent/project-company rules are in the Absences page of the integration documentation.
