import csv
from datetime import datetime, timezone
from io import BytesIO, StringIO
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from scipy.io import netcdf_file

from .contracts import DOI, METHOD

COLUMNS = ("profile_id","wmo","cycle","time","lon","lat","source_index","level","pressure_dbar",
           "depth_m","variable","value","unit","source_unit","qc","pressure_qc","mode","position_qc","time_qc",
           "value_field","pressure_field","error","pressure_error","source_file","source_url","snapshot","fixture")
ATTRS = {"lon":("longitude","degrees_east"),"lat":("latitude","degrees_north"),
         "pressure_dbar":("sea_water_pressure","dbar"),"depth_m":("depth","m"),
         "time":("time","seconds since 1970-01-01 00:00:00 UTC")}
INTS = {"cycle","source_index","level","fixture"}
NUMERIC = {"lon","lat","pressure_dbar","depth_m","value","error","pressure_error"}
MAX_EXPORT_ROWS=100_000


def methods(summary,scope=None):
    return dict(
        method=METHOD, snapshot=summary["snapshot"], filters=summary["filters"], scope=scope or {"type":"active result"},
        exclusions=summary["excluded"], sources=summary["sources"], counts=summary["counts"],
        attribution="Argo float data and metadata from Global Data Assembly Centre (Argo GDAC), SEANOE",
        doi=DOI, qc="QC 1 for position, UTC time, selected pressure and variable. R uses raw, A/D adjusted.",
        depth=summary["depth_engine"] + ". Depth is positive down and derived from pressure with profile latitude.",
        bins="Depth bins are anchored at depth_min, left-closed and right-open. Final upper boundary is inclusive. "
             "Median of within-profile medians. IQR across profile medians.",
        time="UTC calendar days. Inclusive starts and exclusive ends.",
        synthetic_fixture=summary["snapshot"]["fixture"],
    )


def ascii_text(text):
    value=str(text).replace("µ","u").replace("°","deg ").replace("³","^3").replace("−","-")
    return unicodedata.normalize("NFKD",value).encode("ascii","replace").decode()


def table(rows,columns,delimiter=",",ascii_only=False):
    out=StringIO()
    csv_out=csv.DictWriter(out,fieldnames=columns,delimiter=delimiter,extrasaction="ignore",lineterminator="\n")
    csv_out.writeheader()
    for row in rows:
        selected={}
        for k in columns:
            value=row.get(k)
            if isinstance(value,str):
                if value.startswith(("=","+","-","@","\t","\r")):
                    value="'"+value
                if ascii_only:
                    value=ascii_text(value)
            selected[k]=value
        csv_out.writerow(selected)
    return out.getvalue().encode("ascii" if ascii_only else "utf8")


def nc_subset(rows,meta):
    with TemporaryDirectory() as tmp:
        file=Path(tmp)/"subset.nc"
        with netcdf_file(file,"w",version=2) as nc:
            nc.title="FloatChat derived Argo observation subset"
            nc.Conventions="CF-1.10"
            nc.source_doi=DOI
            nc.float_chat_snapshot=meta["snapshot"]["revision"]
            nc.synthetic_fixture=int(meta["synthetic_fixture"])
            nc.method_json=json.dumps(meta,ensure_ascii=True)
            nc.createDimension("obs",len(rows) or None)
            for key in COLUMNS:
                if key in NUMERIC or key in INTS or key=="time":
                    var=nc.createVariable(key,"i" if key in INTS else "d",("obs",))
                    if key in ATTRS:
                        var.standard_name,var.units=ATTRS[key]
                    if key=="depth_m":
                        var.positive="down"
                    if key=="value":
                        units={r["unit"] for r in rows}
                        if len(units)==1:
                            var.units=ascii_text(next(iter(units)))
                        var.coordinates="time lon lat depth_m"
                    if key=="time":
                        var.calendar="proleptic_gregorian"
                        values=[datetime.fromisoformat(r[key]).timestamp() for r in rows]
                    else:
                        values=[r.get(key) if r.get(key) is not None else np.nan for r in rows]
                    if key not in INTS:
                        var._FillValue=np.float64(np.nan)
                    if rows:
                        var[:]=values
                else:
                    values=[str(row.get(key) or "").encode("utf8") for row in rows]
                    width=max(1,max(map(len,values),default=0))
                    name=f"n_{key}"
                    nc.createDimension(name,width)
                    var=nc.createVariable(key,"c",("obs",name))
                    var._Encoding="utf-8"
                    if rows:
                        var[:]=np.frombuffer(b"".join(v.ljust(width,b"\x00") for v in values),dtype="S1").reshape(len(rows),width)
        return file.read_bytes()


def export(summary,rows,fmt,scope=None):
    if len(rows)>MAX_EXPORT_ROWS:
        raise ValueError("Export exceeds 100,000 rows. Narrow the date, depth or evidence scope.")
    meta=methods(summary,scope)
    if fmt=="netcdf":
        return nc_subset(rows,meta),"application/x-netcdf","floatchat.nc"
    if fmt=="recipe":
        return json.dumps({"snapshot":summary["snapshot"]["revision"],"filters":summary["filters"],
                           "method":METHOD},indent=2).encode(),"application/json","floatchat-recipe.json"
    out=BytesIO()
    with ZipFile(out,"w",ZIP_DEFLATED) as archive:
        if fmt=="summary":
            values=[dict(b,group=g["label"],units=", ".join(g["units"])) for g in summary["groups"] for b in g["bins"]]
            fields=("group","bin","min","max","median","q1","q3","profile_count","float_count","sparse","units")
            archive.writestr("depth_bins.csv", table(values,fields))
        else:
            archive.writestr("observations.tsv" if fmt=="tsv" else "observations.csv",
                             table(rows,COLUMNS,"\t" if fmt=="tsv" else ",",fmt=="tsv"))
        archive.writestr("methods.json",json.dumps(meta,indent=2,ensure_ascii=False))
    return out.getvalue(),"application/zip",f"floatchat-{fmt}.zip"
