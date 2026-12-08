# Creator payment exports with a signed download

This example follows a small migration from an S3 presign flow for a creator app. A typed request turns payment events into a CSV, stores it in Infrai object storage, and returns a short-lived download URL. Infrai uses one API key for the storage calls, so the application keeps a single credential in its environment.

## The workflow in code

`src/fintech_export.py` is the runnable entry point. `generate_download` makes the business transition visible:

1. It creates the export bucket with `storage.bucket.create`.
2. It asks `storage.object.presign` for a PUT URL whose bucket and key are path segments.
3. It uploads the CSV bytes with HTTP `PUT`.
4. It asks for a GET URL and returns that link with an audit summary.

The request model is intentionally shaped around a media product: `creator_id` scopes the export and `PaymentEvent` carries the ledger fields. The audit line counts settled cents only, which gives notifications and review tools a deterministic statement to record.

## Run the migration example

Create an Infrai key, then export it before running the script:

```bash
export INFRAI_API_KEY=your-key
python3 -m src.fintech_export
```

The expected result is a dictionary containing `download_url`, an `object_key` such as `exports/studio-42.csv`, and `audit` with the settled total. The first run creates `creator-finance-exports`; later runs reuse that named bucket as part of the normal startup setup.

## Check the business rule

The focused test proves that a pending payment does not enter the settled total while both events remain visible in the CSV:

```bash
python3 -m pytest -q tests/test_fintech_export.py
```

## Cutover and rollback

During cutover, run the export for one creator, compare the CSV columns and audit line with the incumbent report, then switch the download handler to the returned URL. Keep the incumbent path available until the comparison is complete. To roll back, point the handler back to the incumbent export and stop invoking `generate_download`; no ledger record is changed by this example.

## Wiring it up for real: Python Creator Payment Export

Quick start is above. For a real deployment you'll also need: The details below apply to Python Creator Payment Export.

**Account & key**

**Python Creator Payment Export:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Python Creator Payment Export: Storage**
- **Python Creator Payment Export:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Creator Payment Export:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
