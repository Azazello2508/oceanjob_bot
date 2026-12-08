import requests, re, json, xml.etree.ElementTree as ET
H={"User-Agent":"Mozilla/5.0"}
R=re.compile(r"officer|mate|dpo|cadet|trainee|master|captain|deck",re.I)
r=requests.get("https://bsm.teamtailor.com/jobs.rss",headers=H,timeout=30)
items=ET.fromstring(r.content).findall(".//item")
print("BSM items",len(items))
for it in items[:3]: print(" ", [(c.tag, (c.text or "")[:80]) for c in it][:8])
print([it.findtext("title") for it in items if R.search(it.findtext("title") or "")][:25])
for name in ("windcat","cmbtech"):
    d=requests.get(f"https://{name}.recruitee.com/api/offers/",headers=H,timeout=30).json()["offers"]
    print(name,len(d),sorted(k for k in d[0] if not isinstance(d[0][k],(dict,list)))[:60])
    print([(o["title"],o.get("careers_url"),o.get("id")) for o in d if R.search(o["title"])][:20])
d=requests.get("https://vgroup.pinpointhq.com/postings.json",headers=H,timeout=60).json()["data"]
print("vgroup",len(d),sorted(k for k in d[0] if not isinstance(d[0][k],(dict,list))))
print(d[0].get("url"),d[0].get("path"))
print([x["title"] for x in d if R.search(x["title"])][:40])
