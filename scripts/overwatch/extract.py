"""Step 2: parse the cached wikitext into one row per ability box (damage, fire rate, ammo, ...).
Writes components_raw.json into the cache folder. Run scripts/overwatch/fetch.py first."""
import json,re,csv,glob,os
CACHE=os.environ.get("OW_CACHE","/tmp/overwatch-cache")
heroes=dict(json.load(open(os.path.join(CACHE,"heroes.json"))))
# --- template extraction ---------------------------------------------------
def balanced(text,start):
    d=0;j=start
    while j<len(text):
        if text.startswith("{{",j):d+=1;j+=2
        elif text.startswith("}}",j):
            d-=1;j+=2
            if d==0:return j
        else:j+=1
    return j
def split_top(body):
    parts=[];buf="";d=0;k=0
    while k<len(body):
        if body.startswith(("{{","[["),k):d+=1;buf+=body[k:k+2];k+=2
        elif body.startswith(("}}","]]"),k):d-=1;buf+=body[k:k+2];k+=2
        elif body[k]=="|" and d==0:parts.append(buf);buf="";k+=1
        else:buf+=body[k];k+=1
    parts.append(buf);return parts
def section_marks(text):
    return [(m.start(),m.group(1).strip()) for m in re.finditer(r"^=+\s*(.*?)\s*=+\s*$",text,re.M)]
def templates(text):
    out=[]
    for m in re.finditer(r"\{\{Ability[ _]details",text,re.I):
        end=balanced(text,m.start());body=text[m.start()+2:end-2]
        parts=split_top(body)[1:];f={}
        for s in parts:
            if "=" in s:a,b=s.split("=",1);f[a.strip()]=b.strip()
        marks=[n for p,n in section_marks(text) if p<m.start()]
        f["_section"]=marks[-1] if marks else "";out.append(f)
    return out
# --- variable + markup cleanup --------------------------------------------
def resolve(text,vars_):
    def define(m):
        name=m.group(1).strip();val=m.group(2).strip();vars_[name]=val;return val
    for _ in range(6):
        text=re.sub(r"\{\{#vardefineecho:\s*([^|{}]+)\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}",define,text)
        text=re.sub(r"\{\{#vardefine:\s*([^|{}]+)\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}",lambda m:(vars_.__setitem__(m.group(1).strip(),m.group(2).strip()) or ""),text)
        text=re.sub(r"\{\{#var:\s*([^|{}]+?)\s*(?:\|([^{}]*))?\}\}",lambda m:vars_.get(m.group(1).strip(),m.group(2) or ""),text)
    return text
def clean(t):
    if t is None:return ""
    for _ in range(4):
        t=re.sub(r"\{\{(?:tt|Tt)\|([^{}|]*)\|[^{}]*\}\}",r"\1",t)
    t=re.sub(r"\{\{[Aa]l\|([^{}|]*)[^{}]*\}\}",r"\1",t)
    t=re.sub(r"<!--.*?-->","",t,flags=re.S);t=re.sub(r"<ref.*?(</ref>|/>)","",t,flags=re.S)
    t=re.sub(r"<br\s*/?>"," ; ",t);t=re.sub(r"<[^>]+>","",t)
    t=re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]",r"\1",t)
    t=t.replace("–","-").replace("−","-")
    return re.sub(r"\s+"," ",t).strip()
num=r"\d+(?:\.\d+)?"
def first(t):
    m=re.search(num,t or "");return float(m.group()) if m else None
def fire_rate(t):
    t=t or ""
    m=re.search(r"("+num+r")\s*(?:shots?|rounds?|volleys?|bursts?|projectiles?|pellets?|hits?|ticks?|swings?|orbs?)?\s*(?:/|per)\s*s(?:ec|econds?)?\b",t)
    if m:return float(m.group(1))
    m=re.search(r"1\s*(?:shot|round|volley|burst|projectile)?\s*(?:every|per)\s*("+num+")\s*s",t)
    if m:return 1/float(m.group(1))
    m=re.search(r"1\s+\w+\s+per\s+second",t)
    return 1.0 if m else None
