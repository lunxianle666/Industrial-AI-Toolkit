"""Make one disposable NX12 solid and record the embedded runtime."""
import json
import os
import sys
from pathlib import Path

import NXOpen
import NXOpen.Features

work = Path(os.environ["TOOLKIT_NX_WORK"])
session = NXOpen.Session.GetSession()
part_path = work / "doctor_block.prt"
if part_path.exists():
    raise FileExistsError(str(part_path))
part = session.Parts.NewDisplay(str(part_path), NXOpen.Part.Units.Millimeters)
builder = part.Features.CreateBlockFeatureBuilder(NXOpen.Features.Feature.Null)
try:
    builder.SetOriginAndLengths(NXOpen.Point3d(0.0,0.0,0.0), "10", "8", "4")
    builder.CommitFeature()
finally:
    builder.Destroy()
part.Save(NXOpen.BasePart.SaveComponents.TrueValue,NXOpen.BasePart.CloseAfterSave.FalseValue)
assert part_path.is_file()
solid_count = sum(body.IsSolidBody for body in part.Bodies)
with (work / "nx_smoke.json").open("x", encoding="utf-8") as report:
    json.dump({"python":".".join(map(str,sys.version_info[:3])),"solid_count":solid_count},report)

