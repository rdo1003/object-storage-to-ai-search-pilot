# Technical datasheet: Object storage to Azure AI Search

This pilot indexed and retrieved synthetic documents from Azure NetApp Files through Microsoft Fabric OneLake. New and updated files appeared in search, but renames and deletes left stale records. The pilot did not test employee-level document permissions. Use it to evaluate the path, not as a production deployment.

## What ran

```text
Synthetic files on an Azure NetApp Files volume
  -> Read-only bucket exposed by the ANF Object REST API
  -> Standard on-premises data gateway on a private Windows Azure VM
  -> S3-compatible shortcut under Files in a Fabric OneLake lakehouse
  -> Azure AI Search OneLake files indexer and search index
  -> Foundry IQ model-free extractive retrieval with citations
```

Azure NetApp Files (ANF) was the storage system and object endpoint in this test. The gateway reached the private endpoint; the shortcut made the bucket visible under lakehouse `Files` without importing the source files into the lakehouse. Azure AI Search still stored extracted text and metadata in a separate index. The test started with synthetic files already on ANF. It did not connect to or transfer files from an on-premises NetApp share, deploy an employee-facing agent, or generate answers with a model.

## Could another storage system work?

Yes, as a candidate to validate. For the same **S3-compatible shortcut** design, look for:

| Requirement | What to verify |
| --- | --- |
| S3-compatible API | A non-bucket-specific endpoint that accepts path-style addressing, for example `https://object.example.com/<bucket>/<object>`. An endpoint that supports only virtual-hosted addressing is not enough. |
| Scoped credentials | An access key ID and secret key with the list and read operations required for the target bucket or prefix. This shortcut type does not accept Microsoft Entra OAuth, service principals, or AWS role-based authentication. |
| Network access | For a private endpoint using a gateway, the gateway host can resolve and reach the endpoint over the approved network path, with TLS configured for production evaluation. |
| Indexable content | Plain text, DOCX, PDF with extractable text, or another [supported format](https://learn.microsoft.com/en-us/azure/search/search-how-to-index-onelake-files#supported-document-formats) within the [indexer limits](https://learn.microsoft.com/en-us/azure/search/search-limits-quotas-capacity#indexer-limits) for the Search tier. |
| Indexer compatibility | Validate listing and reads, then initial indexing, incremental updates, stale-record cleanup and the authorization design. A shortcut that opens successfully in Fabric does not prove Search supports it. |

An SMB-only share cannot replace the object endpoint directly. It needs a separate, approved ingestion route or an object interface that meets these requirements. If the source already has a shortcut type explicitly listed by Azure AI Search, evaluate that native shortcut instead of treating it as equivalent to the generic S3-compatible option.

The [ANF integration guide](https://learn.microsoft.com/en-us/azure/azure-netapp-files/object-rest-api-onelake) describes the OneLake and Search integration. The [Search supported-shortcut list](https://learn.microsoft.com/en-us/azure/search/search-how-to-index-onelake-files#supported-shortcuts) lists Amazon S3, but does not explicitly list the generic S3-compatible shortcut tested here. The successful crawl is an observation, not confirmation of support for the exact configuration.

The pilot did not establish production scale or cost. See the [validation checklist](validation-checklist.md) for what the pilot observed and what to verify before using real data.
