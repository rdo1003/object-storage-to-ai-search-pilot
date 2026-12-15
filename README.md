# Data & AI workshop: From object storage to Azure AI Search

Use this workshop to decide whether to test an object-storage-to-search path in your own lab. The reference pilot indexed synthetic files through a Microsoft Fabric OneLake shortcut and retrieved excerpts with citations through Foundry IQ, without a model. Search picked up additions and edits, but renames and deletions left stale records. The pilot did not establish source document permissions, support for the exact shortcut configuration, or production scale.

**Who it's for:** Data and AI architects, storage and Fabric administrators, search engineers, and security reviewers deciding whether to invest in a pilot.

**What you'll leave with:** A map of how files reach Search, evidence to collect for ingestion and retrieval, and a list of decisions on stale records, source permissions, support, and scale.

**What to bring:** Bring questions about your source format, access rules, and freshness needs, not customer data or credentials. To follow the offline exercises, bring Python 3.10 or later. A live demo is optional and requires an approved lab with synthetic files only.

| Resource | Use it to |
| --- | --- |
| [Facilitator guide](workshop/facilitator-guide.md) | Run the workshop, with or without a live lab. |
| [Technical datasheet](docs/technical-datasheet.md) | Review the pilot architecture and assess another storage endpoint. |
| [Workshop scripts](workshop/README.md) | Generate local fixtures, check exported search results, or preview an opt-in Search configuration. |
| [Setup and teardown](docs/setup-and-teardown.md) | Prepare and retire an approved lab manually. |
| [Validation checklist](docs/validation-checklist.md) | Compare your results with the pilot and decide what to test before using real data. |
