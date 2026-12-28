import json,urllib.request,urllib.parse
C=json.load(open("probe_titles.json"))
def q(lang,titles):
    u=f"https://{lang}.wikipedia.org/w/api.php?action=query&format=json&redirects=1&prop=info&titles="+urllib.parse.quote("|".join(titles))
    r=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"rocketbriefing-linkcheck/1.0 (github.com/rocketdanh)"}),timeout=30))
    m={}
    norm={x["from"]:x["to"] for x in r["query"].get("normalized",[])}
    red={x["from"]:x["to"] for x in r["query"].get("redirects",[])}
    pages={p["title"]:p for p in r["query"]["pages"].values()}
    for t in titles:
        t2=norm.get(t,t);t3=red.get(t2,t2);p=pages.get(t3)
        m[t]=None if (not p or "missing" in p) else (t3,p.get("length",0))
    return m
out={}
for lang in ("ko","en"):
    allt=sorted({t for v in C.values() for t in v.get(lang,[])})
    res={}
    for i in range(0,len(allt),40): res.update(q(lang,allt[i:i+40]))
    out[lang]=res
print("RESULT"+json.dumps(out,ensure_ascii=False))
