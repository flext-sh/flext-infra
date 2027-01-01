# Changelog

## 0.12.21 - 2026-12-21

- Release tag: `v0.12.21`

Full notes: `docs/releases/v0.12.21.md`

## 0.12.20 - 2026-12-20

- Release tag: `v0.12.20`

Full notes: `docs/releases/v0.12.20.md`

## 0.12.19 - 2026-12-18

- Release tag: `v0.12.19`

Full notes: `docs/releases/v0.12.19.md`

## 0.12.18 - 2026-12-18

- Release tag: `v0.12.18`

Full notes: `docs/releases/v0.12.18.md`

## 0.12.17 - 2026-12-17

- Release tag: `v0.12.17`

Full notes: `docs/releases/v0.12.17.md`

## 0.12.16 - 2026-12-17

- Release tag: `v0.12.16`

Full notes: `docs/releases/v0.12.16.md`

## 0.12.15 - 2026-12-17

- Release tag: `v0.12.15`

Full notes: `docs/releases/v0.12.15.md`

## 0.12.14 - 2026-12-17

- Release tag: `v0.12.14`

Full notes: `docs/releases/v0.12.14.md`

## 0.12.13 - 2026-12-17

- Release tag: `v0.12.13`

Full notes: `docs/releases/v0.12.13.md`

## 0.12.12 - 2026-12-17

- Release tag: `v0.12.12`

Full notes: `docs/releases/v0.12.12.md`

## 0.12.11 - 2026-12-17

- Release tag: `v0.12.11`

Full notes: `docs/releases/v0.12.11.md`

## 0.12.10 - 2026-12-15

- Release tag: `v0.12.10`

Full notes: `docs/releases/v0.12.10.md`

## 0.12.9 - 2026-12-15

- Release tag: `v0.12.9`

Full notes: `docs/releases/v0.12.9.md`

## 0.12.8 - 2026-12-14

- Release tag: `v0.12.8`

Full notes: `docs/releases/v0.12.8.md`

## 0.12.7 - 2026-12-14

- Release tag: `v0.12.7`

Full notes: `docs/releases/v0.12.7.md`

## 0.12.6 - 2026-12-13

- Release tag: `v0.12.6`

Full notes: `docs/releases/v0.12.6.md`

## 0.12.5 - 2026-12-13

- Release tag: `v0.12.5`

Full notes: `docs/releases/v0.12.5.md`

## 0.12.4 - 2026-12-13

- Release tag: `v0.12.4`

Full notes: `docs/releases/v0.12.4.md`

## 0.12.3 - 2026-11-20

- Release tag: `v0.12.3`

Full notes: `docs/releases/v0.12.3.md`

## 0.12.2 - 2026-11-19

- Release tag: `v0.12.2`

Full notes: `docs/releases/v0.12.2.md`

## 0.12.1 - 2026-11-13

- Release tag: `v0.12.1`

Full notes: `docs/releases/v0.12.1.md`

## 0.12.0 - 2026-09-04

- Release tag: `v0.12.0`

Full notes: `docs/releases/v0.12.0.md`

## 0.12.0-dev (unreleased)

- Removed the `APPLY` write-enable flag. Public Make verbs mutate by default;
  read-only verification uses dedicated verbs and explicit CLI check modes.
  The superseded apply configuration fields, workflow intents, templates, and
  documentation command contract were removed or inverted accordingly.
- Recorded the disposable E2E make-work proof from `flext-4gh1`.

- Distribution data is declared by `project.packaged_data_paths` in
  `config/workspace.yaml`. Entries are repository-relative files or directories;
  for example, `config/deployment.yaml` ships that catalog without its governance
  siblings. Both wheel and sdist consume the same validated declaration. Missing,
  escaping, overlapping or package-colliding inputs fail before publication.
  Directory selection respects the same Hatch/VCS filters in both archives;
  individually declared files remain explicit inputs. Symlink traversal rejects
  external targets, dangling links and cycles. Scaffolds validate future data
  against their planned destinations. Undeclared root directories are never
  included implicitly.

- `deps modernize` and every other consumer of the workspace project enumeration now
  skip `.gitmodules` members that set `flext-managed` to anything other than `true`, the
  same opt-out the workspace detector already honors; a governed member with a missing
  or unreadable `pyproject.toml` still fails loud.

# Documentation

<!-- TOC START -->

- [0.12.21 - 2026-12-21](#01221-2026-12-21)
- [0.12.20 - 2026-12-20](#01220-2026-12-20)
- [0.12.19 - 2026-12-18](#01219-2026-12-18)
- [0.12.18 - 2026-12-18](#01218-2026-12-18)
- [0.12.17 - 2026-12-17](#01217-2026-12-17)
- [0.12.16 - 2026-12-17](#01216-2026-12-17)
- [0.12.15 - 2026-12-17](#01215-2026-12-17)
- [0.12.14 - 2026-12-17](#01214-2026-12-17)
- [0.12.13 - 2026-12-17](#01213-2026-12-17)
- [0.12.12 - 2026-12-17](#01212-2026-12-17)
- [0.12.11 - 2026-12-17](#01211-2026-12-17)
- [0.12.10 - 2026-12-15](#01210-2026-12-15)
- [0.12.9 - 2026-12-15](#0129-2026-12-15)
- [0.12.8 - 2026-12-14](#0128-2026-12-14)
- [0.12.7 - 2026-12-14](#0127-2026-12-14)
- [0.12.6 - 2026-12-13](#0126-2026-12-13)
- [0.12.5 - 2026-12-13](#0125-2026-12-13)
- [0.12.4 - 2026-12-13](#0124-2026-12-13)
- [0.12.3 - 2026-11-20](#0123-2026-11-20)
- [0.12.2 - 2026-11-19](#0122-2026-11-19)
- [0.12.1 - 2026-11-13](#0121-2026-11-13)
- [0.12.0 - 2026-09-04](#0120-2026-09-04)
- [0.12.0-dev (unreleased)](#0120-dev-unreleased)

<!-- TOC END -->
