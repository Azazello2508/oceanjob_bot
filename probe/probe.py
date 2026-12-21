import sys;sys.path.insert(0,".")
import bot,discover
for n in ["to_sea_me","tosea_me","VShipsOffshore"]:
    try: print("CHK",n,discover.check(bot,n))
    except Exception as e: print("CHK",n,"ERR",e)
