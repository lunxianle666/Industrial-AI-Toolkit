"""Read the Stage 7 offline teaching word-address subset."""
from collections import Counter
from math import dist
import re

WORD=re.compile(r"([A-Z])([+-]?(?:\d+(?:\.\d*)?|\.\d+))")
G_KNOWN={0,1,2,3,4,17,20,21,28,40,43,49,53,54,55,56,57,58,59,70,71,80,81,90,91,94,97,98,99}
M_KNOWN={0,1,2,3,5,6,8,9,30}

def parse(data,dialect):
    axes=[None,None,None]
    mode=None
    plane=None
    absolute=None
    units=None
    work_offset=None
    feed_mode=None
    pending_tool=None
    tool=None
    feed=None
    rpm=None
    cycle=None
    return_mode=None
    positions=[]
    cycles=[]
    issues=[]
    tool_changes=[]
    spindle=[]
    home_returns=[]
    machine_coordinates=[]
    compensation=[]
    ends=[]
    gs=Counter()
    ms=Counter()
    areal=False
    metric,inch=(21,20) if dialect=="SIM01" else (71,70)
    for no,line in enumerate(data.splitlines(),1):
        body=re.sub(r"\([^()]*\)","",line).strip().upper().replace(" ","")
        if body in ("","%"):
            continue
        if dialect=="SIM01":
            body=re.sub(r"^:(?=\d)", "N", body)
        pairs=WORD.findall(body)
        if not pairs or "".join(a+b for a,b in pairs)!=body:
            issues.append({"line":no,"rule":"UNREADABLE_WORD"})
            continue
        value={a:float(b) for a,b in pairs}
        g_codes=[float(b) for a,b in pairs if a=="G"]
        m_codes=[float(b) for a,b in pairs if a=="M"]
        gs.update(g_codes)
        ms.update(m_codes)
        known=set("NGMOXYZIJKRFTSHDPQ")
        if set(value)-known or set(g_codes)-G_KNOWN or set(m_codes)-M_KNOWN:
            issues.append({"line":no,"rule":"UNSUPPORTED_WORD_OR_CODE","g":g_codes,"m":m_codes})
        if metric in g_codes: units="mm"
        if inch in g_codes: units="inch"
        if dialect=="SIM01" and (70 in g_codes or 71 in g_codes):
            issues.append({"line":no,"rule":"CONTROLLER_UNIT_MISMATCH"})
        if 90 in g_codes: absolute=True
        if 91 in g_codes: absolute=False
        if 17 in g_codes: plane=17
        if 94 in g_codes: feed_mode=94
        if 98 in g_codes: return_mode=98
        if 99 in g_codes: return_mode=99
        for offset in (54,55,56,57,58,59):
            if offset in g_codes: work_offset=offset
        if any(a in g_codes for a in (20,21,70,71)) and areal and units!="mm":
            issues.append({"line":no,"rule":"UNIT_CHANGED_IN_PROGRAM"})
        if "T" in value: pending_tool=int(value["T"])
        if 6 in m_codes:
            tool=pending_tool
            tool_changes.append({"line":no,"tool":tool})
        if "S" in value: rpm=value["S"]
        if 3 in m_codes: spindle.append({"line":no,"tool":tool,"rpm":rpm})
        if "F" in value: feed=value["F"]
        if 43 in g_codes: compensation.append({"line":no,"h":value.get("H")})
        for motion in (0,1,2,3):
            if motion in g_codes:
                mode=motion
        if any(k in m_codes for k in (2,30)):
            ends.append({"line":no,"m":2 if 2 in m_codes else 30,"known_program_z":axes[2]})
        if 28 in g_codes:
            home_returns.append({"line":no,"axis":sorted(set(value)&set("XYZ"))})
            axes=[None if k in value else v for k,v in zip("XYZ",axes)]
            continue
        if 53 in g_codes:
            machine_coordinates.append({"line":no,"machine_xyz":[value.get(k) for k in "XYZ"]})
            axes=[None,None,None]
            continue
        if 80 in g_codes or (cycle is not None and 0 in g_codes):
            cycle=None
            if 80 in g_codes:
                mode=None
        if 81 in g_codes:
            if not {"Z","R","F"}<=set(value):
                issues.append({"line":no,"rule":"INCOMPLETE_CYCLE"})
            cycle={k:value.get(k) for k in "ZR"}
        if cycle and (81 in g_codes or {"X","Y"}&set(value)):
            if units!="mm" or absolute is not True:
                issues.append({"line":no,"rule":"UNKNOWN_CYCLE_UNITS_OR_DISTANCE_MODE"})
            for i,k in enumerate("XY"):
                if k in value:
                    axes[i]=value[k]
            cycles.append({"line":no,"xy":axes[:2],"depth":cycle["Z"],"r_plane":cycle["R"],
                           "feed":feed,"tool":tool,"offset":work_offset,"rpm":rpm,
                           "return_mode":return_mode,"initial_z":axes[2]})
            continue
        if not ({"X","Y","Z"}&set(value)):
            continue
        areal=True
        if units!="mm" or absolute is None or mode is None:
            issues.append({"line":no,"rule":"UNKNOWN_MOTION_MODE_OR_UNITS"})
        start=axes[:]
        for i,k in enumerate("XYZ"):
            if k in value:
                if absolute is False and axes[i] is None:
                    issues.append({"line":no,"rule":"INCREMENTAL_FROM_UNKNOWN_ORIGIN"})
                axes[i]=(axes[i]+value[k]) if absolute is False and axes[i] is not None else value[k]
        move={"line":no,"mode":mode,"xyz":axes[:],"start":start,"feed":feed,"tool":tool,"rpm":rpm,
              "absolute":absolute,"offset":work_offset}
        if mode in (2,3):
            if plane!=17 or None in start[:2] or None in axes[:2] or not ({"I","J"}&set(value)):
                issues.append({"line":no,"rule":"UNRESOLVED_ARC"})
            else:
                center=[start[0]+value.get("I",0.),start[1]+value.get("J",0.)]
                err=abs(dist(start[:2],center)-dist(axes[:2],center))
                move["arc_xy"]=center
                if err>0.002:
                    issues.append({"line":no,"rule":"ARC_RADIUS_MISMATCH","mm":err})
        positions.append(move)
    if cycle is not None:
        issues.append({"line":None,"rule":"CYCLE_NOT_CANCELLED"})
    if not ends:
        issues.append({"line":None,"rule":"MISSING_PROGRAM_END"})
    if units!="mm":
        issues.append({"line":None,"rule":"NO_VERIFIED_METRIC_MODE"})
    return {"completion":ends,"units":units,"work_offset":work_offset,"feed_mode":feed_mode,
            "moves":positions,"cycles":cycles,"rules_failed":issues,"tools":tool_changes,"spindle":spindle,
            "machine_reference_return":home_returns,"machine_coordinate_blocks":machine_coordinates,
            "tool_length_compensation":compensation,
            "g_words":gs,"m_words":ms}

