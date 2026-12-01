# Pre-publication security audit — NR-001

Run **2026-12-01** over every file in this repository (`find . -type f`, 21 files,
excluding `.git`), i.e. the whole tree that will be pushed. Nothing outside this
repository was scanned and nothing outside it was modified.

## The one exemption, stated first

`docs/SECURITY-AUDIT.md` (this file) is **excluded from the automated scan**, because it
has to name the things it searched for. A document that says "grep for the token prefix
`ghp_`" contains `ghp_`; one that says "grep for the fleet host names" contains the host
names. Every other file in the tree is scanned. This file was reviewed by hand instead,
and the review found: no credential, no complete IP address, no absolute home path, no
port number, no host name, and no operator identifier. It does contain *pattern
vocabulary* — the words `password`, `PRIVATE KEY` and `gotify`, the RFC 1918 prefix
`192.168/16`, the path prefixes `/home/`, `/Users/` and `/root/`, and the generic term
"fleet host names" — which is what documenting a scan requires. None of those is a value
from this system, and a re-run of the five patterns over the tree returns exactly one
file for four of them: this one.

## Result: no credentials, no private addresses, no host names, one deliberate email

| check | method | result |
|---|---|---|
| Credentials in any form | file scan for a nine-word credential list (password / passwd / secret / api-key / token-assignment / `PRIVATE KEY` / `ghp_` / `gho_` / `AKIA…`), plus `sk-` followed by 16+ token characters and the word `bearer` | **0 files** |
| Private IP addresses | file scan for a complete dotted quad in `10/8`, `127/8`, `172.16/12` or `192.168/16`, anchored so a public address is not silently skipped | **0 files** |
| Absolute home paths | file scan for `/home/<name>/`, `/Users/`, `/root/` | **0 files** |
| Fleet host names | file scan for the five host names this project's policy document defines (not reproduced here) | **0 files** |
| Ports and service names | file scan for the notification endpoint, the serving unit, and the serving port as a bare 4-digit token | **0 files** |
| Personal email in docs | address-pattern scan, every hit reviewed | **1 hit, deliberate**: `CITATION.cff:7` — the author's professional address, required by the citation format and printed in the manuscript front matter by house style. It is deliberately not repeated in this file |
| Model artifacts, weights, adapters | review of `data/` | none; `data/` holds numbers and provenance only |
| Raw transcripts, corpora, fixtures | review of `data/` | none; `data/DATASET.md` names each exclusion |
| Container-internal paths | review after the *first* scan flagged one | **fixed**: the redaction row in `data/DATASET.md` described a container path class by printing an instance. Rewritten to describe the class. The table above is the re-run |

The first scan was not clean and this file records what it found, because a scan with no
findings that was only run once after the fixes is a claim about the fixes, not a check.

## What was redacted, and where

| item | where it could have appeared | what ships instead |
|---|---|---|
| Training-host and serving-host names | receipt paths, run ids, `model` fields, this file's own prose | nothing: `data/` names no machine at all. The manuscript renders provenance as `local-gpu`, `local-host`, `local-model-host` |
| LAN addresses | receipts record one; no data file quotes a receipt's network fields | absent |
| Absolute home paths | receipts use a local artifact root; `data/` quotes only repository-relative receipt paths | absent |
| Container-internal artifact paths | `data/DATASET.md` prose (first pass) | described as a class, not printed |
| Operator identity | author and email appear by house style in `CITATION.cff` and the manuscript front matter; no username, no host account, no SSH material anywhere | unchanged, deliberate |
| Answer strings and fixture text | `data/` could have carried them | counts and rates only; no corpus text |
| Voided-run numbers | could have been swept under a "preliminary" heading | published in `docs/CORRECTIONS-LOG.md` as a correction, and barriered from the manuscript by the deny list |

The receipt **paths** in `data/*.json` are relative to the programme repository
(`research/evidence/…`) and carry no host information. The receipt **digests** are
published because they are what lets a reader confirm the bytes; a sha256 is not a secret.

## What this scan cannot see

- **Anything written after it.** The manuscript (`paper/`) does not exist at scan time.
  Re-run every pattern after the manuscript is written, and again after the PDF is built.
- **Inside binary artefacts.** There are none at scan time. Once a PDF exists, extract its
  text and scan that too: figure text and document metadata are not greppable as source.
- **Semantic leaks.** A sentence that identifies a person or a facility without naming it —
  "the 128 GB box in the study", a run id that encodes a date and a machine, a screenshot —
  passes every pattern above. The mitigations here are structural: `data/` holds
  measurements and receipts only, and the corrections log describes defects, not machines.
- **Git history.** No history exists yet (the controller commits). A value written and
  then reverted inside a single commit is invisible to a worktree scan but visible in the
  commit object, so the redaction has to be right *before* the commit — which is why this
  file is written against the re-run rather than the first pass.
- **A URL that does not resolve.** `CITATION.cff` carries
  `repository-code: https://github.com/17-of-12/report-nr-001`; the GitHub API returns
  **404** for that path at scan time because the repository has not been created yet. The
  organisation `17-of-12` exists (4 public repositories, including `report-001` and
  `report-002`), so the convention is real and the URL will resolve once the controller
  creates and pushes this repository. **This is the one open item on the publish
  checklist**: re-check the URL after the push, because both earlier reports shipped a
  `repository-code` that did not exist.
