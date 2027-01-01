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
- **External processing.** Future AGI trace export and model credentials are independent. Model-assisted rewriting sends questions. Enabling DP_MODEL_REVIEW=1 also permits the configured provider to receive supplier identifiers, commercial excerpts and interpretations. Enabling DP_AGENT=1 lets it receive any visible passage from any supplier's documents, earlier clarification replies and the counted figures, and Future AGI receives the same text in traces unless masking is on. Pressing "Read contract terms" also sends the visible passages of every supplier's latest documents to that provider, with or without `DP_AGENT`, and stores the quoted terms until the purchase is deleted. Only use approved synthetic inputs. Trace masking does not redact model inputs.
- **Deletion boundary.** Deletion removes stored event spans and requests local file removal. Audit metadata, queued traces, backups and external exports may persist. Filesystem and database transactions are not atomic. Verify residuals before claiming erasure.
- **Training.** The application does not train models. Check provider retention and training settings separately.
- **Synthetic demo.** Every organisation and person in the repository is fictional and labelled as such.

## Gaps to close before real use

Retention periods and deletion on request; a lawful-basis and transparency notice for supplier staff named in documents; data-processing terms with any model provider and Future AGI; export of a supplier's own data on request; a regional hosting choice.
