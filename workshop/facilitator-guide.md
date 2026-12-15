# Facilitator guide

Run this 60-minute workshop to decide whether the search path warrants a lab evaluation. Use synthetic data only. The session can run offline: use the [validation checklist](../docs/validation-checklist.md) as the record of what happened in the pilot, and use local fixtures to explain how to assess an export.

**Roles:** The facilitator leads the discussion and keeps the group on the evaluation questions. A lab operator owns the environment and carries out approved actions. An evidence recorder captures each result and its source: observed in the pilot, observed in this lab, or not tested. A security or data owner records the access and retention requirements.

| Time | Demo or discussion | Expected outcome |
| --- | --- | --- |
| 0–10 min | Walk through the [technical datasheet](../docs/technical-datasheet.md). Point out which identity reaches the bucket and which identity reaches OneLake. | Participants can distinguish the source, the shortcut, and the separate copy of extracted text in Search. |
| 10–25 min | Generate the initial fixtures. In an approved lab, show the three files through the shortcut, then show direct Search results and a model-free Foundry IQ result with references. Offline, walk through the corresponding checklist rows. | Match the extracted text and citation path to a synthetic file. A citation is not proof of current source access or existence. |
| 25–45 min | Compare the four fixture snapshots. In a lab, apply one stage of source changes at a time, run indexing separately, and save the complete Search response. Check it against the current source snapshot with the [offline checker](README.md#check-a-search-export). | The pilot picked up the add and edit. Rename left the old path and initially missed the new path; delete left a stale record. Reset found the new path but did not clear the stale records. Record what this lab actually does. |
| 45–60 min | Review the [gates before using real data](../docs/validation-checklist.md#gates-before-using-real-data). Assign an owner to each unanswered question. | Leave with a decision to stop, retest, or evaluate another ingestion path. Record how to test support, freshness, authorization, and scale before using real data. |

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Fabric cannot list the files | Ask the lab operator to verify the gateway can reach the private endpoint, the credentials can list and read the bucket, and the shortcut points to the synthetic folder. |
| Search cannot read OneLake | Check the workspace and lakehouse IDs, the shortcut name, workspace access for the Search managed identity, and private-link requirements. A shortcut that works in Fabric does not establish that the exact shortcut type is supported by Search. |
| Search returns no matches | Check the indexer status and file-level errors, then confirm the index name and query. The [setup example](README.md#preview-or-create-search-objects) leaves the indexer disabled and does not run it. |
| The offline checker reports missing or stale files | First confirm the export is complete, from the right index, and represents the selected stage. If it is, compare document keys and paths with the source inventory. A reset is not a stale-record cleanup plan. |
| A Foundry IQ citation looks wrong | Check the referenced path against both the direct Search result and the current source. Treat stale text or references as a failed freshness check. |
