# 08 — Certificates

`api/v4/integration/certificates` · scope `ditioapiv3`. List the certificate types you can use, manage user certificates/qualifications (safety courses, builder cards, crane licenses) and attach scans of the card. Matched to a user by `employeeNumber` + `certificateType`. Set `$BASE_URL` / `$TOKEN` — see [`../authentication`](../authentication).

## List certificate types

`GET api/v4/integration/certificates/types` — the `certificateType` values to send in the upsert and the attachments upload below. The list holds your company's types and those of the top company in its structure. Same scope as the other certificate routes, `ditioapiv3`.

```bash
curl "$BASE_URL/api/v4/integration/certificates/types" \
  -H "Authorization: Bearer $TOKEN"
```

**Response** (`200`): an array sorted by `certificateType`, empty when there are no types. The values here are only examples; yours depend on your company's setup.

```json
[
  {
    "certificateType": "Byggekort",
    "description": "Builder card",
    "categoryName": "ID cards",
    "mandatory": true,
    "allowMultiple": false
  },
  {
    "certificateType": "Kranførerbevis",
    "description": "Crane licence",
    "categoryName": null,
    "mandatory": false,
    "allowMultiple": false
  }
]
```

| Field | Type | Description |
|-------|------|-------------|
| `certificateType` | string | The value to send as `certificateType`. Matched ignoring case and spaces |
| `description` | string | The type's name as shown in Ditio |
| `categoryName` | string | The category the type belongs to, or `null` when it has none |
| `mandatory` | boolean | Whether the type is marked as mandatory |
| `allowMultiple` | boolean | The type's setting for whether an employee can hold several current certificates of it. Builder cards (`Byggekort`) can always be several, whatever this says. It does not change which certificate the upsert below updates |

Check your values against this list before you create certificates. Today an unknown `certificateType` in the upsert creates a new type in the top company of the employee's structure; in the future it will be rejected (no date is set yet). For an employee outside your company's structure, the upsert matches your company's own types and those of the top company in that employee's structure. The list can then leave out types that are valid for them, and a listed type that belongs only to your top company is created as a new type.

| Status | When |
|--------|------|
| `401` | The token is missing, expired or invalid, or the API client is unavailable |
| `403` | An API client acting without a user sends an `x-company-id` header naming a company outside its reach |

## Create or update (array)

```bash
curl -X POST $BASE_URL/api/v4/integration/certificates \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '[
    {
      "employeeNumber": "1042",
      "certificateType": "Byggekort",
      "certificateNumber": "BK-2025-12345",
      "issuedDateTime": "2025-01-15T00:00:00Z",
      "validUntilDateTime": "2027-01-15T00:00:00Z",
      "notes": "Issued by Byggenæringens Landsforening"
    },
    {
      "employeeNumber": "1042",
      "certificateType": "Kranførerbevis",
      "certificateNumber": "KF-2025-67890",
      "issuedDateTime": "2024-06-01T00:00:00Z",
      "validUntilDateTime": "2026-06-01T00:00:00Z"
    }
  ]'
```