def calcdps(raw):
    # {{CalcDPS|d=..|t=..|f=..|a=..|r=..}} -> (firing, with_reload) from the wiki's own template
    m=re.search(r"\{\{CalcDPS\|([^{}]*)\}\}",raw or "")
    return m
def parse_calc(args):
    d={}
    for p in args.split("|"):
        if "=" in p:k,v=p.split("=",1);d[k.strip()]=v.strip()
    try:
        dmg=float(d["d"]);f=float(d["f"]) if "f" in d else 1/float(d["t"])
        a=float(d["a"]) if "a" in d else None;r=float(d["r"]) if "r" in d else None
    except Exception:return None
    firing=dmg*f
    reload=None
    if a and r is not None:reload=dmg*a/(a/f+r)
    return firing,reload
def breakdown(dmg):
    out=[]
    for line in [x.strip() for x in dmg.split(";") if x.strip()]:
        m=re.match(r"^\*?\s*("+num+r")(?:\s*(?:-|to|->|→)\s*("+num+r"))?\s*(.*)$",line)
        if m:
            far=f"->{m.group(2)}" if m.group(2) else ""
            out.append(f"{m.group(3).strip(' ()') or 'damage'}: {m.group(1)}{far}")
        else:out.append(line)
    return "; ".join(out)
def hit_range(dmg):
    vals=[float(x) for x in re.findall(num,dmg) if True]
    firsts=[]
    for line in [x.strip() for x in dmg.split(";") if x.strip()]:
        m=re.match(r"^\*?\s*("+num+")",line)
        if m:firsts.append(float(m.group(1)))
    return (max(firsts) if firsts else "",min(firsts) if firsts else "")
