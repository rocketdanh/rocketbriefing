import urllib.request,re,urllib.parse
UA={"User-Agent":"Mozilla/5.0","Accept-Language":"ko-KR,ko"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20).read().decode("utf-8","ignore")
for h in ["항우연","한국항공우주연구원","KARI_official","karitube","KARITVofficial","kari_tv_official","KARI-TV","ytnscience","YTNscience","sciencekorea"]:
    try:
        t=get("https://www.youtube.com/@"+urllib.parse.quote(h))
        c=re.search(r'<link rel="canonical" href="https://www.youtube.com/channel/(UC[\w-]{22})"',t)
        n=re.search(r'<meta property="og:title" content="([^"]*)"',t)
        print("HH",repr(h),c and c.group(1),n and n.group(1))
    except Exception as e: print("HH",repr(h),"ERR",e)
for cid in ["UC72P641xNNw7MmMTZ81QIQg","UCsG0ynnDTbnC4QNfE5-4Afg","UCpwDzNAiBx5MNLkj-jgeA8Q","UCJPUOi-qbvH5p7ucu4c2ANQ"]:
    try:
        t=get("https://www.youtube.com/feeds/videos.xml?channel_id="+cid)
        print("CC",cid,[x for x in re.findall(r"<title>(.*?)</title>",t)][:4], re.findall(r"<published>(.*?)</published>",t)[1:2])
    except Exception as e: print("CC",cid,"ERR",e)
