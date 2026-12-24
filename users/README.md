# 05 — Users (v4)

`api/v4/integration/users` · scope `ditioapiv3`. Manage employee accounts; matched by `employeeNumber`. Set `$BASE_URL` / `$TOKEN` — see [`../authentication`](../authentication).

> **New integrations should prefer the v5 Employees API** ([`../employees-v5`](../employees-v5)). v4 remains available but gets no new features.

## Authorization

The rules below describe the Core API contract.

Every v4 Users endpoint requires an Administrator or a Ditio SysOp. API clients use
their resolved company administrator or emulated user; other signed-in users receive `403`.
`POST /scim` is reserved for Ditio's SysOp SCIM service.

Except for SysOps, requests can act on the caller's own company or a company in a
structure that the caller's company heads. A subsidiary cannot reach its parent or
siblings. API clients that do not emulate a user can send `x-company-id` to act
for an allowed company; the selected company determines their reach. Clients that
emulate a user keep that user's company and permissions instead.

For callers without SysOp access:

- Company-selection checks reject an out-of-scope `companyId` or `projectCompanyId`
  with `403`. PUT checks the identity and resolved profile first, so it can return
  `404` before reaching the company check.
- A missing or out-of-scope company profile ID or identity ID receives `404`.
- PUT and PATCH check the stored profile and any company or profile destination
  changed by the request body. An unchanged linked subcontractor company can remain.
- Employee-number lookup searches the caller's company structure, then checks the
  selected profile's company. An out-of-scope selected profile receives `404`; a
  number with no matching profile receives `400`.
- An unfiltered list includes the main company and its subsidiaries for a caller
  acting as the structure's main company; other callers get only their own company.
- DELETE targets the identity's profiles in the caller's own company and its
  project companies, never a subsidiary's, and a subsidiary's call never targets
  the parent's. Called as a project company, it targets the company the project
  company belongs to and all of that company's project companies. It receives
  `403` before deletion if any targeted profile is outside the caller's reach; it
  does not skip those profiles and partially delete only the permitted ones.

Phone-number changes update the shared sign-in identity and every profile that
uses it, including profiles in other companies.

## Create

```bash
curl -X POST $BASE_URL/api/v4/integration/users \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{
    "companyId": "YOUR_COMPANY_ID",
    "employeeNumber": "1042",
    "firstName": "Ola", "lastName": "Nordmann",
    "mobileWork": "+4798765432",
    "birthDate": "1990-05-15",
    "employmentStartDate": "2025-03-01",
    "workTitle": "Machine Operator", "department": "Construction"
  }'
```

Required: `companyId`, `employeeNumber`, `firstName`, `lastName`, `mobileWork`, `birthDate`, `employmentStartDate`. Save `identityId` + `companyProfileId` from the response.

## Look up

```bash
curl $BASE_URL/api/v4/integration/users                                 -H "Authorization: Bearer $TOKEN"   # all
curl "$BASE_URL/api/v4/integration/users?changedSince=2025-03-04T00:00:00Z" -H "Authorization: Bearer $TOKEN"   # delta sync
curl $BASE_URL/api/v4/integration/users/by-employee-number/1042         -H "Authorization: Bearer $TOKEN"
```

## Update / disable

```bash
# PATCH uses companyProfileId in the URL
curl -X PATCH $BASE_URL/api/v4/integration/users/{companyProfileId} -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{ "workTitle": "Project Manager" }'

# Prefer disabling over deleting when someone leaves
curl -X PATCH $BASE_URL/api/v4/integration/users/disable/{companyProfileId} -H "Authorization: Bearer $TOKEN"
curl -X PATCH $BASE_URL/api/v4/integration/users/enable/{companyProfileId}  -H "Authorization: Bearer $TOKEN"
```

**Prefer PATCH for routine updates.** Both `PUT /users/{identityId}` and
`PATCH /users/{companyProfileId}` merge supplied fields onto the stored user;
omitted fields are not cleared by that merge. PUT still validates its required
fields, while PATCH needs no full user body.

| Body field | PUT | PATCH |
|---|---|---|
| Omitted | Retained in the merged user | Retained in the merged user |
| Explicit `null` | Applied, subject to validation and service rules | Ignored |

Both pass the merged user through the normal business save. Derived profile and
employment updates and shared sign-in identity changes can still affect values
beyond the fields you sent; omission does not isolate those effects.

PUT and DELETE use the **identityId**, which must be URL-encoded (`auth0|abc` →
`auth0%7Cabc`). PATCH uses **companyProfileId**.

## Delete

```bash
# Ask first: 200 with { "isDeletable": false, "validationErrors": ["..."] } when something stops the delete,
# and 403 or 404 where DELETE would answer that
curl "$BASE_URL/api/v4/integration/users/is-identity-deletable/{urlEncodedIdentityId}" -H "Authorization: Bearer $TOKEN"

curl -X DELETE "$BASE_URL/api/v4/integration/users/{urlEncodedIdentityId}" -H "Authorization: Bearer $TOKEN"
```

A person with registered hours, items, alerts or mass transport trips in your company or its project companies cannot be deleted, also when the hours are on another company's project. DELETE then returns `400` and removes nothing. Disable the person's profiles instead; that takes the `companyProfileId` of each.

Deletion returns `204 No Content` on success and `404 Not Found` when no matching profile remains. If a loaded profile or employment disappears before the SQL save, deletion returns `409 Conflict`. Reload the user's profiles before deciding whether another delete is needed; do not blindly retry.

Identity and Mongo cleanup for each profile start after its SQL deletion succeeds. Cleanup failures after the SQL save can still require operational reconciliation; deletion is not atomic across stores.

**C#:** [`UsersExample.cs`](UsersExample.cs).
