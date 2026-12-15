"""Operator-only outbound relay, at most ten events per invocation."""
from email.message import EmailMessage
import os
import smtplib
from sqlalchemy import select,update
from db.store import engine
from db.watch import alerts,rules


def send(channel,text):
    env=os.environ
    if channel=="telegram":
        import httpx
        response=httpx.post("https://api.telegram.org/bot"+env["WATCH_TELEGRAM_TOKEN"]+"/sendMessage",
            json={"chat_id":env["WATCH_CHAT_ID"],"text":text},timeout=8)
        if not response.is_success or not response.json().get("ok"):
            raise RuntimeError("Delivery failed")
    elif channel=="email":
        msg=EmailMessage()
        msg["Subject"]="FloatChat observation for review"
        msg["From"]=env["WATCH_EMAIL_FROM"]
        msg["To"]=env["WATCH_EMAIL_TO"]
        msg.set_content(text)
        with smtplib.SMTP_SSL(env["WATCH_EMAIL_HOST"],465,timeout=8) as server:
            server.login(env["WATCH_EMAIL_USER"],env["WATCH_EMAIL_PASSWORD"])
            server.send_message(msg)
    else:
        raise ValueError("Unknown channel")


def deliver(db):
    owner=os.getenv("WATCH_OPERATOR_HASH")
    if not owner or os.getenv("WATCH_ENABLE_DELIVERY")!="1":
        return
    for _ in range(10):
        with db.begin() as con:
            row=con.execute(select(alerts).where(alerts.c.delivery=="queued",alerts.c.owner==owner)
                            .order_by(alerts.c.created).limit(1)).first()
            if not row:
                return
            rule=con.scalar(select(rules.c.data).where(rules.c.id==row.rule,rules.c.owner==owner))
            valid=rule==row.data["rule"] and not rule["paused"]
            claim=con.execute(update(alerts).where(alerts.c.id==row.id,alerts.c.delivery=="queued")
                              .values(delivery="sending" if valid else "cancelled"))
            if not valid or not claim.rowcount:
                continue
        event=row.data["event"]
        band=event["bands"][0]
        try:
            send(rule["channel"],f"Review {event['parameter']} at {band['low']}–{band['high']} m. "
                 f"{band['value']:.4g} {event['unit']} · WMO {event['wmo']} · {event['measured']}. "
                 "A single threshold crossing cannot establish an environmental event.")
            state="sent"
        except Exception:
            state="failed"
        with db.begin() as con:
            con.execute(update(alerts).where(alerts.c.id==row.id).values(delivery=state))


if __name__=="__main__":
    deliver(engine(write=True))
