from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.io import netcdf_file


def create_fixture(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    path = root / "synthetic-test.nc"
    layout = [(month, float_index, cycle) for month in (1, 3, 7)
              for float_index in range(8) for cycle in range(3)]
    n, levels = len(layout), 26
    with netcdf_file(path, "w") as file:
        file.createDimension("DATA_TYPE_LENGTH",22)
        kind=file.createVariable("DATA_TYPE","c",("DATA_TYPE_LENGTH",))
        kind[:]=np.frombuffer(b"FLOATCHAT_TEST_FIXTURE",dtype="S1")
        for name, size in (("N_PROF", n), ("N_LEVELS", levels), ("WMO", 8),
                           ("PARAM", 4), ("NAME", 8)):
            file.createDimension(name, size)

        def put(name, kind, dims, data, **attrs):
            var = file.createVariable(name, kind, dims)
            for key, value in attrs.items():
                setattr(var, key, value)
            var[:] = data

        def chars(strings, size):
            return np.array([list(s.ljust(size).encode("ascii")) for s in strings], dtype="u1").view("S1")

        def index(name, kind, data, **attrs):
            put(name, kind, ("N_PROF",), data, **attrs)

        modes = ["D" if i % 2 else "R" for _, i, _ in layout]
        index("DATA_MODE", "c", modes)
        index("DIRECTION", "c", ["A"]*n)
        index("CYCLE_NUMBER", "i", [month*10+c for month, i, c in layout])
        index("POSITION_QC", "c", ["1"]*(n-1)+["4"])
        index("JULD_QC", "c", ["1"]*n)
        index("JULD", "d", [(datetime(2023, month, 3 + 9*c) - datetime(1950,1,1)).days
                             for month, i, c in layout],
              units="days since 1950-01-01 00:00:00", calendar="gregorian")
        index("LATITUDE", "d", [i*0.8-2 if month==3 else 11.3+i*0.94+c*.24 for month,i,c in layout])
        index("LONGITUDE", "d", [63+i*1.0+c*.35 for _,i,c in layout])
        put("PLATFORM_NUMBER", "c", ("N_PROF","WMO"), chars([str(9900000+i) for _,i,_ in layout], 8))
        params = ["PRES", "TEMP", "PSAL", "DOXY"]
        put("STATION_PARAMETERS", "c", ("N_PROF", "PARAM", "NAME"),
            np.tile(chars(params, 8), (n, 1, 1)))
        put("PARAMETER_DATA_MODE", "c", ("N_PROF", "PARAM"),
            np.array([[m,m,m,"D" if i%3==0 else "R"] for m,(_,i,_) in zip(modes,layout)], dtype="S1"))
        grid = np.array([[7+21*j + i*.1 for j in range(levels)] for _,i,c in layout])
        temp = np.array([13+(14+(month==7)*1.8)*np.exp(-grid[k]/144) + i*.16 + c*.11
                         for k,(month,i,c) in enumerate(layout)])
        sal = np.array([34.6+1.5*np.exp(-grid[k]/330) + i*.023 - month*.017
                        for k,(month,i,c) in enumerate(layout)])
        for name, data, units in [("PRES",grid,"decibar"),("TEMP",temp,"degree_Celsius"),
                                  ("PSAL",sal,"psu"),("DOXY",210-grid*.21,"micromole/kg")]:
            dims = ("N_PROF","N_LEVELS")
            qc = np.full(data.shape, b"1")
            qc[0,1] = b"4"
            put(name,"d",dims,data,units=units)
            put(name+"_QC","c",dims,qc)
            put(name+"_ADJUSTED","d",dims,data if name=="PRES" else data+.015,units=units)
            put(name+"_ADJUSTED_QC","c",dims,qc)
            put(name+"_ADJUSTED_ERROR","d",dims,np.full(data.shape,.02),units=units)
    return path
