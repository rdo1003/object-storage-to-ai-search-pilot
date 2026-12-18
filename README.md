# From object storage to Azure AI Search

Explore a reference pilot that indexed synthetic files from Azure NetApp Files through Microsoft Fabric OneLake and retrieved cited excerpts with Foundry IQ, without a model. Use the workshop to decide what to validate before trying a similar path in your own lab.

## At a glance

- **For:** Data and AI architects, storage and Fabric administrators, search engineers, and security reviewers.
- **Observed:** New and updated files appeared in search; renames and deletions left stale index records.
- **Not established:** Source document permissions, production scale, or official support for the exact shortcut configuration.
- **Lab boundary:** Use synthetic data only. Do not bring customer data or credentials to the exercises.

## Architecture

```mermaid
flowchart LR
    A["Azure NetApp Files<br/>Object REST API, read-only"] --> B["Private Windows VM<br/>on-premises data gateway"]
    B --> C["S3-compatible shortcut<br/>Fabric OneLake"]
    C --> D["Azure AI Search<br/>indexer and index"]
    D --> E["Foundry IQ<br/>model-free retrieval with citations"]
```

The shortcut exposes the bucket in a lakehouse without importing the source files. Search stores extracted text and metadata in a separate index. A citation does not guarantee that its source still exists or that a user is authorized to see it. See the [technical datasheet](docs/technical-datasheet.md) for the architecture and support caveats.

## Run it offline

With Python 3.10 or later, run these commands from the repository root. Choose a new fixture directory whose parent exists; the generator does not overwrite existing directories.

```powershell
python .\workshop\synthetic_lab.py generate .\workshop-fixtures
python -B -m unittest discover -s tests -v
```

The fixtures contain synthetic snapshots for initial ingestion, additions and updates, renames, and deletions. The tests use temporary directories and simulated Search responses; neither command needs Azure credentials or a network connection. For an optional offline preview of Search configuration requests, see [preview or create Search objects](workshop/README.md#preview-or-create-search-objects).

## Lab and result limits

A live demo is optional and requires an approved, dedicated lab with synthetic files only. The historical pilot did not test employee-level document permissions, production scale, or cost. Search retained stale records after a rename and a deletion, including after an indexer reset. The generic S3-compatible shortcut tested here is not explicitly listed in the Search supported-shortcut list, so a successful crawl does not establish support for this exact configuration.

Before using real data, validate lifecycle cleanup, authorization, support, and scale against your own requirements. The [validation checklist](docs/validation-checklist.md) describes the observations and the gates to investigate.

## Repository map

| Path | Purpose |
| --- | --- |
| [Facilitator guide](workshop/facilitator-guide.md) | Run the workshop with or without a live lab. |
| [Workshop scripts](workshop/README.md) | Generate fixtures, check Search exports, and preview an opt-in Search configuration. |
| [Technical datasheet](docs/technical-datasheet.md) | Review the pilot and assess another storage endpoint. |
| [Setup and teardown](docs/setup-and-teardown.md) | Prepare and retire an approved lab manually. |
| [Validation checklist](docs/validation-checklist.md) | Compare results and identify what to test before using real data. |
| `tests/` | Offline tests for the workshop scripts. |
