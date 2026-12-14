import urllib.request,re
UA={"User-Agent":"Mozilla/5.0","Accept-Language":"ko-KR,ko"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read().decode("utf-8","ignore")
for u in ["https://www.kari.re.kr/kor/article/ATCL90a22172e","https://www.kasa.go.kr/bbs/BBSMSTR_000000000016/list.do","https://www.hanwhaaerospace.com/kor/index.do"]:
    try:
        t=get(u); print("LL",u,sorted(set(re.findall(r'youtube\.com/[^"\'\s<>]+|youtu\.be/[^"\'\s<>]+',t))))
    except Exception as e: print("LL",u,"ERR",e)
