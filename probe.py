import urllib.request,re,urllib.parse
UA={"User-Agent":"Mozilla/5.0","Accept-Language":"ko-KR,ko"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20).read().decode("utf-8","ignore")
for h in ["KASA_TV","kasa.official","우주항공청KASA","KoreaAerospaceAdministration","kasa_korea","KASAKorea","YTN_Science","ytnsci","YTNSCIENCE24","ytn_science","sciencetv","ytnscience24"]:
    try:
        t=get("https://www.youtube.com/@"+urllib.parse.quote(h))
        c=re.search(r'<link rel="canonical" href="https://www.youtube.com/channel/(UC[\w-]{22})"',t)
        n=re.search(r'<meta property="og:title" content="([^"]*)"',t)
        print("HH",repr(h),c and c.group(1),n and n.group(1))
    except Exception as e: print("HH",repr(h),"ERR",e)
# 우주항공청 공식 홈페이지에서 유튜브 링크 찾기
for u in ["https://www.kasa.go.kr/","https://www.kari.re.kr/kor/main.do"]:
    try:
        t=get(u); print("LL",u,sorted(set(re.findall(r'https?://(?:www\.)?youtube\.com/[^"\'\s<>]+',t))))
    except Exception as e: print("LL",u,"ERR",e)
for cid in ["UCyYSJ_p9lckYluqAjGt8FZw","UCTuXKEw5R3Qz0b53_Ushm9Q"]:
    try:
        t=get("https://www.youtube.com/feeds/videos.xml?channel_id="+cid)
        print("CC",cid,re.findall(r"<title>(.*?)</title>",t)[:3], re.findall(r"<published>(.*?)</published>",t)[1:2])
    except Exception as e: print("CC",cid,"ERR",e)
