# Plinth

An editor has space for 32 words beside each object in a small tidal gallery. Which label needs work? The jar is two words over, but the map asks visitors to read a 23-word opening sentence. Plinth compares the drafts in one view.

[Open the gallery](https://plinth-71a73a22e1.azurewebsites.net) · [Demonstration and captions](https://github.com/Venkatesh2024/comm034-plinth/releases/tag/v1.0)

Choose **Load three samples** or add up to six files. Select any combination of the three readings. Move the allowance from 30 to 32, inspect the opening words and save the results. Repeat the batch to see the cache. Open **Collection** and choose **Publish pending labels** to update the gallery.

Use fictional text only. The shared demonstration retains first filenames, timestamps, content fingerprints, rankings and statistics. Rankings can expose words from an upload. There is no separate user space. Anyone can request publication. The 30-second cooldown operates per process. Restrict access and add a retention policy and request limits before accepting real material.

## How it works

An anonymous HTTPS trigger passes requests to Flask through the Azure Functions WSGI adapter. The web handler groups byte-identical uploads before dispatching up to four distinct readings concurrently. Results follow input order. Each instance can handle several requests. The public handler has no scheduled publication route.

| Request | Purpose |
|---|---|
| GET / and /examples | Workbench and three original examples |
| POST /api/compare | Repeated label files, repeated view fields (terms, openings, lengths) and optional mode (parallel or serial) |
| GET /collection and /api/collection | Query the latest SQLite edition in a private blob |
| POST /api/publish | Request a manual edition with the X-Plinth header set to publish |
| GET /health | Runtime role, revision and UTC schedule |

Each file must contain UTF-8 text, at most 96 KiB. SHA-256 is computed before tokenisation. The first upload creates the full profile. A later request can change the selection without recomputing it. Renaming preserves the digest. Adding a space changes it. The scanner uses the stop words from Figure 1 of Andrew Crossan’s COMM034 Coursework 2026. It keeps common words in the opening list, breaks ties alphabetically and reports population standard deviation.

## Data paths

```mermaid
graph LR
  Editor -->|HTTPS| Http[Flask on Functions Flex]
  Http -->|conditional claim and profile| Cache[(Azure Table Storage)]
  Clock[UTC timer] --> Load[Publish edition]
  Http -->|manual| Load
  Cache -->|up to 30 pending| Load
  Load -->|conditional upload| Snapshot[(SQLite in private Blob Storage)]
  Load -->|acknowledge| Cache
  Snapshot -->|read-only SQL| Http
```

The cache uses partition v1 and the digest as the row key. A 60-second lease limits duplicate work. A conditional write checks the previous entity version. A separate 420-second publication lease serialises normal runs. Only new digests enter the warehouse. The label inserts and edition record share a transaction. If another publisher changes the blob, the upload fails without clearing the pending flags. A retry handles an interrupted acknowledgement without adding the same fact twice. Both triggers use this path. The normal schedule runs at 00:00, 08:00 and 16:00 UTC.

SQLite downloads one small snapshot per report and rewrites it per edition. This suits the classroom workload. Full snapshot transfer, one partition, bounded batches, absence of long-term history controls and the shared manual button limit scale. A busy exhibition would need immutable partitions and authenticated editorial controls.

## Run locally

In a clean Python environment with SQLite 3.38 or later at the repository root run

```sh
python -m pip install -r requirements-local.txt
python -m unittest discover -s tests -v
python preview.py --interval 25
```

Open http://127.0.0.1:5734. The local preview uses in-memory storage and discards it on exit. The adapter tests also execute both real SQLite scripts using a simulated blob. For reproducible browser and timing checks use a fresh process per test.

```sh
npm install --no-save --package-lock=false playwright
npx playwright install chromium
node tests/browser.cjs http://127.0.0.1:5734 artifacts/browser publish
python tests/trial.py http://127.0.0.1:5734 artifacts/trial
```

The trial changes the collection. Use only a disposable deployment with an empty collection for the scenario. The optional third argument, scenario or benchmark, selects one stage. The benchmark creates 64 new profiles. It alternates serial and parallel order, checks seven renamed hits and measures end-to-end client latency.

For the separate Azure gallery experiment, start with the three sample readings and the ink example already cached by the scenario. Run `python tests/gallery_trials.py https://YOUR-OWN-APP.azurewebsites.net artifacts/gallery` once on an authorised test deployment. This adds seven short labels to the cache. It checks each renamed copy, then compares four known hits in serial and parallel order. The measurements include the client network connection. Repeating this on a populated gallery cannot measure first insertions.

[Resource relationships and data paths](docs/rg-plinth-study-architecture.md)

## Deploy to an authorised Azure subscription

Use an isolated CLI profile and a private Terraform state directory. Install Azure CLI, Terraform 1.7+ and Python with pip. Register Microsoft.Web, Microsoft.Storage and Microsoft.ManagedIdentity. Check UK South or set another permitted Flex region. The operator needs permission to assign roles at the new storage account. Deployment can consume credit.

```sh
az login
az account set --subscription <your-student-subscription-id>
export ARM_SUBSCRIPTION_ID="$(az account show --query id -o tsv)"
terraform -chdir=infra init
terraform -chdir=infra fmt -check -recursive
terraform -chdir=infra validate
terraform -chdir=infra plan -out=gallery.tfplan
terraform -chdir=infra apply gallery.tfplan
terraform -chdir=infra output -raw site
```

Terraform creates the group, storage, containers, table, user-assigned identity, storage roles, FC1 plan and app. The release helper builds a Linux Python 3.14 package from an explicit list and deploys through the Azure CLI. Host storage uses the identity. No access key is shipped. The local profile and Terraform state must stay out of Git. For a controlled scheduled test, plan with -var=test_clock=true and apply the plan. Return to the default with another plan and apply, then verify /health. A normal update includes changed runtime inputs via their content hash.

Review terraform -chdir=infra plan -destroy in the same private workspace. Only an authorised owner should run terraform -chdir=infra destroy because this removes the collection and its cache.

## Sources and assistance

The Terraform reference is credited in NOTICE.md. [Functions Flex](https://learn.microsoft.com/azure/azure-functions/flex-consumption-plan), [timer triggers](https://learn.microsoft.com/azure/azure-functions/functions-bindings-timer), [Blob concurrency](https://learn.microsoft.com/azure/storage/blobs/concurrency-manage) and [Azure Tables](https://learn.microsoft.com/azure/storage/tables/table-storage-overview) document the service choices. Generative AI assisted with design, implementation, tests and documentation.
