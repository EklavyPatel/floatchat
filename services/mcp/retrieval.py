from functools import lru_cache
import hashlib
import os
import re

from db.store import records

VERSION="argo-method-v1"
EMBEDDING_MODEL=os.getenv("EMBEDDING_MODEL","sentence-transformers/all-MiniLM-L6-v2")
MODEL_REVISION=os.getenv("EMBEDDING_REVISION","c9745ed1d9f207416be6d2e6f8de32d1f16199bf")
DOCUMENTS=[
    dict(id="argo-profile", title="Argo profiles", kind="method",
         url="https://argo.ucsd.edu/data/data-from-gdacs/",
         text="An Argo float periodically records measurements at a range of pressures. A profile is one vertical series. Float positions are reported observations."),
    dict(id="argo-qc",title="Quality flags and data modes",kind="method",
         url="https://argo.ucsd.edu/data/how-to-use-argo-files/",
         text="Argo QC 1 denotes good data. Real-time mode R uses the raw field. Adjusted A and delayed D use adjusted fields. For this app, BGC must be adjusted."),
    dict(id="gsw-depth",title="Depth from pressure",kind="method",
         url="https://www.teos-10.org/pubs/gsw/html/gsw_z_from_p.html",
         text="Sea pressure is in dbar. FloatChat derives metres below sea level using the negative of GSW height from sea pressure and latitude."),
    dict(id="argo-salinity",title="Practical salinity",kind="method",
         url="https://argo.ucsd.edu/data/how-to-use-argo-files/",
         text="PSAL is practical salinity on PSS-78, a conductivity-based scale. TEMP is in-situ temperature. DOXY is dissolved oxygen and CHLA is chlorophyll-a."),
    dict(id="argo-doi",title="Data citation",kind="method",url="https://doi.org/10.17882/42182",
         text="Argo float data and metadata from Global Data Assembly Centre, Argo GDAC, SEANOE."),
]


@lru_cache(maxsize=1)
def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(EMBEDDING_MODEL,revision=MODEL_REVISION)


def collection(revision,create=False):
    import chromadb
    if host:=os.getenv("CHROMA_HOST"):
        client=chromadb.HttpClient(host=host,port=int(os.getenv("CHROMA_PORT","8000")))
    else:
        client=chromadb.PersistentClient(path=os.getenv("CHROMA_PATH","data/chroma"))
    name=VERSION+"-"+revision
    return (client.get_or_create_collection if create else client.get_collection)(name,embedding_function=None)


def index_snapshot(con,manifest):
    revision=manifest["revision"]
    items=list(DOCUMENTS)
    items.append(dict(id="snapshot",title="Snapshot coverage",kind="coverage",url=DOCUMENTS[-1]["url"],
                      text=f"{revision}: {manifest['profiles']} profiles from {manifest['dates'][0]} through {manifest['dates'][1]}"))
    grouped={}
    for p in records(con,revision):
        grouped.setdefault(p["wmo"],[]).append(p)
    for wmo,points in grouped.items():
        items.append(dict(id="float-"+wmo,title="WMO "+wmo,kind="float",
                          url=points[-1]["source_url"] or DOCUMENTS[0]["url"],
                          text=f"WMO {wmo}. {len(points)} profiles from {points[0]['time']} to {points[-1]['time']}. "
                          f"Last reported near {points[-1]['lat']:.2f}°, {points[-1]['lon']:.2f}°."))
    index=collection(revision,True)
    docs=[d["text"] for d in items]
    ids=[d["id"] for d in items]
    index.upsert(ids=ids,documents=docs,
                 embeddings=model().encode(docs,normalize_embeddings=True).tolist(),
                 metadatas=[{"url":d["url"],"title":d["title"],"kind":d["kind"],
                              "content_hash":hashlib.sha256(d["text"].encode()).hexdigest()} for d in items])
    if obsolete:=set(index.get()["ids"])-set(ids):
        index.delete(ids=sorted(obsolete))
    return {"indexed":len(ids),"revision":revision,"collection":VERSION+"-"+revision}


def retrieve(message, revision):
    if os.getenv("VECTOR_ENABLED")=="1":
        try:
            index=collection(revision)
            exact=re.search(r"\b[0-9]{5,8}\b",message)
            if exact:
                item=index.get(ids=["float-"+exact[0]])
                if item["ids"]:
                    return [dict(id=item["ids"][0],text=item["documents"][0],**item["metadatas"][0])],"semantic+exact"
            results=index.query(query_embeddings=model().encode([message],normalize_embeddings=True).tolist(),n_results=3)
            return [dict(id=i,text=d,**m) for i,d,m in
                    zip(results["ids"][0],results["documents"][0],results["metadatas"][0])],"semantic"
        except Exception:
            pass
    words=set(re.findall(r"[a-z]+",message.lower()))
    ranked=sorted(DOCUMENTS,key=lambda d:-len(words & set(re.findall(r"[a-z]+",(d["title"]+" "+d["text"]).lower()))))
    return ranked[:3],"local definitions"
