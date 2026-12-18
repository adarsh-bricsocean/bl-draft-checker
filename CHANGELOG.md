# Changelog

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-19

### Added

- Initial release.
- Library API (`bl_draft_checker.check`) comparing draft B/L fields
  against invoice/packing-list fields: shipper, consignee, notify
  party, ports of loading/discharge, vessel, voyage, container, seal,
  packages, gross weight and marks & numbers.
- Material vs cosmetic mismatch classification, with normalisation for
  case, whitespace and punctuation, and numeric parsing for package
  counts and gross weight.
- `bl-draft-check` CLI taking two JSON files, with text and `--json`
  output and a non-zero exit code when material mismatches are found.
- Example JSON files and `examples/example.py`.
