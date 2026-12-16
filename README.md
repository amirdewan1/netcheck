# NetCheck

A small desktop network troubleshooting toolkit for IT support and service desk work.

**Portfolio project: Amir Dewan** · Python 3.10+ · Tkinter · Standard library

![NetCheck desktop interface showing simulated diagnostic results](assets/dashboard.png)

## What it does

NetCheck runs a series of checks against one hostname or IP address. The results help narrow down whether an issue is related to DNS, network reachability, TLS certificates or the web application itself. It is designed to support the initial stages of an incident investigation rather than replace a full network monitoring platform.

- DNS lookup with IPv4/IPv6 address results.
- TCP connection test on a selected port.
- HTTPS certificate verification and expiry warnings (under 30 days).
- HTTP HEAD requests with status codes and response timings.
- A suggested troubleshooting step based on the first relevant failure.
- Recent diagnostic history stored locally, with text or JSON report export.
- A clearly labelled offline demo for trying the interface without making requests.
- A command-line interface for quick checks and scripting.

## Getting started

Install Python 3.10 or newer. No third-party Python packages are required. On Windows, install Python with Tcl/Tk support (the default on the official installer). On Linux, Tkinter may need to be installed through the system package manager, for example `sudo apt install python3-tk` on Debian/Ubuntu.

Clone or download the repository, open a terminal in the project folder and run:

```sh
python -m netcheck
```

On Windows, you can also double-click `run-windows.bat`. On systems where the Python command is `python3`, use that instead.

### Try it

1. Click **Load demo** to explore the results without making network requests.
2. Enter an authorised host or IP, select a protocol and port, and click **Run checks**.
3. Review the status and suggested next step. Select a result row to see its full detail.
4. Export the incident report to attach to a support ticket.

### Terminal commands

```sh
python -m netcheck --demo
python -m netcheck localhost --protocol tcp --port 8080
python -m netcheck example.com --protocol https --port 443 --json
python -m netcheck --help
```

Only use live checks on systems you own or have permission to diagnose. The CLI returns exit code 1 when any check fails, 0 otherwise; malformed arguments return 2. Warnings are not treated as failures.

## Design

```text
netcheck/
├── netcheck/
│   ├── __init__.py      # Version metadata
│   ├── __main__.py      # Command-line entry point
│   ├── core.py          # Validation, network checks and recommendations
│   ├── storage.py       # Local history and report formatting
│   └── ui.py            # Tkinter desktop application
├── tests/
│   └── test_netcheck.py # Unit and loopback integration tests
├── assets/
│   └── dashboard.png
├── .github/workflows/
│   └── tests.yml
├── .gitignore
├── run-windows.bat
└── README.md
```

The core module has no GUI dependency. Diagnostics run on a background worker thread and results reach Tkinter through a queue, so a slow connection does not block the interface. Dependent checks are skipped when prerequisites fail. HTTPS uses Python's default certificate verification; it never disables validation to get a passing result.

Reports are saved to `~/.netcheck/history.json` (up to 100 entries). The application does not upload reports or require an account. Live reports may contain internal hostnames and IPs, so review them before sharing. Demo reports are not saved to history automatically.

## Tests

```sh
python -m unittest discover -s tests -v
```

The test suite covers input validation, failure paths, certificate failure handling, local HTTP server connectivity, history persistence and demo report formatting. A GitHub Actions workflow runs the suite on Windows and Linux with Python 3.10 and 3.13. The suite passed locally on Python 3.13.5; the workflow still needs to run after the first push.

Desktop smoke testing covered launch, demo loading, JSON export, live loopback HTTP checks, results and history recording. Native Windows rendering and live public HTTPS certificate checks have not been verified in the development environment.

## Limitations

- The tool diagnoses one target at a time, not entire networks.
- Socket timeouts apply per operation; operating-system DNS resolution may take longer.
- HTTP checks use HEAD on `/` and do not follow redirects or inspect application content. A server may reject HEAD while serving normal GET requests.
- A successful check does not prove an application is fully functional. Recommendations are troubleshooting prompts, not guaranteed root causes.
- The tool does not perform continuous monitoring, packet capture or automated remediation.

## Author and development notes

Amir Dewan — portfolio project, with AI-assisted implementation and documentation. The code is deliberately separated into small modules so each check can be studied, tested and extended independently.

Potential next steps: add optional scheduled checks, configurable HTTP paths and a comparison of historic response times.
