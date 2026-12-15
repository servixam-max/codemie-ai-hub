# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

## Current Status
- Application for free open-source code signing through **SignPath Foundation** is configured and in progress.
- Official release binaries built via GitHub Actions (`.github/workflows/release.yml`) will carry an Authenticode signature issued to **SignPath Foundation** once active.
- Every release additionally ships cryptographic checksums (`SHA256SUMS.txt`) so users can verify downloads bit-for-bit before execution.

## Scope — What is Signed
- **Covered artifacts**: Only the official Windows executables built directly from tagged releases in this repository (`CodeMie-AI-Hub.exe` and `Instalador-CodeMie-AI-Hub-<version>.exe`).
- **Exclusions**: Third-party runtime dependencies, upstream CLI packages, or local development builds are not re-signed under the project's identity.

## Team Roles & Responsibilities
In compliance with SignPath Foundation security policies, all roles below require Multi-Factor Authentication (MFA) on both GitHub and SignPath:
- **Authors & Committers**: `@servixam-max`
- **Reviewers**: `@servixam-max`
- **Signing Approvers**: `@servixam-max` (manually inspects build provenance before approving production release signing)

## Build Provenance & Key Security
- Official release artifacts are built exclusively on ephemeral **GitHub-hosted Windows runners** (`windows-latest`), never on personal developer machines.
- Signing keys are stored inside SignPath's hardware security module (HSM) and never leave SignPath or enter the repository.