rows=[]
for h,role in heroes.items():
    wt=open(os.path.join(CACHE,h.replace("/","_")+".txt")).read()
    vars_={}
    wt=resolve(wt,vars_)
    for f in templates(wt):
        sec=f["_section"].lower()
        # The wiki keeps Overwatch 1 and cut content in the page with `removed = 1` (under a "Removed ..." heading).
        if f.get("removed","").strip() not in ("","0") or "removed" in sec or "(old)" in f.get("ability_name",""):
            continue
        typ=clean(f.get("ability_type",""));name=clean(f.get("ability_name",""))
        # Some boxes (perks) give their numbers only in the notes: "Damage per second: {{CalcDPS|...}}".
        notes=f.get("ability_details","")
        md=re.search(r"[Dd]amage per second:?\s*(\{\{CalcDPS\|[^{}]*\}\})",notes)
        mh=re.search(r"[Hh]ealing per second:?\s*(\{\{CalcDPS\|[^{}]*\}\})",notes)
        if md and not f.get("dps"):f["dps"]=md.group(1)+" while firing"
        # Plain-text version of the same line: "Damage per second: 90 while firing (~72 overall w/reload)" (Domina)
        mp=re.search(r"[Dd]amage per second:?\s*(\d+(?:\.\d+)?)\s*while firing(?:\s*\(~?(\d+(?:\.\d+)?)\s*overall)?",notes)
        if mp and not f.get("dps"):f["dps"]=f"{mp.group(1)} while firing"+(f" ({mp.group(2)} overall w/reload)" if mp.group(2) else "")
        if mh and not f.get("hps"):f["hps"]=mh.group(1)
        if not (f.get("damage") or f.get("dps") or f.get("heal") or f.get("hps")):continue
        heal=clean(f.get("heal"));hps_raw=f.get("hps","");hps_text=clean(hps_raw);hps=None
        hc=calcdps(hps_raw)
        if hc:
            hr=parse_calc(hc.group(1));hps=hr[0] if hr else None
        if hps is None:hps=first(hps_text)
        dmg=clean(f.get("damage"));fr=clean(f.get("fire_rate"));ammo=clean(f.get("ammo"));rl=clean(f.get("reload_time"))
        dpsraw=f.get("dps","");dpsclean=clean(dpsraw)
        wiki_firing=first(dpsclean)
        # wiki DPS values: "X while firing (Y overall w/reload)"
        mm=re.search(r"("+num+r")\s*(?:\w+\s+)?while firing",dpsclean);wf=float(mm.group(1)) if mm else None
        mr=re.search(r"\(?("+num+r")\s*overall",dpsclean);wr=float(mr.group(1)) if mr else None
        calc=calcdps(dpsraw);cf=cr=None
        if calc:
            r=parse_calc(calc.group(1))
            if r:cf,cr=r
        # computed from damage x fire rate
        dmax=first(dmg);rate=fire_rate(fr)
        pf=pr=None;per_sec=re.search(r"("+num+r")\s*(?:damage\s*)?per second",dmg)
        if dmax is not None and rate and not per_sec and "pellet" not in dmg and ";" not in dmg:
            pf=dmax*rate;a=first(ammo) if ammo and "∞" not in ammo else None;r_=first(rl)
            if a and r_ is not None:pr=dmax*a/(a/rate+r_)
        elif per_sec and "dot" not in dmg.lower():
            pf=float(per_sec.group(1))
        # choose
        if cf is not None:dpsf,dpsr,method=cf,cr,"wiki CalcDPS"
        elif pf is not None:dpsf,dpsr,method=pf,pr,"computed"
        elif wf is not None or wiki_firing is not None:dpsf,dpsr,method=(wf if wf is not None else wiki_firing),wr,"wiki text"
        else:dpsf=dpsr=None;method="none"
        if dpsr is None and dpsf is not None and ("∞" in ammo or not ammo):dpsr=dpsf if method!="wiki text" or wr is None else wr
        flag=[]
        if method=="wiki text":flag.append("wiki text only")
        if cf is not None and pf is not None and abs(cf-pf)>0.5:flag.append(f"computed {pf:.1f} vs CalcDPS {cf:.1f}")
        elif wf is not None and pf is not None and abs(wf-pf)>0.5:flag.append(f"computed {pf:.1f} vs wiki {wf:g}")
        if ";" in dmg or "pellet" in dmg:flag.append("multi-part damage")
        if method=="none":flag.append("no DPS")
        extra={k:clean(f.get(k,"")) for k in ("damage_falloff_range","headshot","headshot_mod","cast_time","spread","radius","pradius","pspeed","range","duration","energy","shot_type","official_description")}
        extra["notes_wiki"]=clean(f.get("ability_details",""))[:400]
        extra["damage_breakdown"]=breakdown(dmg);extra["per_hit_max"],extra["per_hit_min"]=hit_range(dmg)
        rows.append(dict(**extra,hero=h,role=role,section=f["_section"],component=name,type=typ,key=clean(f.get("key","")),
            damage=dmg,damage_total=(lambda m: float(m.group(1)) if m else "")(re.search(r"("+num+r")\s*total",f.get("damage",""))),fire_rate=fr,ammo=ammo,reload=rl,cooldown=clean(f.get("cooldown","")),
            dps_firing=round(dpsf,2) if dpsf is not None else "",dps_with_reload=round(dpsr,2) if dpsr is not None else "",
            method=method,review="; ".join(flag),wiki_dps=dpsclean[:120],heal=heal,hps=round(hps,2) if hps is not None else "",hps_text=hps_text[:80]))
json.dump(rows,open(os.path.join(CACHE,"components_raw.json"),"w"),ensure_ascii=False,indent=1)
print(len(rows),"rows;",len({r['hero'] for r in rows}),"heroes")
from collections import Counter
print(Counter(r["method"] for r in rows));print(Counter(r["type"] for r in rows).most_common(20))
