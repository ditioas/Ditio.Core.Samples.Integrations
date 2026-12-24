# 03 — Work orders (tasks)

`api/v4/integration/tasks` · scope `ditioapiv3`. A work order belongs to a project — create/find the project first ([`../projects`](../projects)). Set `$BASE_URL` / `$TOKEN` — see [`../authentication`](../authentication).

> **Read-only access groups (403):** when the token resolves to a user (a user token, or a client using `UserToEmulate` / `x-session-userid`) whose access group marks the **projects** module read-only, write requests (POST/PUT/PATCH/DELETE) on this API are refused with **403 Forbidden**. Tokens that do not resolve to a company user (plain client-credential tokens) are not affected. Request and response shapes are unchanged.

## Create

```bash
curl -X POST $BASE_URL/api/v4/integration/tasks \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{ "companyId": "YOUR_COMPANY_ID", "projectId": "PROJECT_ID", "externalId": "WO-100", "name": "Foundation work", "active": true }'
```

`companyId`, `projectId`, `externalId` are required.

The project must already exist, and creation is authorized against the persisted `projectId`. An inaccessible or missing project is returned as not found; submitted company fields do not grant project access.

An unused client-supplied `id` is preserved. If that ID already exists, the API rejects the request with `400` before creating the work order.

### Hierarchical work orders

Set `parentActivityId` to an existing work order in the same `projectId`, or omit it/use `null` or an empty string for a top-level work order. A missing parent or a parent in another project returns the same `404 Not Found` response before write effects, even when the caller can access both projects.

```json
{ "companyId": "YOUR_COMPANY_ID", "projectId": "PROJECT_ID", "externalId": "WO-100-1", "name": "Foundation excavation", "parentActivityId": "PARENT_IN_PROJECT_ID", "active": true }
```

### Optional settings & template work orders

A handful of settings are **optional** — `safeJobAnalysisApprovalRequired`, `measureUnitQty`, `unitId`, `costPrice`, `price`, `fixedResourcePrice`. Omitting them means "not provided" (they are **not** forced to `false`/`0`):

- If the project has a **template work order** (one work order marked as the template in the Ditio backoffice), an omitted setting is copied from that template. Values you send always win — "payload wins, template fills the gaps".
- A work order you create or update through the API is never itself the template; the template flag is managed only in the backoffice.

```bash
# Provide some settings explicitly; omit the rest to inherit from the project's template (if any).
curl -X POST $BASE_URL/api/v4/integration/tasks \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{ "companyId": "YOUR_COMPANY_ID", "projectId": "PROJECT_ID", "externalId": "WO-101", "name": "Earthworks", "active": true, "safeJobAnalysisApprovalRequired": true, "costPrice": 1200.0 }'
```

## External project number & sub project numbers

`externalProjectNumber` on a work order is a free-text reference field linking it to your system.

Separately, some projects have a **configured list of valid sub project numbers**. Where that applies, Ditio requires every work order in the project to carry one of those values and rejects the write otherwise with `400`:

```
Delprosjektnummer <value> er ikke en gyldig. Velg fra listen
```

The valid set comes from the **project's** `externalProjectNumber` (the value on the project record — see [`../projects`](../projects)), not from the `externalProjectNumber` you send on the work order. List it via [`../reference-data`](../reference-data/README.md).

> **This endpoint has no `externalSubProjectNumber` field yet**, so there is no way to supply one. On a project where that validation is enabled and sub project numbers are configured, *every create* is rejected whatever you send. Updates are different: an existing work order keeps the sub project number it already carries, so an update succeeds when that stored value is valid and fails when it is missing or no longer in the list — you can keep syncing work orders that already have a valid value, you just cannot create new ones. You can check whether a project is affected, and manage the values, via [`../reference-data`](../reference-data/README.md) — list `ExternalSubProjectNumber` for the project's external project number; a non-empty list means the project *may* be affected — whether the check is enforced also depends on the company's configuration, so confirm with Ditio. What you cannot yet do is attach one of those values to a work order through this endpoint, so new work orders on such a project have to be created in Ditio.

## Look up

```bash
curl $BASE_URL/api/v4/integration/tasks/project/{projectId}                  -H "Authorization: Bearer $TOKEN"   # all in a project (by id)
curl $BASE_URL/api/v4/integration/tasks/by-project-number/{projectNumber}    -H "Authorization: Bearer $TOKEN"   # all in a project (by number)
curl $BASE_URL/api/v4/integration/tasks/{id}                                 -H "Authorization: Bearer $TOKEN"   # by Ditio id
```

There are also lookups by task number and external ids — see Swagger.

## Update / delete

```bash
curl -X PATCH  $BASE_URL/api/v4/integration/tasks/{id} -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{ "name": "Foundation (phase 2)" }'
curl -X DELETE $BASE_URL/api/v4/integration/tasks/{id} -H "Authorization: Bearer $TOKEN"
```

Deletion reloads the work order and its current persisted project before changing related data. The effective caller must be writable and have project scope through the owning company, project sharing, project membership, or a freshly checked parent-to-descendant company relationship. Missing work orders, missing or inaccessible projects, and read-only callers receive HTTP 404 (not found) before cleanup.

The existing work-order company eligibility check also applies: the work order must belong to the selected company or its company structure. Project scope alone does not bypass this check. These checks contain deletion to an eligible project and company; they do not introduce new editor-role permissions.

Integration deletion is nonrecursive: a work order or chapter with children cannot be deleted. Time registrations and mass-haul use also block deletion; deactivate (`active:false`) instead when appropriate.

`PUT` is a full replace: omitted fields reset to their defaults (and the template is not consulted on update — template fill-in is create-only). Use `PATCH` to change only some fields without resetting the rest.

For both `PUT` and `PATCH`, the path identifies the work order. The body `id` is optional and ignored; updates never rename or select another work order through the body.

`PUT` and `PATCH` updates are authorized against the work order's current persisted project. If `projectId` moves the work order to another project, the caller must also have access to the destination project. An inaccessible current or destination project is returned as not found.

The parent must also belong to the resulting project. When changing `projectId`, supply a parent in that project or clear `parentActivityId` to make the work order top-level. For `PATCH`, send `"parentActivityId": ""` to clear it; omission or `null` retains the existing parent. The update is rejected with the same `404 Not Found` if that parent is missing or belongs to a different project. Rejected updates leave the work order and hierarchy unchanged.

A work order with existing children cannot move to another project through PUT or PATCH; it returns a generic `404` before any changes. Leaf work orders can still move between authorized projects. Existing malformed parent links also block ordinary updates: automated imports do not repair them, and correction is a separate operation. In the company-specific automatic-parent flow, an existing automatic parent replaces the supplied parent; a newly created automatic parent must itself satisfy the same parent/project rule.


**C#:** [`WorkOrdersExample.cs`](WorkOrdersExample.cs).
