# DBF Record Cleaner

Python tool for processing legacy DBF records, with separate graphical and command-line interfaces. The repository contains the modular v2.0 implementation.

## Repository layout

- `dbf_cleaner_v2/core/` – configuration, models and processing logic
- `dbf_cleaner_v2/gui/` – desktop interface
- `dbf_cleaner_v2/cli/` – command-line interface
- `dbf_cleaner_v2/tests/` – test code
- [Build guide](dbf_cleaner_v2/README_BUILD.txt) – Windows build instructions

## Development and safety

The original build targets Python 3.7 x86 for legacy Windows environments. This is an end-of-life Python version; use an isolated build environment if reproducing that target. Review the processor and configuration, work on copies of database files, and verify output before applying changes to live data.
