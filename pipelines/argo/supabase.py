"""Short-lived Supabase Auth sessions for private Argo storage and catalog."""
import os
import re

import httpx


class Archive:
    def __init__(self, client):
        self.client = client

    @classmethod
    def connect(cls):
        ref = os.environ["SUPABASE_PROJECT_REF"]
        key = os.environ["SUPABASE_PUBLISHABLE_KEY"]
        if not re.fullmatch("[a-z0-9]{20}", ref) or not key.startswith("sb_publishable_"):
            raise ValueError("Check the Supabase project reference and publishable key")
        client = httpx.Client(base_url=f"https://{ref}.supabase.co",
                              headers={"apikey": key}, timeout=60)
        archive = cls(client)
        if os.getenv("GITHUB_ACTIONS") == "true":
            archive.workflow_login()
        else:
            archive.login(os.environ["ARGO_EMAIL"], os.environ["ARGO_PASSWORD"])
        return archive

    def workflow_login(self):
        from urllib.parse import urlencode
        audience = str(self.client.base_url).rstrip("/") + "/functions/v1/floatchat-session"
        endpoint = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
        query = urlencode({"audience": audience})
        response = httpx.get(endpoint + ("&" if "?" in endpoint else "?") + query,
                             headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
                             timeout=30)
        identity = response.raise_for_status().json()["value"]
        login = self.client.post(audience, headers={"Authorization": "Bearer " + identity})
        token = login.raise_for_status().json()["access_token"]
        self.client.headers["Authorization"] = "Bearer " + token

    def login(self, email, password):
        response = self.client.post("/auth/v1/token?grant_type=password",
                                    json={"email": email, "password": password})
        token = response.raise_for_status().json()["access_token"]
        self.client.headers["Authorization"] = f"Bearer {token}"

    def active(self):
        rows = self.client.get("/rest/v1/floatchat_archive?id=eq.1&select=manifest")
        return rows.raise_for_status().json()[0]["manifest"]

    def activate(self, manifest):
        response = self.client.patch("/rest/v1/floatchat_archive?id=eq.1",
                                     json={"manifest": manifest},
                                     headers={"Prefer": "return=representation"})
        if response.raise_for_status().json() != [{"id": 1, "manifest": manifest}]:
            raise ValueError("Catalog update failed. Check writer permissions.")

    def download(self, key, size):
        path = "/storage/v1/object/authenticated/floatchat-argo/" + key
        with self.client.stream("GET", path) as response:
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_bytes(chunk_size=65536):
                data.extend(chunk)
                if len(data) > size:
                    raise ValueError("Cloud source exceeds declared size")
            return data

    def upload(self, key, data):
        response = self.client.post("/storage/v1/object/floatchat-argo/" + key,
                                    headers={"Content-Type": "application/octet-stream"},
                                    content=data)
        # Retry after an interrupted publication without overwriting existing data.
        if response.status_code not in (400, 409):
            response.raise_for_status()
        if self.download(key, len(data)) != data:
            raise ValueError("Stored source differs from original")
