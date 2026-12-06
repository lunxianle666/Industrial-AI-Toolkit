# Industrial AI Toolkit v1.0.0-preview.1

[简体中文](README.zh-CN.md)

An open, modular and extensible AI automation toolkit for industrial CAD, CAM, mold design and engineering workflows.

This preview uses the `LIMITED_VALIDATION_PREVIEW` channel. The Windows toolkit includes core deployment commands and offline teaching checks. Optional modules provide VTK mesh checks, exact NX Open API lookup using locally licensed documents, and journal execution with licensed NX 12.

## Quick start

Use a fresh directory and x64 CPython 3.12. Compare the installer ZIP with the supplied SHA-256 before extracting it. Run these commands from the extracted directory.

```powershell
.\verify.ps1
.\install.ps1 --home 'C:\Toolkit Lab'
.\doctor.ps1 --home 'C:\Toolkit Lab' --no-auto-nx
.\toolkit.ps1 discover --home 'C:\Toolkit Lab'
.\toolkit.ps1 nc-check --home 'C:\Toolkit Lab' --input .\examples\OFFLINE_SYNTHETIC_INPUT.nc.txt
```

The teaching NC sample is offline only. Expect LIMITED. See [installation and recovery](docs/deployment.md) and [teaching examples](examples/README.md).

The [release notes](docs/release-notes.en.md) describe the Stage 8 teaching results and RC1 deployment evidence. The [capability guide](docs/capabilities.md) and [known limitations](docs/known-limitations.md) describe the scope of the tests. Industrial production readiness is **NOT_VERIFIED**.

The first-party material is licensed under Apache-2.0. See the [copyright notice](NOTICE). See [license scope](docs/licenses.md) and [third-party notices](THIRD_PARTY_NOTICES.md).
