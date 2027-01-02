# CHANGELOG тела «assembly-protocol»
# Формат: Keep a Changelog, даты UTC, каждое изменение = факт (SHA), не намерение.
# Генерируется из релизной базы (М-27); релизы дома уже стоят — база не пустая.

## [Unreleased]
### Added
- PR #9: fail-closed Assembly v7 witness verifier. Payload SHA-256 is recomputed; Ed25519 verification requires an external trusted public key bound to a trusted executor ID. Negative tests cover payload/key/signature tampering, absent trust root, timeout and nonzero exit.
- CI now runs the adversarial Python suite and publishes NOT_CERTIFIED; it does not claim independent execution or ZAPLAT-6 quorum.
### Changed
### Fixed

<!--
Шаблон записи:
## [x.y.z] - 2026-12-DD
### Added
- что добавлено (SHA коммита, issue)
-->
