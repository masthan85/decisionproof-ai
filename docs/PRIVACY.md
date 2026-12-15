# Privacy

A product privacy review, written because the author's design-system guidance asks for one on every product. It describes what the product does with data. It is not a legal assessment and does not claim compliance with any law.

## Data the product handles

| Data | Source | Personal? | Stored where | Kept for |
| --- | --- | --- | --- | --- |
| Buyer requirement and criteria | Buyer | Rarely | Database | Life of the event |
| Supplier documents and extracted text | Upload, sandbox replies | May contain names and contact details of supplier staff | Upload folder (encrypted with Tink AEAD), database | Until a buyer deletes the event; no automatic retention period yet |
| User names, titles, roles | Demonstration seed | Yes (fictional here) | Database | Until removed |
| Session tokens | Sign-in | Linked to a user | Database, as hashes | 12 hours |
| Audit log | Every action | Names of actors | Database | Kept when an event is deleted or the demo is reset, by design |
| Traces | Every workflow step | Event ids and counts; supplier values unless masked | Database; Future AGI if keys are set | Until removed |

## Principles applied

- **Minimum sharing.** Suppliers see only the question addressed to them. Traces can be masked before export.
- **No hidden processing.** Without a model key nothing leaves the server. With a key, only the wording of clarification questions goes to the model provider (not exercised in the build).
- **No training use.** Nothing is used to train models.
- **Synthetic demo.** Every organisation and person in the repository is fictional and labelled as such.

## Gaps to close before real use

Retention periods and deletion on request; a lawful-basis and transparency notice for supplier staff named in documents; data-processing terms with any model provider and Future AGI; export of a supplier's own data on request; a regional hosting choice.
