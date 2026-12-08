"""Read every .daiocr file of a folder and print who and what each document is about.

    python read_folder.py ../../examples
"""

import sys

import daiocr

folder = sys.argv[1] if len(sys.argv) > 1 else "."

for doc in daiocr.load_folder(folder):
    print(f"\n{doc.file_name}  [{doc.type_id} {doc.document_type.name}]")
    print(f"  {doc.summary}")

    for person in doc.persons:
        tax_id = person.identifier("TIN") or "-"
        print(f"  person: {person.full_name:<20} roles={','.join(person.roles) or '-'}  TIN={tax_id}")
    for org in doc.organizations:
        print(f"  organization: {org.name:<20} VAT={org.identifier('VAT') or '-'}")

    if doc.is_identity_document:
        print(f"  document no. {doc.get('data.document.number')}, expires {doc.get('data.document.expiry_date')}"
              f" ({'EXPIRED' if doc.get('data.document.is_expired') else 'valid'})")
    if doc.is_company_registry_extract:
        print(f"  company: {doc.get('data.company.name')} — {doc.get('data.company.status')}")

    for path, reason in doc.unreadable_fields.items():
        print(f"  ! {path} is {reason}")
