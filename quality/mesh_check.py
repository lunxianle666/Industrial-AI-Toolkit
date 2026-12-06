"""Optional read-only mesh check for a fixed host VTK/NumPy runtime."""
import argparse
import hashlib
from importlib import metadata
import json
import math
from pathlib import Path
import struct
import sys
from time import perf_counter


VERSION = "1.0.0"
LOCK = {"numpy": "2.5.3", "vtk": "9.6.2"}
MERGE_MM = 1e-5
MAX_FACETS = 1_000_000
MAX_BYTES = 192 * 1024 ** 2


class Unknown(Exception):
    """The input cannot support a trustworthy measured mesh volume."""


def load_triangles(path, report, np):
    with path.open("rb") as stream:
        content = stream.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise Unknown("INPUT_SIZE_LIMIT")
    report.update(input=path.name, input_bytes=len(content),
                  input_sha256=hashlib.sha256(content).hexdigest())
    if path.suffix.lower() == ".json":
        data = json.loads(content)
        if not isinstance(data, dict) or not isinstance(data.get("vertices"), list):
            raise Unknown("INVALID_TRIANGLE_JSON")
        declared = data.get("facet_count")
        if (type(declared) is not int or not 0 < declared <= MAX_FACETS
                or declared != len(data["vertices"])):
            raise Unknown("INVALID_FACET_COUNT")
        if data.get("unit", "mm") != "mm" or data.get("units", "mm") != "mm":
            raise Unknown("FILE_UNIT_CONFLICT")
        array = np.asarray(data["vertices"])
        if array.dtype.kind not in "fiu" or array.shape != (declared, 3, 3):
            raise Unknown("INVALID_TRIANGLE_ARRAY")
    elif path.suffix.lower() == ".stl":
        if len(content) < 84:
            raise Unknown("INVALID_BINARY_STL")
        count, = struct.unpack_from("<I", content, 80)
        if not 0 < count <= MAX_FACETS or len(content) != 84 + 50 * count:
            raise Unknown("INVALID_OR_UNSUPPORTED_BINARY_STL")
        dtype = np.dtype([("normal", "<f4", (3,)), ("xyz", "<f4", (3, 3)), ("attribute", "<u2")])
        array = np.frombuffer(content, dtype=dtype, count=count, offset=84)["xyz"]
    else:
        raise Unknown("UNSUPPORTED_INPUT")
    if not np.isfinite(array).all():
        raise Unknown("NON_FINITE_COORDINATE")
    return np.ascontiguousarray(array, dtype=np.float64)


def create_polydata(vertices, np):
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkCleanPolyData

    pts = vtkPoints()
    pts.SetData(numpy_to_vtk(vertices.reshape(-1, 3), deep=True))
    count = 3 * len(vertices)
    cells = vtkCellArray()
    offsets = np.arange(0, count + 1, 3, dtype=np.int64)
    indices = np.arange(count, dtype=np.int64)
    cells.SetData(numpy_to_vtkIdTypeArray(offsets, deep=True), numpy_to_vtkIdTypeArray(indices, deep=True))
    poly = vtkPolyData()
    poly.SetPoints(pts)
    poly.SetPolys(cells)

    clean = vtkCleanPolyData()
    clean.SetInputData(poly)
    clean.ToleranceIsAbsoluteOn()
    clean.SetAbsoluteTolerance(MERGE_MM)
    clean.ConvertPolysToLinesOff()
    clean.ConvertLinesToPointsOff()
    clean.Update()
    return clean.GetOutput()


def edge_count(poly, *, boundary):
    from vtkmodules.vtkFiltersCore import vtkFeatureEdges
    edges = vtkFeatureEdges()
    edges.SetInputData(poly)
    edges.SetBoundaryEdges(boundary)
    edges.SetNonManifoldEdges(not boundary)
    edges.ManifoldEdgesOff()
    edges.FeatureEdgesOff()
    edges.Update()
    return edges.GetOutput().GetNumberOfCells()


