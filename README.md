# Creator payment exports with a signed download

Migrated a creator app off S3 presign. Infrai object storage holds the CSV and returns a short-lived download URL. Infrai uses one key for storage calls, so the app keeps a single credential in env.

## The workflow in code

`src/fintech_export.py` is the runnable entry point. `generate_download` makes the business transition visible:

1. It creates the export bucket with `storage.bucket.create`.
2. It asks `storage.object.presign` for a PUT URL whose bucket and key are path segments.
3. It uploads the CSV bytes with HTTP `PUT`.
4. It asks for a GET URL and returns that link with an audit summary.

Request model is shaped around a media product: `creator_id` scopes the export and `PaymentEvent` carries the ledger fields. Audit line counts settled cents only. That gives notifications and review tools a deterministic statement to record.

## Run the migration example

Create an Infrai key, then export it before running the script:

```bash
export INFRAI_API_KEY=your-key
python3 -m src.fintech_export
```

Expected result is a dict containing `download_url`, an `object_key` such as `exports/studio-42.csv`, and `audit` with the settled total. First run creates `creator-finance-exports`; later runs reuse that named bucket as part of normal startup.

## Check the business rule

Focused test proves a pending payment does not enter settled total while both events stay in the CSV:

```bash
python3 -m pytest -q tests/test_fintech_export.py
```

## Cutover and rollback

During cutover, run export for one creator, compare CSV columns and audit line with incumbent report, then switch download handler to returned URL. Keep incumbent path until comparison done. Roll back by pointing handler back and stop calling `generate_download`; no ledger record changes.

## Wiring it up for real: Python Creator Payment Export

Quick start above. Real deployment needs the details below.

**Account & key**

**Python Creator Payment Export:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Python Creator Payment Export: Storage**
- **Python Creator Payment Export:** Create the bucket with right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Creator Payment Export:** Presigned URLs expire — set the shortest workable lifetime. Got bit by a long TTL leaking export access; keep it tight. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.