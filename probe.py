import urllib.request,re,urllib.parse
UA={"User-Agent":"Mozilla/5.0","Accept-Language":"ko-KR,ko"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20).read().decode("utf-8","ignore")
for h in ["kasa_official","KASA","KoreaAeroSpaceAdministration","우주항공청","KARITV","karitv","KARI_TV","kari","HanwhaAerospace","hanwhaaerospace","한화에어로스페이스","HanwhaAerospaceOfficial"]:
    try:
        t=get("https://www.youtube.com/@"+urllib.parse.quote(h))
        c=re.search(r'<link rel="canonical" href="https://www.youtube.com/channel/(UC[\w-]{22})"',t)
        n=re.search(r'<meta property="og:title" content="([^"]*)"',t)
        print("H",h,c and c.group(1),n and n.group(1))
    except Exception as e: print("H",h,"ERR",e)
for cid in ["UCtI0Hodo5o5dUb67FeUjDeA","UCLA_DiR1FfKNvjuUpBHmylQ","UCsWq7LZaizhIi-c-Yo_bcpw","UCVxTHEKKLxNjGcvVaZindlg","UCIBaDdAbGlFDeS33shmlD0A","UC6uKrU_WqJ1R2HMTY3LIx5Q","UCxzC4EngIsMrPmbm6Nxvb-A","UCSUu1lih2RifWkKtDOJdsBA"]:
    try:
        t=get("https://www.youtube.com/feeds/videos.xml?channel_id="+cid)
        print("C",cid,re.search(r"<title>(.*?)</title>",t).group(1),len(re.findall("<entry>",t)))
    except Exception as e: print("C",cid,"ERR",e)
