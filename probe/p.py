import sys, os, re
sys.path.insert(0, os.getcwd())
import bot
t = bot.http_get("https://www.crewval.com/job-board/category/Deck", timeout=30).text
i = t.find("ab-deckhand-uk-work-permit-f0ccaf")
print(re.sub(r'class="[^"]*"', '', t[i-300:i+1500]))
for k in sorted(set(re.findall(r'\\?"(\w*(?:[Dd]ate|[Pp]osted|created|published)\w*)\\?"', t)))[:30]: print("KEY", k)
for k in re.findall(r'.{0,200}(?:posted_at|postedAt|date_posted|datePosted|created_at).{0,200}', t)[:5]: print("CTX", k)
t = bot.http_get("https://www.deckilo.com/en/jobs/second-officer", timeout=30).text
print("NEWCOUNT", len(re.findall(r'>New<', t)), "cards", t.count('offer-card'))
i = t.find('>New<'); print(re.sub(r'class="[^"]*"|srcSet="[^"]*"', '', t[i-600:i+300]))
