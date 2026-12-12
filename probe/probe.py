import requests, re, time
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def show("https://maritime-union.com/jobs/supply-vessel",r"/job/\d+",20,r"maritime-union\.com/jobs/[a-z-]+$|^/jobs/[a-z-]+$")
time.sleep(5)
for s in ["accommodation-vessel","drilling-vessel","anchor-handling","platform-supply-vessel","cable-layer","pipe-layer","rov"]:
    show("https://maritime-union.com/jobs/"+s,r"/job/\d+",12); time.sleep(4)