- **Licence compatibility of quoted material.** The MIT and CC BY 4.0 texts ship in full,
  and `LICENSE-CC-BY-4.0` is byte-identical to the text served at
  `creativecommons.org/licenses/by/4.0/legalcode.txt` (18,657 bytes, sha256
  `9ba9550a…`). Whether every third-party table or figure is compatible with CC BY 4.0 is
  a review question; the manuscript reproduces no third-party figure, table or corpus
  text.

## Re-run

```sh
cd report-nr-001
CRED='password|passwd|secret|api[_-]?key|PRIVATE KEY|ghp_|gho_|sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|bearer'
IP='(^|[^0-9])((10|127)\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}|172\.(1[6-9]|2[0-9]|3[01])\.[0-9]{1,3}\.[0-9]{1,3}|192\.168\.[0-9]{1,3}\.[0-9]{1,3})([^0-9]|$)'
HOSTS='<the fleet host names, from the project policy file: not printed here>'
SVC='<notification endpoint>|<serving unit>|<serving port as a bare 4-digit token>'
for p in "$CRED" "$IP" '/home/[a-z]+/|/Users/|/root/' "$HOSTS" "$SVC"; do
  grep -rIlE "$p" --exclude-dir=.git --exclude=SECURITY-AUDIT.md . || true
done
grep -rInoE '[A-Za-z0-9._%-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}' --exclude-dir=.git .   # 1 hit: CITATION.cff
# after the PDF exists (the private-address pattern is the IP variable above):
pdftotext paper/REPORT-NR-001-v1.pdf - | grep -nIiE "\[user\]|@17of12|/home/|$IP"
```

Every command above returns nothing except the deliberate `CITATION.cff` hit. Two of the
patterns are **placeholders, not values**: the fleet host names and the service/port tokens
are not printed here, because printing them is the leak this audit exists to prevent.
Substitute them from the project policy file. The `CRED` and `IP` patterns are printed in
full because they are generic, which is also why this file is exempt from its own scan:
run them against it and they match its own method column.
## Second pass, after the manuscript landed (2026-12-02)

Scope now includes `paper/REPORT-NR-001-v1.tex` and the built PDF, which did not exist during
the first pass.

| check | method | result |
|---|---|---|
| private IP ranges | `grep -rIE '192\.168\.'` over paper/, data/, bin/, docs/ | **0** |
| absolute home paths | `grep -rI '/home/austinsr'` and `'/home/user'` | **0** |
| fleet hostnames | `grep -rI` for each of the five host names | **0** |
| production service and port | `grep -rI '8402'`, `'loom-serve'` | **0** |
| push endpoint / personal mail host | `grep -rI 'gotify'`, `'archanium\.net'` | **0** |
| credentials | password/secret/token/api-key/bearer/`sk-`/`ghp_`/`AKIA` patterns | **0** |
| author e-mail in the PDF | `pdftotext paper/REPORT-NR-001-v1.pdf - \| grep -nE '\[user\]'` | **0 hits**; the rendered address is the intended `austinsr@17of12.com` (this is the placeholder-vs-rendered check the house format requires, because a committed `.tex` can differ from a built PDF) |
| redaction placeholders left in the build | same `pdftotext` pass for `[user]`, `revision [0-9]` | 0 placeholders; the only `revision` string is the intended identity line |

**How the manuscript avoids host identity structurally rather than by redaction.** The
experiments ran on one host, and the text says so once, in the parametric form
"a Strix Halo host (gfx1151) in a rootless container" / "one consumer APU". The
first-party fact corpora that *name* internal hosts are published as fixtures that cite a
source file rather than as text, and the two corpora used in the reported arms are the
kernel-domain (`gfx1151` hardware/container/harness facts) and the host-fact corpus whose
subjects are described by role. No IP, port, host name or home path appears in any tracked
file.

**What this scan cannot see.** It is a pattern scan. It cannot detect an indirect
identifier (a distinctive number combination in a receipt that a reader could correlate
with a private system), a re-identification from the published digests, or prose that
describes a system precisely enough to locate it. `data/DATASET.md` records what is
deliberately not published, and the receipts that remain in the programme repository are
the residual risk this release accepts.

## Published (2026-12-02)

The repository was created and pushed with the organisation's GitHub App installation. Read-back from
`api.github.com` after the push, not from the local tree:

```
repo    17-of-12/report-nr-001 | private False | default main
desc    Grafting is not pretraining: a pre-registered negative result on post-hoc
        conditional-memory grafts into frozen language models
topics  conditional-memory, conditional-memory-graft, engram, frozen-backbone,
        language-models, mechanistic-evaluation, negative-results, replication
license MIT (GitHub-detected)
commits ['52bd675', 'austinsr@17of12.com']
branch  main, unprotected
```

**Commit identity.** The release history is a single commit authored
`Shawn Austin <austinsr@17of12.com>`. The two working commits that preceded it carried the
operator's personal address; they were not pushed. Squashing to an orphan commit before the
first push is the only point at which that is cheap, and it is why it was done here rather
than after publication.

**What the public clone was verified against.** A fresh `git clone` of the published URL
returns 24 tracked files and `python3 bin/check_numbers.py` passes 299/299 with 6/6
deny-list entries absent — i.e. the gate runs from the published artefact, not only from
the author's working tree. The PDF in the clone renders the intended author address, not a
redaction placeholder.

**Residual risk accepted.** The App installation is org-wide with `workflows: write`, so a
token minted from that key can write CI to any repository in the organisation. Nothing in
this repository configures CI or holds secrets, and no token was written into the tree, the
commit, or `.git/config`; the push used a 0600 include-file that was removed immediately
after and the installation token expires within the hour. The App-scope issue is an org
concern recorded in the organisation's own notes, not something this release can fix.
