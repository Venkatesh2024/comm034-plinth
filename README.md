# Plinth

Plinth helps editors check the text that visitors read beside museum objects. A jar, a tidal map and a shell make up a fictional three-object exhibition. The map fits on a 32-word label but its first sentence contains 23 words. The jar is longer overall, yet none of its sentences exceeds eleven words. Try changing the word allowance and comparing both drafts.

Use invented labels only. A shared deployment retains filenames, timestamps, fingerprints, vocabulary and statistics. The collection exposes aggregated vocabulary. Generative AI assisted design, implementation, testing and documentation.

## Run locally

Use a clean Python 3.12 environment at the repository root. The preview is self-contained. It does not access any Google Cloud profile.

```sh
python -m pip install -r requirements-local.txt
python -m unittest discover -s tests -v
python preview.py --interval 25
```

Open http://127.0.0.1:5734. Load the examples, select the three readings and compare. Drag the allowance from 30 to 32. Save the comparison, return to the editor and run it again. Two identical copies in a single request share the first result. The gallery only updates after publication. To finish a manual exercise without waiting for the short clock, start the preview without an interval and choose **Publish pending labels** in Collection. All preview data disappears on exit.

| Route | Input or result |
|---|---|
| GET / | Label workbench |
| GET /examples | Three UTF-8 fixtures |
| POST /api/compare | 1–6 label uploads, repeated view values of terms, openings or lengths, optional mode of serial or parallel |
| GET /collection and /api/collection | Gallery statistics and the eight most recent publications |
| POST /api/publish | The web client sends X-Plinth with value publish. A per-process cooldown limits accidental repeats |
| GET /health | Runtime role, build and configured schedule |

Each file is limited to 96 KiB. On the first request, all readings are calculated once. Only the chosen fields appear in the response. SHA-256 uses the raw bytes. A renamed label can match its original, but even whitespace changes are significant. The stop list comes from Figure 1 in Andrew Crossan's COMM034 Coursework 2026. The distribution uses population standard deviation. Rankings break ties alphabetically.

## Test with controlled inputs

Use a disposable empty instance. The test writes synthetic files and is unsuitable for a shared gallery.

```sh
npm install --no-save --package-lock=false playwright
npx playwright install chromium
node tests/browser.cjs http://127.0.0.1:5734 artifacts/browser publish
```

Restart the preview with a 25-second clock before running the next test. The scenario publishes four unique profiles and waits for a fifth. The benchmark adds 64 new labels, alternates serial and parallel requests and checks renamed results for equality. A trial includes HTTP transfer time. A local simulation cannot predict deployed throughput.

```sh
python tests/trial.py http://127.0.0.1:5734 artifacts/rehearsal
```

## Google Cloud design

```mermaid
flowchart LR
  U[Editor] -->|HTTPS| W[Public Cloud Run Flask web]
  W -->|One ID-token request per distinct file| P[Private Cloud Run worker]
  W -->|Manual publish| P
  S[Cloud Scheduler] -->|OIDC every eight hours| P
  P <-->|Lease and pending profiles| F[Firestore Native]
  P -->|Transactional MERGE| B[BigQuery labels and editions]
  B -->|Aggregate query| W
  C[Cloud Build] --> R[Artifact Registry]
  R --> W
  R --> P
```

The diagram describes the configuration. Confirm the actual service inventory and IAM bindings after deployment. Web, worker, builder and scheduler have distinct service accounts. The worker has the Firestore user role. Both runtime accounts may start query jobs, but only the worker has dataset write access. The browser never receives a service token. The web service and scheduler may invoke the private service. Both publication paths use the same lease.

One Firestore document per SHA-256 digest contains the first filename, creation time and compressed profile. A transaction acquires a short lease. Computation takes place outside the transaction because Firestore can retry a transaction body. A conditional completion refuses a superseded owner. Every successful new profile is pending. The publisher locks a separate document and passes at most 30 pending records as a bound parameter to BigQuery. It commits insertions and a publication record in one transaction before marking the documents transferred. A failed acknowledgement can cause a replay. MERGE matches existing digests, so the repeated facts are skipped. A crash can leave a lease until expiry. An expired lease allows repeated computation. The report queries BigQuery live on each request.

## Provision in a new project

The infrastructure is intended for one **dedicated empty** Google Cloud project with the correct billing account linked. It creates a default Firestore database. Do not run it against an existing database, employer account, unrelated project or an account without authorisation. Ensure the Service Usage API can be used and the deploying identity has the necessary resource and service-account permissions. Use an organisation that allows a public web endpoint. London is the default region. Check the project’s location rules before the first apply. Services can consume credits or generate charges.

Keep this checkout and all credentials, plans and state private. Use Terraform 1.7 or later, Python, Google Cloud CLI and a fresh CLI configuration. Example shell commands for an authorised operator follow. Do not share login codes or grant a role to another user.

```sh
export CLOUDSDK_CONFIG="$HOME/.config/plinth-course"
export TF_VAR_project_id="replace-with-dedicated-project-id"
gcloud auth login
gcloud config set project "$TF_VAR_project_id"
gcloud billing projects describe "$TF_VAR_project_id"
export GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)"
terraform -chdir=infra init
terraform -chdir=infra fmt -recursive -check
terraform -chdir=infra validate
terraform -chdir=infra test
terraform -chdir=infra plan -out=deployment.tfplan
terraform -chdir=infra apply deployment.tfplan
terraform -chdir=infra output -raw site
```

Use the temporary access token only in the deployment process. Refresh on expiry. The Terraform tests use a mocked Google provider. They are not evidence of a live plan. The build helper uploads only an allow-list of runtime files under a versioned image tag. Cloud Build uses its own service identity. New permissions can take time to propagate. Investigate any build failure before retrying.

For an empty test deployment, set the Terraform variable test_clock to true only during a short scheduled demonstration. Run tests/trial.py with the site URL, an output directory and the additional argument scenario. Restore the default false promptly by planning and applying again. Confirm 0 */8 * * * in UTC both in Cloud Scheduler and at /health. Run the benchmark separately by replacing scenario with benchmark. The public site is for a short classroom demonstration. It lacks independent user isolation, full rate limiting and a retention policy for summaries. Monitor costs and restrict access before wider use.

Inspect a teardown preview using terraform -chdir=infra plan -destroy. Actual destruction removes data, including build objects and the database. Only the owner should approve that operation. Terraform leaves project-level APIs enabled. No cloud state, credentials or billing records belong in this repository.

## Reference material

- [Cloud Run authenticated service calls](https://docs.cloud.google.com/run/docs/authenticating/service-to-service)
- [Cloud Scheduler HTTP target authentication](https://docs.cloud.google.com/scheduler/docs/http-target-auth)
- [Firestore transactions](https://docs.cloud.google.com/firestore/native/docs/manage-data/transactions)
- [BigQuery DML syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/dml-syntax)
- [Cloud Billing reports](https://docs.cloud.google.com/billing/docs/how-to/reports)
