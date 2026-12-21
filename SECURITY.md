# Security Policy

## Supported versions

Vulnerabilities affecting the latest released version of pyreadstat, or the
`dev` branch, will be fixed and included in the next release. Fixes are not
backported to older versions, and already-published releases are not modified.
To get a fix, upgrade to the release that contains it.

## Reporting a vulnerability

**Please do not open a public issue or pull request for a security problem.**

Report it privately through GitHub:

1. Go to <https://github.com/Roche/pyreadstat/security/advisories/new>
   (or the **Security** tab, then **Report a vulnerability**).
2. Describe the problem. Please include:
   - the affected version(s) and Python/OS,
   - the file format involved (sas7bdat, xport, sav, zsav, por, dta),
   - a minimal proof of concept, ideally a small script that builds the file,
   - the impact you observed (crash, memory use, wrong data, ...),
   - a proposed fix or patch, if you have one.

### What to expect

- Acknowledgement within 14 days.
- An assessment and a plan within 30 days.
- A fix and coordinated public disclosure, normally within 90 days of the
  report. Reporters are credited in the advisory unless they prefer otherwise.

pyreadstat is maintained by a small team, so these are targets, not guarantees.
We will keep you informed if something takes longer.

## Scope

pyreadstat reads and writes statistical files that are often received from
third parties. These are in scope:

- Memory exhaustion, crashes, hangs or memory corruption triggered by a crafted
  file or crafted arguments.
- Unsafe handling of paths, URLs or file objects passed to the API.

The following are generally not vulnerabilities:

- Behaviour that requires the attacker to already control the Python process.
- Errors raised on malformed files (`ReadstatError`) when the process stays
  healthy.
- Extremely large files that legitimately need a lot of memory.

### Vendored ReadStat

The C sources in `src/` come from [ReadStat](https://github.com/WizardMac/ReadStat)
and are kept in sync with upstream rather than patched here. If the problem is
in the C library itself, please also report it upstream. We will pick up the
fix by updating `src/` and publish a pyreadstat release.

## AI-assisted reports

Reports found or written with the help of AI tools are welcome, provided you
have reproduced the issue yourself and the proof of concept works. Please say
which tools were used.
