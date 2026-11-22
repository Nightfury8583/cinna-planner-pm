"""Download every hero page (wikitext) from the Overwatch Fandom wiki API into a cache folder.
Only pages whose infobox has a Damage/Tank/Support role are kept. Set OW_CACHE to change the folder."""
import json, re, urllib.request, urllib.parse, os, time
API="https://overwatch.fandom.com/api.php?"
def get(**p):
    p["format"]="json"
    req=urllib.request.Request(API+urllib.parse.urlencode(p),headers={"User-Agent":"Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req))
heroes=[];p={"action":"query","list":"categorymembers","cmtitle":"Category:Heroes","cmlimit":"200"}
while True:
    d=get(**p);heroes+=[m["title"] for m in d["query"]["categorymembers"]]
    if "continue" not in d:break
    p["cmcontinue"]=d["continue"]["cmcontinue"]
CACHE=os.environ.get("OW_CACHE","/tmp/overwatch-cache")
os.makedirs(CACHE,exist_ok=True)
good=[]
for h in [x for x in heroes if not x.startswith('Category:') and x!='Heroes']:
    wt=get(action="parse",page=h,prop="wikitext")["parse"]["wikitext"]["*"]
    m=re.search(r"\|\s*role\s*=\s*(?:\[\[)?(\w+)",wt)
    if m and m.group(1) in("Damage","Tank","Support"):
        good.append((h,m.group(1)));open(os.path.join(CACHE,h.replace("/","_")+".txt"),"w").write(wt)
json.dump(good,open(os.path.join(CACHE,"heroes.json"),"w"))
print(len(heroes),len(good),[h for h in heroes if h not in dict(good)])
