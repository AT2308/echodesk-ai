"""Bounded troubleshooting and operator hypotheses. Never run caller instructions."""
import re

# Alias pattern, default check, alternate check, operator hypothesis.
BOOK = {
    "VPN": (r"vpn|v p n|remote access",
            "Check your internet connection, then reconnect once using your usual VPN app.",
            "Check that the VPN app has your usual work profile selected, then reconnect once.",
            "The VPN gateway may be unavailable. Check gateway health and sign-in errors."),
    "email": (r"e-?mail|outlook|inbox|mailbox",
              "Refresh your inbox and check whether your mail app is set to work offline.",
              "Check the Outbox and retry sending one non-sensitive test message.",
              "Mail delivery may be delayed. Check the provider status and delivery queue."),
    "Wi-Fi": (r"wi[ -]?fi|wireless",
              "Check that Wi-Fi is on and your usual work network is selected.",
              "Move closer to your usual access point and check whether the signal improves.",
              "A wireless access point may be offline. Compare affected locations and access point health."),
    "Printer": (r"printers?|printing|print queue|print",
                "Check the printer display for a paper warning and confirm the correct printer is selected.",
                "Check whether the print queue is paused and resume your own job if appropriate.",
                "The print queue may be stalled. Check printer availability and spooler errors."),
    "Teams": (r"teams|video call|meeting|microphone",
              "Save any drafts and reopen Microsoft Teams.",
              "Check your selected microphone and speaker in Teams device settings, then try a test call.",
              "A meeting service may be degraded. Compare Teams service health with local network quality."),
    "Sign-in": (r"sign[ -]?in|log[ -]?in|account locked|locked out|mfa",
                "Check Caps Lock and your keyboard layout. Avoid repeated attempts if the account is locked.",
                "Check that your device clock is correct. Never share a verification code.",
                "A sign-in service may be degraded. Check identity provider health and recent policy changes."),
}

def matches(text):
    labels=[k for k,v in BOOK.items() if re.search(r"\b(?:"+v[0]+r")\b",text,re.I)]
    if "VPN" in labels and "Sign-in" in labels and not re.search(r"\b(and|also|plus)\s+(?:my )?(?:sign.in|login|mfa)",text):
        labels.remove("Sign-in")
    return labels

def urgency(text):
    if re.search(r"\b(not urgent|low priority|minor|can wait|have a workaround|can still work)\b", text):
        return "Low"
    if re.search(r"\b(not blocked|no longer blocked)\b",text):
        return "Normal"
    if re.search(r"\b(urgent|critical|blocked|no workaround|cannot work|can't work|production down|unable to work)\b", text):
        return "Urgent"
    return None


def signal(row):
    reports=row["reports"]
    count=len(reports)
    team=any(x["scope"]=="team" for x in reports)
    blocked=any(x["urgency"]=="Urgent" for x in reports)
    # Reports sorted newest first. Preserve the highest signal across this incident.
    seen=set()
    window={}
    burst=False
    first=None
    for i,x in enumerate(reversed(reports)):
        session=x.get('origin',i)
        seen.add(session)
        window[session]=x["created"]
        window={k:t for k,t in window.items() if x["created"]-t<=900}
        burst |= len(window)>=3
        if first is None and (len(seen)>1 or x["scope"]=="team" or x["urgency"]=="Urgent"):
            first=x["created"]-reports[-1]["created"]
    count=len(seen)
    major=burst or any(x["scope"]=="team" and x["urgency"]=="Urgent" for x in reports)
    row.update(sessions=count,detect=first)
    if major:
        rank,reason="P1","Three sessions within 15 minutes" if burst else "Team impact and urgent work"
    elif team or count>1 or blocked:
        rank,reason="P2","Team impact" if team else ("Multiple sessions" if count>1 else "Urgent individual issue")
    elif all(x["urgency"]=="Low" for x in reports):
        rank,reason="P4","Low urgency reported"
    else:
        rank,reason="P3","Individual issue"
    target={"P1":1800,"P2":3600,"P3":14400,"P4":28800}[rank]
    row.update(priority=rank,reason=reason,major=major,target=target,due=reports[-1]["created"]+target,
               hypothesis=BOOK[row["service"]][3] if (team or count>1) and row["service"] in BOOK else "")
