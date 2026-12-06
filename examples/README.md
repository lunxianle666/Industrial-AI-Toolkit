# 教学示例 / Teaching examples

All inputs shipped here are synthetic. The two tetrahedron fixtures are four-point analytical meshes authored for this release candidate. The NC inputs are miniature offline text fixtures with no vendor or production source. The native workflow recipes below use invented dimensions and require a licensed NX installation. Check actual native results on the stated environment.

| Workflow | Exercise and evidence |
| --- | --- |
| AI tool discovery | In a fresh project, run `toolkit.ps1 register --project <workspace>`. Give a new Codex chat the toolkit entry point and a copy of the NC sample. Ask it to use discover, pick an offline module, and report the input SHA-256 and decision. |
| NX Open API lookup | Follow [deployment](../docs/deployment.md) to rebuild a local exact index and register project MCP. Request the signature of `NXOpen.PartCollection.NewDisplay`. Compare it against the local documentation for your NX version. |
| Parametric CAD | Run doctor with a new ASCII probe directory to build its 10 × 8 × 4 mm primitive. Treat this as a native smoke test. For a parametric exercise, use a trusted journal on a new part to drive a 20 mm diameter × 12 mm high boss, change it to 30 mm × 15 mm, and reopen both versions to check driving dimensions. |
| Mold core and cavity | In NX, build a synthetic 40 × 30 × 12 mm stock and a 20 × 12 × 5 mm insert with clearance recorded separately. Save core and cavity as separate bodies. Compare a nominal arrangement and a deliberately interfering position. Record both volume and interference reach. |
| Drawing and BOM | Use the synthetic insert to create one sheet with orthographic views and associated size dimensions. Reopen the model and sheet after a dimension change. Compare a one-row BOM by part identifier, quantity, and revision. |
| Multi-operation CAM | On a disposable copy of the synthetic stock, create three teaching operations covering facing, pocket roughing, and finishing. Save the setup, reopen it independently, and record the operation names and whether each retains path events. Perform offline observations only. |
| Independent VTK checks | After enabling vtk-mesh, pass `tetra-closed.json` and `tetra-open.json` to `mesh-check --unit mm`. The closed case has volume 1/6 mm³ and the open case must return UNKNOWN with no trusted volume. |
| Offline NC and withheld release | Run nc-check on `OFFLINE_SYNTHETIC_INPUT.nc.txt` and `OFFLINE_AMBIGUOUS.nc.txt`. Expect LIMITED and UNKNOWN respectively. Record the unchanged input hashes and keep both samples offline. |
| Install, restore and replace | Use two empty installation roots and the [version guide](../docs/version-management.md). Verify the release ID after backup, restore, update, rollback and module disable. |
