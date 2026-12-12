import requests, re, time
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
KW=re.compile(r"\b(chief officer|chief mate|2nd officer|second officer|2/o|c/o|3rd officer|third officer|dpo|sdpo|jdpo|deck officer|mate\b|officer of the watch|oow|dp trainee)",re.I)
URLS="""https://vacancies.james-fisher.com/vacancies
https://vacancies.james-fisher.com/
https://www.seacatservices.co.uk/careers/
https://njordoffshore.com/careers/
https://www.tidaltransit.co.uk/careers
https://www.turbinetransfers.co.uk/careers/
https://www.cwind.global/careers/
https://www.leaskmarine.com/careers/
https://www.seajacks.com/careers/
https://windcarrier.com/careers/
https://www.deepoceangroup.com/careers
https://www.reachsubsea.no/career/
https://www.gcrieber-shipping.com/career
https://www.swire-pacific-offshore.com/careers
https://www.zakher-marine.com/careers
https://www.executiveoffshore.com/careers
https://www.gmsuae.com/careers/
https://www.shelfdrilling.com/careers/
https://www.bumiarmada.com/careers/
https://www.meo.com.au/careers
https://www.marineplatforms.com/careers
https://www.astromarine.co.uk/vacancies
https://www.ardentglobal.com/careers
https://www.coastline-marine.co.uk/vacancies
https://www.globalmarinegroup.com/careers/
https://www.globalmarine.co.uk/careers
https://www.hendersonsmarine.co.uk/careers
https://www.marinerecruitmentcompany.com/jobs
https://www.seaspray-recruitment.com/vacancies
https://www.coylemarine.co.uk/jobs
https://www.uniquemaritime.com/careers
https://www.petroplan.com/jobs?keywords=dpo
https://jobs.brunel.net/en/jobs?search=dpo
https://www.rullion.co.uk/jobs?keywords=offshore+officer
https://www.oilcareers.com/jobs/?keywords=chief+officer
https://www.offshore-network.com/jobs
https://www.orionjobs.com/jobs?keywords=dpo
https://www.matchtech.com/jobs/marine
https://www.marinejobs.co.uk/
https://www.marinejobs.co.uk/jobs
https://www.anglo-eastern.com/careers/
https://www.fleetship.com/careers
https://www.synergyship.com/careers/
https://www.columbia-shipmanagement.com/careers/
https://www.hartmann-offshore.com/careers
https://www.sealion-shipping.com/careers
https://sealionshipping.co.uk/careers/
https://www.boskalis.com/careers
https://www.harbourmarine.co.uk/careers
https://www.ijmuiden-offshore.com/careers
https://www.dutchmaritimejobs.com/
https://www.seazone-jobs.com/
https://www.crewseekers.net/
https://www.offshorecrewjobs.com/
https://www.offshore-job.com/
https://www.marinesite.info/
https://www.jobsatsea.co.uk/
https://seaway7.com/careers/""".split()
for u in URLS:
    try:
        r=requests.get(u,headers=H,timeout=25,allow_redirects=True)
        s=BeautifulSoup(r.text,"html.parser")
        hits=[]
        for a in s.find_all("a",href=True):
            t=" ".join(a.get_text(" ").split())
            if KW.search(t) and len(t)<140: hits.append((t[:80],a["href"][:90]))
        hits=list(dict.fromkeys(hits))
        cf="CF" if "Just a moment" in r.text[:3000] else ""
        print(f"== {u} {r.status_code} {len(r.text)} {cf} hits={len(hits)} -> {r.url[:60]}")
        for h in hits[:6]: print("     ",h[0],"|",h[1])
    except Exception as e: print(f"== {u} ERR {str(e)[:80]}")
    time.sleep(1)
