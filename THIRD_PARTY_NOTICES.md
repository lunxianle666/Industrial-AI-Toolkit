# Third-party notices

| Component | Source and terms | Contents |
| --- | --- | --- |
| nxopen-journal | [Pinned source](https://github.com/EVOL233awa/nxopen-journal/tree/34b57f0cc012aa8dd6cb54264e607faecbeaa004), MIT | Selected journal helpers. Retains [license](skills/nxopen-journal/LICENSE), [notice](skills/nxopen-journal/NOTICE), and [trademark statement](skills/nxopen-journal/TRADEMARK.md). |
| nxopen-mcp | [Pinned source](https://github.com/mingfeng6684/nxopen-mcp/tree/7a9d7cc0e4f158a545c8e2c4953cf32f05df20d5), MIT | Selected source and original [license](integrations/nxopen-mcp/LICENSE). The toolkit's offline entry is in integrations/launch_nxopen_mcp.py. The packaged build metadata lists only the selected wheel package. |
| VTK and NumPy | [VTK](https://vtk.org/about/#license), [NumPy](https://numpy.org/doc/stable/license.html) | Optional PyPI installations. [Lock and hashes](manifests/wheels-vtk.json). Wheel notices for previously reviewed contents are under licenses/vtk-numpy. |
| MCP Python dependencies | [Pinned PyPI releases and hashes](manifests/wheels-mcp.json) | Optional PyPI installations. Reviewed available wheel notices are under licenses/mcp-python. For complete terms, consult each source distribution or wheel and upstream notices. |
| Siemens NX and NX Open | [Siemens terms](https://www.siemens.com/en-us/terms-of-use/) and applicable separately agreed terms | Licensed external software and documentation. Build the offline index from documents available to you under your license. |

The installer ZIP contains source and notices. Obtain optional wheel binaries from official sources using the hash locks. Siemens, NX and associated marks are the property of their respective owners.

The adapted nxopen-mcp files are README.md, src/nxopen_mcp/cli.py, src/nxopen_mcp/server.py, src/nxopen_mcp/indexer/build.py and src/nxopen_mcp/indexer/embedder.py, relative to integrations/nxopen-mcp. The original MIT license and underlying copyright remain in force.

The MCP lock includes certifi under MPL-2.0 with its enclosed wheel notice. The sqlite-vec wheel is obtained independently from [PyPI](https://pypi.org/project/sqlite-vec/0.1.9/). See its upstream terms for redistribution.