def closed_volume(poly, np, report):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkFiltersCore import vtkMassProperties, vtkPolyDataConnectivityFilter

    shells = vtkPolyDataConnectivityFilter()
    shells.SetInputData(poly)
    shells.SetExtractionModeToAllRegions()
    shells.Update()
    report["connected_surfaces"] = shells.GetNumberOfExtractedRegions()
    cells = vtk_to_numpy(poly.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    nodes = vtk_to_numpy(poly.GetPoints().GetData())
    a = cells.ravel()
    b = cells[:, [1, 2, 0]].ravel()
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    order = np.lexsort((hi, lo))
    start = np.r_[0, 1 + np.flatnonzero((np.diff(lo[order]) != 0) | (np.diff(hi[order]) != 0))]
    residual = np.add.reduceat(np.where(a[order] < b[order], 1, -1), start)
    report["orientation_conflicts"] = int(np.count_nonzero(residual))
    if report["orientation_conflicts"]:
        raise Unknown("INCONSISTENT_EDGE_WINDING")
    triangles = nodes[cells]
    ab = triangles[:, 1] - triangles[:, 0]
    ac = triangles[:, 2] - triangles[:, 0]
    if np.any(np.linalg.norm(np.cross(ab, ac), axis=1) <= 1e-14):
        raise Unknown("DEGENERATE_TRIANGLE")

    center = (nodes.min(axis=0) + nodes.max(axis=0)) * .5
    shifted = triangles - center
    signed = float(np.einsum("ij,ij->i", shifted[:,0], np.cross(shifted[:,1], shifted[:,2])).sum()/6.)
    if not math.isfinite(signed) or abs(signed) <= 1e-8:
        raise Unknown("NEGLIGIBLE_OR_INVALID_SIGNED_VOLUME")
    if report["connected_surfaces"] != 1:
        report["diagnostic_facet_integral_mm3"] = abs(signed)
        raise Unknown("DISCONNECTED_SURFACE_OR_NESTING_UNVERIFIED")

    mass = vtkMassProperties()
    mass.SetInputData(poly)
    mass.Update()
    volume = mass.GetVolume()
    projected = mass.GetVolumeProjected()
    if (not math.isfinite(volume) or not math.isfinite(projected) or volume <= 0
            or abs(volume - abs(projected)) > max(1e-5, volume * 1e-6)):
        raise Unknown("PROJECTED_VOLUME_DID_NOT_AGREE")
    return volume


def measure(path, report):
    import numpy as np
    from vtkmodules.vtkCommonCore import vtkVersion
    if np.__version__ != LOCK["numpy"] or vtkVersion.GetVTKVersion() != LOCK["vtk"]:
        raise Unknown("RUNTIME_VERSION_MISMATCH")
    vertices = load_triangles(path, report, np)
    poly = create_polydata(vertices, np)
    report.update(open_edges=edge_count(poly, boundary=True),
                  nonmanifold_edges=edge_count(poly, boundary=False),
                  bounds_mm=list(poly.GetBounds()),
                  input_facets=len(vertices), measured_facets=poly.GetNumberOfPolys())
    if report["open_edges"] or report["nonmanifold_edges"]:
        raise Unknown("OPEN_OR_NONMANIFOLD_MESH")
    if not report["measured_facets"] or report["input_facets"] != report["measured_facets"]:
        raise Unknown("TRIANGLES_LOST_DURING_VERTEX_MERGE")
    return closed_volume(poly, np, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path)
    parser.add_argument("--enable", action="store_true", help="opt in to the optional check")
    parser.add_argument("--unit", metavar="mm", help="explicitly attest the source coordinate unit")
    args = parser.parse_args()
    start = perf_counter()
    result = {"schema": "toolkit.mesh_check.v1", "module_version": VERSION, "status": "UNKNOWN",
              "volume_mm3": None, "merge_tolerance_mm": MERGE_MM, "read_only": True,
              "measurement_scope": "submitted triangulated mesh; manufacturing safety not evaluated",
              "python": sys.version.split()[0]}
    code = 2
    try:
        if not args.enable:
            result.update(status="DISABLED", reason="EXPLICIT_OPT_IN_REQUIRED", dependencies_loaded=False)
            code = 0
        else:
            if not (sys.version_info[:2] == (3, 12) and sys.flags.isolated and sys.dont_write_bytecode):
                raise Unknown("REQUIRE_ISOLATED_HOST_PYTHON312_WITH_MINUS_I_MINUS_B")
            if args.unit != "mm":
                raise Unknown("UNIT_UNKNOWN_OR_UNSUPPORTED")
            if args.input is None:
                raise Unknown("INPUT_REQUIRED")
            measured = {pkg:metadata.version(pkg) for pkg in LOCK}
            result["packages"] = measured
            if measured != LOCK:
                raise Unknown("DEPENDENCY_LOCK_MISMATCH")
            result["volume_mm3"] = measure(args.input, result)
            result.update(status="PASS", reason="SINGLE_CLOSED_WOUND_MESH")
            code = 0
    except metadata.PackageNotFoundError:
        result["reason"] = "DEPENDENCY_MISSING"
    except ImportError:
        result["reason"] = "DEPENDENCY_IMPORT_FAILED"
    except Unknown as exc:
        result["reason"] = str(exc)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError, RuntimeError):
        result["reason"] = "INPUT_READ_OR_PARSE_ERROR"
    result["elapsed_ms"] = (perf_counter() - start) * 1000
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
