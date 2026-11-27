# Demo data provenance

All people, operations, policies, suppliers, prices and part numbers in these demos are fictional. These prompts were given to the drafting assistant. No private production data or public policy was used.

## Shore people operations

> Write two fictional employee-policy booklets for the shore-based staff of Harborline Services. Use separate short, independently citable paragraphs for annual leave entitlement, advance notice, carryover, sick leave notification, medical certificate, bereavement leave, hybrid schedule, approval, equipment reimbursement, security, outages, and changing the arrangement. Include concrete quantities and realistic operational boundaries. Do not cover payroll access, salary advice, or relocation allowance. Use plain English and preserve one rule per section for extraction into PDFs.

## Fleet spares desk

> Invent a small catalog CSV and a separate supplier-rule PDF for the fictional Meridian Vessel Services purchasing desk. Give each distinct part a stable SKU, name, USD price, stock count, lead time, and supplier. Make supplier terms independently citable, including quotation validity, priority freight, delivery lead times, vendor returns, storage temperature, procurement approval, and evidence requirements. The two files should require combined lookup for some questions. Exclude customs tariffs, live stock, and actual purchase execution. No real vendors or operational instructions.

Fixtures are maintained as the source in `make_sources.py`; the generated PDFs and CSV are committed. To regenerate them, use `uv run --extra dev python demos/make_sources.py`.
