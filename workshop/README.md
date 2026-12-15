# Workshop scripts

The scripts use Python 3.10 or later and the standard library. Run the examples from the repository root. They neither provision infrastructure nor handle source credentials. Use only a dedicated lab and synthetic data.

## Generate local fixtures

```powershell
python .\workshop\synthetic_lab.py generate .\workshop-fixtures
```

Choose a new directory whose parent exists; the script refuses to overwrite an existing one. It writes four complete snapshots with fixed file names, text, and UTF-8 bytes: `initial`, `add-update`, `rename`, and `delete`. These mirror the source changes in the [validation checklist](../docs/validation-checklist.md). Use one snapshot at a time. For an incremental lab demo, have the lab operator apply only the stated changes between snapshots, including the actual rename and delete, rather than copying all snapshots into the shortcut.

## Check a Search export

Save the full JSON response from a [Search Documents request](https://learn.microsoft.com/en-us/rest/api/searchservice/documents/search-post?view=rest-searchservice-2025-09-01) against the dedicated lab index. Use this request body, with no filters and no paging overrides:

```json
{
  "search": "*",
  "count": true,
  "select": "id,content,metadata_storage_name,metadata_storage_path"
}
```

```powershell
python .\workshop\synthetic_lab.py check .\results.json --stage add-update --shortcut synthetic_files
```

The checker compares the export to the source state you selected. It requires `@odata.count` to match the number of rows in `value`, checks each key and the path under `Files/<shortcut>/`, and compares extracted text with the fixture, ignoring whitespace differences. It exits nonzero for missing, stale, unexpected, duplicate, or malformed results. Use the `delete` snapshot again after a reset: stale records are a failed freshness check even when they match the historical pilot. The local checker does not contact Search or check Foundry IQ citations; verify citations separately using the [validation checklist](../docs/validation-checklist.md).

## Preview or create Search objects

`prepare_search.py` is an opt-in example for an **existing Azure public cloud lab**. Its default dry run checks input formats and prints the three REST requests as JSON, without using Azure CLI or the network. A preview is not a permission check and does not verify that the IDs exist or that the shortcut contains only synthetic data.

| Input | What to verify |
| --- | --- |
| `--search-service-id` | Copy the full Azure resource ID from the dedicated Search service. Use Basic tier or higher, in the same tenant as Fabric, with role-based access enabled for the Search data plane. The script takes the subscription from the ID for sign-in and the service name for the endpoint; verify the full ID in the portal before applying. |
| `--workspace-id`, `--lakehouse-id` | Copy both GUIDs from the approved lab in Fabric. The workspace ID goes in `ResourceId`; the lakehouse ID is the data source container name. |
| `--shortcut` | Enter the exact name of one existing shortcut directly under `Files`, not a path. Browse its target and verify that it contains only the synthetic fixtures, including any nested content. The name scopes the data source; it does not prove what the shortcut contains. |
| `--lab-prefix` | Choose a fresh `lab-` prefix with a unique suffix for each run. The script appends `-index`, `-datasource`, and `-indexer`. |

For apply, sign in with [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/authenticate-azure-cli) as an operator with [Search Service Contributor](https://learn.microsoft.com/en-us/azure/search/search-security-rbac) on the dedicated service. Use a separate identity with Search Index Data Reader if exporting results via Entra authentication. The Search service's **system-assigned managed identity** needs Contributor in the dedicated Fabric workspace, and the workspace must allow external OneLake access. Check [private-link requirements and supported shortcut types](https://learn.microsoft.com/en-us/azure/search/search-how-to-index-onelake-files) first. The example does not assign roles, configure identity or networking, or grant source document access.

Replace the sample IDs and names, then preview:

```powershell
$lab = @(
  '--search-service-id', '/subscriptions/11111111-1111-1111-1111-111111111111/resourceGroups/rg-search-lab/providers/Microsoft.Search/searchServices/example-search-lab',
  '--workspace-id', '22222222-2222-2222-2222-222222222222',
  '--lakehouse-id', '33333333-3333-3333-3333-333333333333',
  '--shortcut', 'synthetic_files',
  '--lab-prefix', 'lab-8d01fa7c'
)
python .\workshop\prepare_search.py @lab
```

Only the authorized lab operator should apply. Once the operator verifies the target and the synthetic-only shortcut, run the same command with `--apply --confirm-synthetic-only`. The script uses an Entra token and [`If-None-Match: *`](https://learn.microsoft.com/en-us/rest/api/searchservice/common-http-request-and-response-headers-used-in-azure-search) on each conditional create; even a concurrent creator cannot cause an overwrite. It creates only the index, OneLake data source, and disabled indexer, in that order. The indexer has no schedule and only accepts `.txt`. The script never starts a crawl, changes an existing object, sets a deletion policy, or deletes anything. See [setup and teardown](../docs/setup-and-teardown.md) for the manual indexing and model-free retrieval flow. If you used the script, reuse its objects and enable the indexer only after lab approval.

The three writes are not a transaction. If a collision or other failure occurs, the script stops, lists confirmed creations, and identifies the failed request. A timeout or service error can leave the attempted creation unconfirmed. Inspect the lab inventory before retrying or cleaning up; do not assume the script rolled back or that any colliding object belongs to this run.

## Run offline tests

```powershell
python -B -m unittest discover -s tests -v
```

The tests use temporary fixture directories and simulated Search responses. They do not authenticate to Azure or make live requests.
