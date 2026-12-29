"""Only fixed categories are stored, never free-form location or transcripts."""
import re
from contextvars import ContextVar

usage = ContextVar("usage", default=None)

def inference(ok):
    counts=usage.get()
    if counts is not None:
        counts[0]+=1
        counts[1]+=int(not ok)

CATEGORIES = {
 "Authentication": r"authentication|invalid credentials|login failed|sign.in failed|mfa|locked out|forgot (?:my )?password",
 "Internal access": r"internal (?:apps?|applications?|sites?|resources?)|intranet",
 "Timeout": r"timed? out|timeout|timing out",
 "Disconnects": r"disconnects?|dropping|drops|unstable",
 "Sending": r"outbox|send(?:ing)?",
 "Receiving": r"receive|receiving|incoming",
 "Queue": r"queue|paused",
 "Paper": r"paper|jammed",
 "Audio": r"microphone|audio|sound",
 "Weak signal": r"weak signal|low signal",
}
def details(text):
    symptoms=[k for k,v in CATEGORIES.items() if re.search(r'\b(?:'+v+r')\b',text)]
    sites=[k for k in ('Noida','Bengaluru','Delhi','Mumbai','London','Remote','Office')
           if re.search(r'\b'+k.lower()+r'\b',text.replace('remote access','').replace('bangalore','bengaluru'))]
    return symptoms,sites[:1]

def match(con,s,now,active=False):
    candidates={}
    rows=con.execute("""SELECT r.incident,e.symptom,e.site,r.created
       FROM reports r JOIN evidence e USING(session)
       WHERE r.service=? ORDER BY r.rowid DESC""",(s['service'],))
    for number,symptom,site,stamp in rows:
        if number not in candidates and stamp<=now-900:
            continue
        group=candidates.setdefault(number,[set(),set(),0])
        if symptom: group[0].add(symptom)
        if site: group[1].add(site)
        group[2]+=1
    valid=[]
    for n,(symptoms,sites,count) in candidates.items():
        if s.get('symptom') and symptoms and s['symptom'] not in symptoms: continue
        if s.get('site') and sites and s['site'] not in sites and not (
            s.get('symptom') in symptoms and s['service'] not in ('Printer','Wi-Fi')): continue
        if active:
            review=con.execute("SELECT status,report_count FROM ed_reviews WHERE incident=?",(n,)).fetchone()
            if review and review[0]=='Resolved' and review[1]>=count: continue
        valid.append((int(s.get('symptom') in symptoms)*2+int(s.get('site') in sites),n))
    valid.sort(reverse=True)
    if valid and (len(valid)==1 or valid[0][0]>valid[1][0]):
        return valid[0][1]
    return None
