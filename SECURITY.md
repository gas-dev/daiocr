# Security and privacy

## Reporting a vulnerability

Please report security problems in the connectors or tools **privately**, using GitHub's
[private vulnerability reporting](https://github.com/gas-dev/daiocr/security/advisories/new).
Do not open a public issue for them.

## Personal data

`.daiocr` files built from identity documents or registry extracts contain personal data. SPEC §10 requires that:

- the sidecar has the same access permissions as the original;
- it is deleted, moved or renamed together with the original;
- history files (`*.daiocr.old*`) are treated like the current file and cleaned up with the same retention rules.

If you find real personal data anywhere in this repository (examples, tests, issues), report it privately as above
and it will be removed, including from the history where possible.