Required per item: `employeeNumber`, `certificateType`, `issuedDateTime`, `validUntilDateTime`. Optional: `certificateNumber`, `notes`. The `employeeNumber` must match an existing user; `certificateType` should be one from [List certificate types](#list-certificate-types). `validUntilDateTime` can equal `issuedDateTime` or be later.

The API checks the whole batch before saving any certificates. If an employee number is blank or unknown, either date is missing, or an expiry precedes the issue time, the API returns `400` with an error for each invalid entry and saves nothing. Correct the listed entries and resend the whole array.

Re-posting the same `employeeNumber` + `certificateType` **updates** the existing certificate. An employee can hold several current certificates of one type, for example builder cards or types that allow multiple. The update then goes to the one with the `certificateNumber` you send; when none has that number, or you send none, it goes to the one valid longest (latest `validUntilDateTime`), then the newest. `certificateNumber` is stored on the certificate; on an update, leaving it out keeps the stored number.

## Upload attachments to a certificate

`POST api/v4/integration/certificates/attachments` — attach images or PDF scans of the card (front and back, for example) to a certificate. The certificate is found by the same key as the upsert, `employeeNumber` + `certificateType` (type matching ignores case and spaces), so you never need a Ditio id. For a person with no employee number, such as a subcontractor worker, send `identityId` instead of `employeeNumber`. **Create the certificate first** (above), then upload the files.

Send one or more files as `multipart/form-data`, each in a part named `file`. Query parameters:

| Param | Required | Effect |
|-------|----------|--------|
| `employeeNumber` | yes, unless `identityId` is sent | The employee's number, as in the upsert |
| `identityId` | yes, unless `employeeNumber` is sent | The person's identity id, sent **instead of** `employeeNumber` for people who have none. Send exactly one of the two. The person must belong to your company (or its structure) |
| `certificateType` | yes | The certificate type, as in the upsert |
| `replaceExistingFilesWithSameName` | no | Default `false`. When `true`, a file this API client (or, when your token acts as a user, that user) uploaded earlier to this certificate with the same original file name is replaced instead of added again. Attachments added by others (for example the employee in the app) are never replaced |
| `certificateNumber` | no | Optional. Only the employee's current certificate with this number (as sent in the upsert; case and spaces ignored). `404` when none has it. Without it, when the employee holds several current certificates of the type, the one valid longest is used, then the newest |

```bash
curl -X POST "$BASE_URL/api/v4/integration/certificates/attachments?employeeNumber=1042&certificateType=Byggekort&certificateNumber=BK-2025-12345&replaceExistingFilesWithSameName=true" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/byggekort-front.jpg" \
  -F "file=@/path/to/byggekort-back.jpg"
```

For a person with no employee number, replace `employeeNumber=1042` with `identityId=3f2b8c1e-7a4d-4e5b-9c6a-1d2e3f4a5b6c`. The certificate itself is still created through the upsert above, which needs an employee number, so `identityId` only addresses a certificate that already exists.

**Response** (`200`):

```json
{
  "successful": true,
  "message": "Files uploaded and attached ok",
  "certificateId": "66c1a2b3c4d5e6f7a8b9c0d4",
  "files": [
    {
      "fileReference": { "id": "66b1a2c3d4e5f6a7b8c9d0e2", "fileNameOrig": "byggekort-front.jpg" }
    }
  ],
  "attachments": ["66b1a2c3d4e5f6a7b8c9d0e1", "66b1a2c3d4e5f6a7b8c9d0e2"]
}
```

`certificateId` is the certificate the files were attached to. `files` has one entry per file attached by this request (more file metadata than shown); `fileReference.id` is the stored file's id. `attachments` lists **all** file ids on the certificate after the upload, including earlier ones, without any that were replaced. If one request sends the same file name twice with `replaceExistingFilesWithSameName=true`, the last file is kept.

| Status | When |
|--------|------|
| `401` | The token is missing or invalid |
| `403` | The token may not use the integration API |
| `400` | `certificateType` is blank, both or neither of `employeeNumber` and `identityId` is sent, no employee has that `employeeNumber`, no person in your company (or its structure) has that `identityId`, or the body has no `file` part |
| `404` | The employee has no current certificate of that type (with that `certificateNumber`, when sent) — create it first. Also when the employee has no profile in the company your token belongs to, or the API client is read-only. Also when the `InheritUserFromRef` or `isAvatar` upload headers are sent. |
| `413` | The request body, all files and the multipart framing together, is over 100,000,000 bytes (100 MB). Nothing is attached to the certificate; send fewer files per request |
| `415` | The body is not `multipart/form-data` |

**C#:** [`CertificatesExample.cs`](CertificatesExample.cs).
