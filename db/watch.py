"""Application-owned tables. No public PostgREST access."""
from sqlalchemy import Table, Column as C, Index, String as S, Float, Boolean, JSON
from db.store import metadata

def key(name="id"):
    return C(name,S(80),primary_key=True)

def data():
    return C("data",JSON,nullable=False)

screens=Table("ocean_screens",metadata,key("revision"),key("profile"),key("parameter"),
    C("measured",S(35),nullable=False),C("received",S(35),nullable=False),data())
Index("watch_time",screens.c.revision,screens.c.parameter,screens.c.measured)
rules=Table("watch_rules",metadata,key(),C("owner",S(64),index=True),C("created",Float),data())
alerts=Table("watch_alerts",metadata,key(),C("owner",S(64),index=True),C("rule",S(64),index=True),
    C("created",Float),C("delivery",S(30)),data())
projects=Table("research_projects",metadata,key(),C("owner",S(64),index=True),data())
members=Table("research_members",metadata,key("project"),key("member"),C("role",S(15)),C("expires",Float))
items=Table("research_items",metadata,key(),C("project",S(64),index=True),C("created",Float),data())
tables=[screens,rules,alerts,projects,members,items]
