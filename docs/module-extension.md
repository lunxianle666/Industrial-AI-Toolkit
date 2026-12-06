# Module extension

1. Place a module in its own directory and give it a stable registry key in `manifests/modules.json`. Record its relative entry path, public source, pinned version, dependencies, capability boundary, and operating permissions.
2. Use a separate Python environment for optional dependencies. Add wheel hashes and upstream notices where applicable. Keep mutable settings, generated indexes and proprietary data in user-owned locations.
3. If a module provides a new executable operation, wire it into the CLI in `core/toolkit.py`. The registry describes discovery and enabled state. It does not dynamically load commands.
4. Verify the module from the candidate archive. Exercise discovery, disable, enable, and rollback on an installed copy. Test a valid sample and a deliberate failure, then verify that inputs retain their hashes.
5. For replacement, install the new snapshot with update.ps1, run the same checks, and record the prior release ID and evidence before sharing results.
