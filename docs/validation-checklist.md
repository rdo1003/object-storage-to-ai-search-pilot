# Validation checklist

The historical pilot established that the pipeline could ingest and retrieve synthetic files. It did not establish that search stays accurate after a rename or delete, or that an employee can retrieve only documents they are allowed to read.

## Reproduce and record the results

Start with three plain-text files, each containing the distinctive phrase shown. Capture the indexer run status, indexed document keys and paths, and Foundry IQ references after each change. Names and phrases here are examples.

| Check | What to do | Historical observation |
| --- | --- | --- |
| Initial ingest | Seed `update.txt` (`orchard copper lantern`), `rename.txt` (`harbor quartz compass`), and `delete.txt` (`meadow silver kite`). Run the indexer and query for each phrase. | Three synthetic files were indexed. |
| Add and update | Add `new.txt` (`alpine violet map`). Overwrite the text in `update.txt` with `orchard amber lantern`. Run incrementally. Confirm the new file is present and the updated file no longer returns its old text. | The incremental run picked up both the addition and update. |
| Rename | Rename `rename.txt` to `renamed.txt` without changing its content. Run incrementally. Search by old and new path, and check whether the old key remains and the new key appears. | The incremental run missed the renamed path and retained the old-name record. |
| Delete | Delete `delete.txt` at the source and run incrementally. Search by path and phrase. | The deleted file's index record remained. |
| Reset and rerun | Reset the indexer and run it again. Query the renamed path, old path and deleted file. Don't clear the index before this step; that would mask stale-record behavior. | The reset and rerun found the renamed path but did not remove either stale record. No deletion policy or schedule was configured. |
| Retrieve | Query the model-free knowledge base with references enabled. Check returned text and paths against direct index results and current source state. | Retrieval returned citations, including one from a stale old-name record. A citation did not prove that the source file still existed at that path. |

## Gates before using real data

- **Support:** Confirm the exact source, shortcut type, network configuration and indexer combination against current product guidance. If support is unclear or the lifecycle behavior is unsuitable, evaluate a supported ingestion path that explicitly processes and pushes updates and deletes to Search.
- **Lifecycle:** Define a freshness target. Establish stable identifiers and a way to reconcile the index against source inventory so renames and deletions leave no stale text or references. Verify the reconciler with retries, source outages and partial runs. An indexer reset alone is not a cleanup solution.
- **Permissions:** Azure AI Search [excludes shortcut content from native OneLake permission-aware retrieval](https://learn.microsoft.com/en-us/azure/search/search-indexer-onelake-permissions#limitations). A gateway key, managed identity or user sign-in does not enforce the source's per-document access rules. If employees need restricted content, validate an approved authorization design or change the ingestion route. Use two test identities and verify that the denied identity gets no text, snippets, metadata or citations. Test both direct access and retrieval paths, including whether users can bypass any trusted authorization layer.
- **Revocation and failure:** Revoke access to a previously readable file and confirm it stops appearing within the agreed window, including through caches. For missing or unverifiable permission data, confirm retrieval withholds the item. Test identity mapping, group-membership changes and permission-source outages separately.
- **Scale and operations:** Measure representative formats and sizes, crawl duration, update lag, retrieval quality, capacity and cost. Approve monitoring, retry and recovery procedures. Review data residency, retention and access to the derived index separately from the source share.

[Back to the reference pilot](../README.md)
