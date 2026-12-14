import asyncio

from apps.api import gemini
from apps.api.conversation import Plan, output


def test_gemini_query_and_image(client_factory,monkeypatch):
    seen=[]
    async def generate(schema, instruction, payload, image=None):
        seen.append(schema)
        if schema is Plan:
            assert "secret-test" not in str(payload)
            return output("find_profiles",["PSAL"])
        assert image.startswith(b"\x89PNG")
        return schema(focus="depth",evidence_ids=[g["id"] for g in payload["groups"]])
    monkeypatch.setattr(gemini,"generate",generate)
    async def check():
        async with client_factory("argo") as c:
            monkeypatch.setenv("GEMINI_API_KEY","secret-test")
            assert (await c.get("/api/v1/catalog")).json()["provider"]=="Gemini"
            result=(await c.post("/api/v1/chat",json={"message":"Salinity"})).json()
            assert result["provider"]=="Gemini"
            assert result["analysis"]["counts"]["rows"]==236
            explanation=(await c.post("/api/v1/chat",json={"message":"Explain this chart",
                         "analysis_id":result["analysis"]["id"]})).json()
            assert explanation["provider"].startswith("Gemini")
            assert "PSS-78" in explanation["message"]
            assert "secret-test" not in str(explanation)
            assert len(seen)==2
    asyncio.run(check())


def test_gemini_fallback_and_evidence(client_factory,monkeypatch):
    async def generate(schema, instruction, payload, image=None):
        if schema is Plan:
            raise gemini.Unavailable("rate limit")
        return schema(focus="depth",evidence_ids=["fake"])
    monkeypatch.setattr(gemini,"generate",generate)
    async def check():
        async with client_factory("argo") as c:
            monkeypatch.setenv("GEMINI_API_KEY","secret-test")
            r=(await c.post("/api/v1/chat",json={"message":"Show temperature"})).json()
            assert r["provider"]=="limited · rate limit" and r["analysis"]["counts"]["rows"]==239
            e=(await c.post("/api/v1/chat",json={"message":"Explain this chart",
                        "analysis_id":r["analysis"]["id"]})).json()
            assert e["provider"].startswith("Data-only")
    asyncio.run(check())


def test_evidence_note_in_pdf_is_private(client_factory,monkeypatch):
    async def generate(schema,instruction,payload,image=None):
        return schema(evidence="band-0",follow_up="coverage")
    monkeypatch.setattr(gemini,"generate",generate)
    async def check():
        async with client_factory("argo") as c:
            monkeypatch.setenv("GEMINI_API_KEY","secret-test")
            filters=(await c.get("/api/v1/catalog")).json()["default"]
            result=(await c.post("/api/v1/search",json=filters)).json()
            path="/api/v1/analyses/"+result["id"]
            note=(await c.post(path+"/insight",json={})).json()
            assert note["provider"]=="Gemini" and "25.550" in note["observation"]
            pdf=await c.get(path+"/export?format=pdf")
            assert pdf.content.startswith(b"%PDF") and b"/Count 3" in pdf.content
            async with client_factory("argo") as other:
                assert (await other.post(path+"/insight",json={})).status_code==404
    asyncio.run(check())
