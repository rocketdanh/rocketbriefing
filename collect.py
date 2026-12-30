"""발사체 브리핑 수집기: Google 뉴스 RSS + 우주항공청 게시판 → data.json
실행: python collect.py   (GitHub Actions에서 하루 2회)
"""
import json, re, time, hashlib, html, datetime as dt, urllib.request, urllib.error, urllib.parse, difflib, os, sys
import xml.etree.ElementTree as ET

KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data.json")
KEEP_DAYS = 45
UA = {"User-Agent": "Mozilla/5.0 (compatible; LVBriefing/1.0)"}

# 카테고리별 검색어 (Google 뉴스 RSS)
QUERIES = {
    "hanwha": [("한화에어로스페이스", "ko"), ("한화에어로", "ko"), ("한화에어로스페이스 우주", "ko")],
    "kr": [("누리호", "ko"), ("차세대발사체", "ko"), ("재사용발사체", "ko"), ("우주발사체", "ko"),
           ("나로우주센터", "ko"), ("제2우주센터", "ko"), ("이노스페이스 발사", "ko"), ("메탄엔진 발사체", "ko"),
           ("고체발사체", "ko"), ("페리지 발사체", "ko"), ("우주항공청 발사체", "ko"), ("발사체 엔진", "ko"),
           ("우주 추진기관", "ko"), ("우주 부품 국책과제", "ko"), ("우주 3D프린팅", "ko"), ("현대로템 우주", "ko"),
           ("우주항공 스타트업", "ko"), ("위성 발사 계약", "ko"), ("우주산업 클러스터", "ko"), ("발사서비스", "ko"),
           ("달 착륙선", "ko"), ("달탐사", "ko"), ("달 탐사 로버", "ko"), ("다누리", "ko")],
    "intl": [("rocket launch", "en"), ("SpaceX Starship", "en"), ("Falcon 9 launch", "en"),
             ("Rocket Lab Neutron", "en"), ("Blue Origin New Glenn", "en"), ("Ariane 6", "en"),
             ("ULA Vulcan", "en"), ("China rocket launch", "en"), ("H3 rocket JAXA", "en"), ("ISRO launch", "en"),
             ("lunar lander", "en"), ("Artemis moon mission", "en"), ("moon landing mission", "en")],
    "kasa": [("우주항공청 공고", "ko"), ("우주항공청 발표", "ko")],
}
EXCLUDE = {  # 카테고리별 제외어 (발사체와 무관한 기사 줄이기)
    "kr": ["한화에어로", "한화에어로스페이스", "게임", "스팀", "김장"],
    "kasa": ["채용", "표창", "드론 배송"],
}
MAX_PER_CAT = {"hanwha": 200, "kr": 120, "intl": 120, "kasa": 60}


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def gnews(q, lang):
    hl, gl, ceid = ("ko", "KR", "KR:ko") if lang == "ko" else ("en-US", "US", "US:en")
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q + " when:" + os.environ.get("WINDOW", "3d"), "hl": hl, "gl": gl, "ceid": ceid})
    out = []
    try:
        root = ET.fromstring(fetch(url))
    except Exception as e:
        print("  ! RSS 실패", q, e, file=sys.stderr)
        return out
    for it in root.iter("item"):
        title = html.unescape(it.findtext("title") or "").strip()
        src_el = it.find("source")
        source = (src_el.text if src_el is not None else "").strip()
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)].strip()
        link = (it.findtext("link") or "").strip()
        try:
            pub = dt.datetime.strptime(it.findtext("pubDate"), "%a, %d %b %Y %H:%M:%S %Z").replace(
                tzinfo=dt.timezone.utc).astimezone(KST)
        except Exception:
            pub = NOW
        if title and link:
            out.append({"title": title, "source": source or "뉴스", "url": link,
                        "date": pub.strftime("%Y-%m-%d"), "ts": pub.isoformat()})
    return out


GN_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}


def gn_id(url):
    m = re.search(r"news\.google\.com/(?:rss/)?(?:articles|read)/([^?/#]+)", url or "")
    return m.group(1) if m else None


def gn_decode(url):
    """구글 뉴스 중계 주소 → 언론사 원문 주소. 실패하면 None"""
    gid = gn_id(url)
    if not gid:
        return url
    try:  # 예전 형식: 주소가 base64 안에 그대로 들어 있음
        import base64
        raw = base64.urlsafe_b64decode(gid + "=" * (-len(gid) % 4))
        m = re.search(rb"https?://[\x21-\x7e]+", raw)
        if m and not raw[4:].startswith(b"AU_yqL"):
            return m.group(0).decode()
    except Exception:
        pass
    try:  # 새 형식: 페이지의 서명·시각으로 batchexecute 요청
        h = None
        for base in ("https://news.google.com/articles/", "https://news.google.com/rss/articles/"):
            try:
                h = urllib.request.urlopen(urllib.request.Request(base + gid, headers=GN_UA), timeout=15).read().decode("utf-8", "ignore")
                if "data-n-a-sg" in h:
                    break
            except Exception:
                h = None
        if not h:
            return None
        sg = re.search(r'data-n-a-sg="([^"]+)"', h).group(1)
        ts = re.search(r'data-n-a-ts="([^"]+)"', h).group(1)
        inner = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
                 '"X","X",1,[1,1,1],1,1,null,0,0,null,0],"%s",%s,"%s"]' % (gid, ts, sg))
        body = urllib.parse.urlencode({"f.req": json.dumps([[["Fbv4je", inner, None, "generic"]]])}).encode()
        req = urllib.request.Request("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=body,
                                     headers=dict(GN_UA, **{"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"}))
        r = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "ignore")
        arr = json.loads(r.split("\n\n", 1)[1])
        real = json.loads(arr[0][2])[1]
        return real if real.startswith("http") and "news.google.com" not in real else None
    except Exception as e:
        print("  ! 원문 주소 변환 실패", gid[:20], e, file=sys.stderr)
        return None


def resolve_links(rows, cache, budget):
    """rows의 url 중 구글 뉴스 주소를 원문으로 바꿈. cache: {gid: 원문 or ""(실패)}"""
    used = 0
    for a in rows:
        gid = gn_id(a.get("url"))
        if not gid:
            continue
        if gid not in cache or (cache[gid] == "" and used < budget):
            if used >= budget:
                continue
            cache[gid] = gn_decode(a["url"]) or ""
            used += 1
            time.sleep(0.4)
        if cache.get(gid):
            a["url"] = cache[gid]
    return used


NAVER_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
            "Accept-Language": "ko-KR,ko;q=0.9"}


def _nv_time(t):
    """네이버 표시 시각('3시간 전', '2026.08.20.') → datetime"""
    t = t.strip()
    m = re.match(r"(\d+)\s*(분|시간|일|주)\s*전", t)
    if m:
        n = int(m.group(1)); u = m.group(2)
        d = {"분": dt.timedelta(minutes=n), "시간": dt.timedelta(hours=n), "일": dt.timedelta(days=n), "주": dt.timedelta(weeks=n)}[u]
        return NOW - d
    m = re.match(r"(20\d\d)\.(\d{1,2})\.(\d{1,2})", t)
    if m:
        return dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 12, tzinfo=KST)
    return None


def naver_news(q):
    """네이버 뉴스 검색 첫 화면(최신순). 실제 기사 시각을 쓰므로 날짜가 정확함"""
    out, seen = [], set()
    url = "https://search.naver.com/search.naver?" + urllib.parse.urlencode({"where": "news", "query": q, "sort": "1"})
    try:
        req = urllib.request.Request(url, headers=NAVER_UA)
        h = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
    except Exception as e:
        print("  ! 네이버 실패", q, e, file=sys.stderr)
        return out
    press, when = "", None
    tok = re.compile(
        r'profile-info-title-text">.*?<span[^>]*>([^<]+)</span>'
        r'|profile-info-subtext">(?:<[^>]+>)*([^<]*?(?:전|\d{4}\.\d{1,2}\.\d{1,2}\.?))<'
        r'|<a[^>]+href="([^"]+)"[^>]*data-heatmap-target="\.tit"[^>]*>(.*?)</a>', re.S)
    for m in tok.finditer(h):
        if m.group(1):
            press, when = html.unescape(m.group(1)).strip(), None
        elif m.group(2):
            tt = _nv_time(m.group(2))
            if tt:
                when = tt
        elif m.group(3):
            link = html.unescape(m.group(3))
            title = html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", "", m.group(4).split('</span>')[0]))).strip()
            if not title or link in seen or not when:
                continue
            seen.add(link)
            out.append({"title": title, "source": press or "뉴스", "url": link,
                        "date": when.strftime("%Y-%m-%d"), "ts": when.isoformat()})
    time.sleep(0.5)
    return out


def naver_api(q, n=50):
    """네이버 검색 오픈API(공식). 깃허브 서버에서도 동작. NAVER_ID/NAVER_SECRET 필요"""
    cid, sec = os.environ.get("NAVER_ID", "").strip(), os.environ.get("NAVER_SECRET", "").strip()
    if not cid or not sec:
        return None
    url = "https://openapi.naver.com/v1/search/news.json?" + urllib.parse.urlencode({"query": q, "display": str(n), "sort": "date"})
    try:
        req = urllib.request.Request(url, headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec})
        body = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
    except Exception as e:
        print("  ! 네이버API 실패", q, type(e).__name__, file=sys.stderr)
        return []
    out = []
    for it in body.get("items", []):
        title = html.unescape(re.sub("<[^>]+>", "", it.get("title", ""))).strip()
        link = it.get("originallink") or it.get("link")
        try:
            pub = dt.datetime.strptime(it["pubDate"], "%a, %d %b %Y %H:%M:%S %z").astimezone(KST)
        except Exception:
            continue
        host = urllib.parse.urlparse(link).netloc.replace("www.", "")
        out.append({"title": title, "source": PRESS.get(host, host), "url": link,
                    "date": pub.strftime("%Y-%m-%d"), "ts": pub.isoformat()})
    time.sleep(0.15)
    return out


PRESS = {"yna.co.kr": "연합뉴스", "news1.kr": "뉴스1", "asiae.co.kr": "아시아경제", "newsis.com": "뉴시스", "mk.co.kr": "매일경제",
         "hankyung.com": "한국경제", "chosun.com": "조선일보", "donga.com": "동아일보", "joongang.co.kr": "중앙일보", "sedaily.com": "서울경제",
         "edaily.co.kr": "이데일리", "mt.co.kr": "머니투데이", "etnews.com": "전자신문", "fnnews.com": "파이낸셜뉴스", "heraldcorp.com": "헤럴드경제",
         "hellodd.com": "헬로디디", "dongascience.com": "동아사이언스", "zdnet.co.kr": "지디넷코리아", "newspim.com": "뉴스핌", "kmib.co.kr": "국민일보",
         "hani.co.kr": "한겨레", "khan.co.kr": "경향신문", "seoul.co.kr": "서울신문", "munhwa.com": "문화일보", "ajunews.com": "아주경제",
         "dt.co.kr": "디지털타임스", "inews24.com": "아이뉴스24", "bloter.net": "블로터", "thelec.kr": "디일렉", "news.kbs.co.kr": "KBS",
         "imnews.imbc.com": "MBC", "news.sbs.co.kr": "SBS", "ytn.co.kr": "YTN", "biz.chosun.com": "조선비즈", "businesspost.co.kr": "비즈니스포스트",
         "newstomato.com": "뉴스토마토", "etoday.co.kr": "이투데이", "nocutnews.co.kr": "노컷뉴스", "ohmynews.com": "오마이뉴스", "segye.com": "세계일보",
         "hankookilbo.com": "한국일보", "kookje.co.kr": "국제신문", "busan.com": "부산일보", "dailian.co.kr": "데일리안", "newsway.co.kr": "뉴스웨이",
         "sisajournal-e.com": "시사저널e", "the-pr.co.kr": "더피알", "spacenews.co.kr": "스페이스뉴스", "newsinspace.co.kr": "뉴스인스페이스"}


def daum_news(q):
    """다음 뉴스 검색(최신순) — 네이버가 막힐 때 대체"""
    url = "https://search.daum.net/search?" + urllib.parse.urlencode({"w": "news", "sort": "recency", "q": q})
    try:
        req = urllib.request.Request(url, headers=NAVER_UA)
        h = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
    except Exception as e:
        print("  ! 다음 실패", q, type(e).__name__, getattr(e, "code", ""), file=sys.stderr)
        return []
    out, seen = [], set()
    for li in re.split(r'<li data-docid=', h)[1:]:
        p = re.search(r'class="tit_item" title="([^"]+)"', li)
        t = re.search(r'class="txt_docinfo">\s*([^<]*?(?:전|\d{4}\.\d{1,2}\.\d{1,2}\.?))\s*<', li)
        a = re.search(r'<a[^>]+class="tit_main[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>|<a[^>]+href="([^"]+)"[^>]+class="tit_main[^"]*"[^>]*>(.*?)</a>', li, re.S)
        if not (p and t and a):
            continue
        link = html.unescape(a.group(1) or a.group(3))
        title = html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", "", a.group(2) or a.group(4)))).strip()
        when = _nv_time(t.group(1))
        if not title or not when or link in seen:
            continue
        seen.add(link)
        out.append({"title": title, "source": html.unescape(p.group(1)), "url": link,
                    "date": when.strftime("%Y-%m-%d"), "ts": when.isoformat()})
    if not out:
        tt = re.search(r"<title>(.*?)</title>", h, re.S)
        print("  - 다음 0건", q, len(h), (tt.group(1).strip()[:60] if tt else ""), file=sys.stderr)
    time.sleep(0.4)
    return out


def verify_date(a):
    """구글 뉴스 날짜는 재수집 시각일 때가 있어 네이버에서 같은 제목을 찾아 실제 날짜로 바꿈"""
    key = norm(a["title"])[:40]
    got = naver_api(a["title"][:60], 10)
    if got is None:
        got = naver_news(a["title"][:60]) or daum_news(a["title"][:60])
    for b in got:
        if norm(b["title"])[:40] == key or difflib.SequenceMatcher(None, norm(b["title"]), norm(a["title"])).ratio() >= 0.85:
            if b["date"] < a["date"]:
                a["date"], a["ts"] = b["date"], b["ts"]
            return a
    return a


def norm(t):
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)|【[^】]*】", " ", t)
    t = re.sub(r"[^\w가-힣 ]", " ", t.lower())
    return re.sub(r"\s+", " ", t).strip()


COMMON = set("""한화에어로스페이스 한화에어로 한화에어 한화에어로스페이 한화 발사체 우주 우주항공청 우주청 누리호 로켓 발사 개발 추진 국내 한국 정부 기업 확대 위한 대한 한화그룹 방위산업 방산업계 우주항공 글로벌 2026년 2027년
spacex rocket launch launches launched the a of to for in on and with its first new s nasa""".split())

GENERIC_KO = set("""협력 맞손 확대 강화 공략 추진 체결 공개 수주 계약 공급 시장 사업 기술 해외 수출 방산 협약 업무협약 mou 나선다 나서 본격 속도 확보 성공 계획 발표
가속 선보 선보여 참가 진출 기반 역량 인프라 서비스 운용 개발 투자 지원 국가 세계 미래 첨단 대표 신규 최초 종합 단독 영상 포토 현장 속보 주가 상승 하락 증권 시총""".split())

GENERIC_EN = set('space falcon rocket launch starship spacex booster first with from that this will mission flight orbit satellite satellites launches'.split())

JOSA = re.compile(r"(으로|에서|에게|까지|부터|이라|라는|하는|했다|한다|하고|와의|과의|에도|으론|로|은|는|이|가|을|를|에|와|과|의|도|만)$")

def toks(t):
    ws = set()
    for w in norm(t).split():
        if re.search("[가-힣]", w) and len(w) > 2:
            ws.add(JOSA.sub("", w))
        ws.add(w)
        ws.update(re.findall('[a-z0-9]{3,}', w))
    return {w for w in ws if len(w) >= 2 and w not in COMMON and w not in GENERIC_KO}

def bigrams(t):
    t = norm(t).replace(" ", "")
    return {t[i:i+2] for i in range(len(t) - 1)}

PLACES = set("""노르웨이 폴란드 미국 독일 프랑스 영국 유럽 호주 루마니아 중국 일본 인도 캐나다 브라질 사우디 중동 이집트 베트남 필리핀 튀르키예 핀란드
에스토니아 스웨덴 이탈리아 스페인 우크라이나 러시아 대만 고흥 순천 창원 대전 서울 제주 전남 경남""".split())

NUMTOK = re.compile(r"\d+(?:[.,]\d+)?(?:조|억|만|종|개국|개|대|기|t|톤|차|호|%)")

COMPANIES = [("한화", "한화"), ("현대로템", "현대로템"), ("로템", "현대로템"), ("페리지", "페리지"), ("이노스페이스", "이노스페이스"),
             ("우나스텔라", "우나스텔라"), ("링크솔루션", "링크솔루션"), ("KAI", "KAI"), ("한국항공우주산업", "KAI"),
             ("LIG", "LIG"), ("쎄트렉", "쎄트렉아이"), ("나라스페이스", "나라스페이스"), ("컨텍", "컨텍"), ("루미르", "루미르"),
             ("스페이스X", "스페이스X"), ("SpaceX", "스페이스X"), ("블루오리진", "블루오리진"), ("Blue Origin", "블루오리진"),
             ("로켓랩", "로켓랩"), ("Rocket Lab", "로켓랩"), ("ULA", "ULA"), ("아리안", "아리안"), ("Ariane", "아리안"),
             ("랜드스페이스", "랜드스페이스"), ("LandSpace", "랜드스페이스"), ("Firefly", "파이어플라이"), ("파이어플라이", "파이어플라이"),
             ("Relativity", "렐러티비티"), ("Stoke", "스토크"), ("Isar", "이자르"), ("RFA", "RFA")]


def companies(t):
    return {v for k, v in COMPANIES if k.lower() in t.lower()}


def similar(a, b):
    ca, cb = companies(a), companies(b)
    if ca and cb and not (ca & cb):
        return False          # 서로 다른 회사 기사는 묶지 않음
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    if difflib.SequenceMatcher(None, na, nb).ratio() >= 0.55:
        return True
    ba, bb = bigrams(a), bigrams(b)
    jac = len(ba & bb) / max(1, len(ba | bb))
    if jac >= 0.33:
        return True
    common = toks(a) & toks(b)
    strong = [w for w in common if ((len(w) >= 3 and re.search('[가-힣]', w)) or (len(w) >= 4 and re.fullmatch('[a-z0-9]+', w) and w not in GENERIC_EN))
              and not any(w != v and v.startswith(w) for v in common) and not any(w.startswith(p) for p in PLACES)]
    nums = set(NUMTOK.findall(a)) & set(NUMTOK.findall(b))
    if nums and (strong or len(common) >= 2 or jac >= 0.15):
        return True          # 같은 숫자(671억, 7종 등) + 같은 핵심어
    if len(strong) >= 2:
        return True
    return len(common) >= 3 or (len(common) >= 2 and jac >= 0.2) or (bool(strong) and jac >= 0.16)


def hid(s):
    return hashlib.sha1(s.encode()).hexdigest()[:16]


def group(items, existing):
    """같은 사건 기사 묶기: 대표 1건 + related (대표·관련 앞부분 제목과 비교)"""
    reps = [x for x in existing]
    for r in reps:  # 예전 데이터의 중복 related 정리
        seen, rel = {norm(r["title"]), r["url"]}, []
        for z in r.get("related", []):
            k = norm(z["title"])
            if z["url"] in seen or k in seen:
                continue
            seen.update([z["url"], k]); rel.append(z)
        r["related"] = rel[:30]
    for a in sorted(items, key=lambda x: x["ts"]):
        k = norm(a["title"])
        if any(a["url"] == r["url"] or k == norm(r["title"]) or any(a["url"] == z["url"] or k == norm(z["title"]) for z in r.get("related", [])) for r in reps):
            continue
        hit = None
        for r in reps:
            if r["cat"] != a["cat"] or abs((dt.date.fromisoformat(r.get("d0", r["date"])[:10]) - dt.date.fromisoformat(a["date"])).days) > 2:
                continue
            if similar(r["title"], a["title"]):
                hit = r
                break
        if hit:
            if len(hit.setdefault("related", [])) < 30:
                hit["related"].append({k2: a[k2] for k2 in ("title", "source", "url", "date", "orig") if a.get(k2)})
            if a["date"] > hit["date"]:
                hit["date"] = a["date"]
            if str(a.get("ts", "")) > str(hit.get("ts", "")):
                hit["ts"] = a.get("ts", "")
        else:
            rep = {"id": hid(a["url"]), "cat": a["cat"], "date": a["date"], "d0": a["date"], "ts": a.get("ts", ""), "source": a["source"],
                   "title": a["title"], "url": a["url"], "summary": "", "related": [],
                   "addedAt": a.get("addedAt") or NOW.isoformat(timespec="minutes")}
            if a.get("orig"):
                rep["orig"] = a["orig"]
            reps.append(rep)
    return reps


OTHER_HANWHA = ["한화시스템", "한화오션", "한화생명", "한화솔루션", "한화손해", "한화투자", "한화이글스", "한화호텔", "한화갤러리아", "한화큐셀", "한화토탈", "한화건설", "한화엔진", "한화비전"]
KR_WORDS = ["발사체", "누리호", "로켓", "우주센터", "발사", "엔진", "우주수송", "이노스페이스", "페리지", "우나스텔라", "발사장", "발사대",
            "우주산업", "우주항공", "우주·방산", "우주 부품", "추진기관", "우주 사업", "우주사업",
            "달 착륙", "달착륙", "착륙선", "달 탐사", "달탐사", "다누리", "로버", "월면", "아르테미스"]
FOREIGN = ["스페이스X", "스페이스x", "머스크", "블루오리진", "로켓랩", "중국", "일본", "미국", "아리안"]
INTL_WORDS = ["launch", "rocket", "starship", "falcon", "neutron", "booster", "engine", "vulcan", "ariane", "new glenn",
              "long march", "h3", "pslv", "gslv", "static fire", "pad", "orbit", "liftoff", "spaceport", "electron", "soyuz", "kairos", "zhuque",
              "lunar", "moon", "lander", "artemis", "rover", "chang'e", "chandrayaan"]
INTL_BAD = ["korea", "goheung", "nuri", "innospace", "kasa", "missile", "ballistic", "strike", "stock", "shares", "ipo", "lockup", "price target", "investor", "earnings", "buy ", "sell "]

def relevant(cat, a):
    t = a["title"]; tl = t.lower()
    if cat == "hanwha":
        return "한화에어로" in t or ("한화" in t and not any(w in t for w in OTHER_HANWHA))
    if cat == "kr":
        if not any(w in t for w in KR_WORDS):
            return False
        if any(w in t for w in FOREIGN) and not any(w in t for w in ["한국", "국내", "누리호", "우주청", "우주항공청", "K-"]):
            a["cat"] = "intl"
        return True
    if cat == "intl":
        return any(w in tl for w in INTL_WORDS) and not any(w in tl for w in INTL_BAD)
    if cat == "kasa":
        a["cat"] = "kr"  # 우주청 관련 언론 기사는 발사체 소식으로
        return ("우주항공청" in t or "우주청" in t) and any(w in t for w in ["공고", "공모", "설명회", "발표", "계획", "위원회", "선정", "지원", "사업"])
    return True

def kasa_board():
    """우주항공청 공지·사업공고·보도자료 게시판 (실패하면 건너뜀)"""
    out = []
    boards = [("https://www.kasa.go.kr/bbs/BBSMSTR_000000000016/list.do", "우주항공청 공지사항"),
              ("https://www.kasa.go.kr/bbs/BBSMSTR_000000000018/list.do", "우주항공청 사업공고"),
              ("https://www.kasa.go.kr/prog/plcyBrf/brief/kor/sub01_01_04/list.do", "우주항공청 보도자료")]
    boards += [(boards[2][0] + "?pageIndex=%d" % p, boards[2][1]) for p in (2, 3)]  # 보도자료는 3쪽(30건)까지
    for url, src in boards:
        try:
            h = fetch(url).decode("utf-8", "ignore")
        except Exception as e:
            print("  ! 우주청 게시판 실패", src, e, file=sys.stderr)
            continue
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            a = re.search(r'href="([^"]*(?:nttId|plcyBrfNo)=[^"]+)"[^>]*>(.*?)</a>', row, re.S)
            if not a:  # 보도자료 게시판: <button onclick="fn_view('577')"> ... <strong>제목</strong>
                v = re.search(r"fn_view\('(\d+)'\).*?<strong[^>]*>(.*?)</strong>", row, re.S)
                if v:
                    a = re.match(r"(.*)\n(.*)", "view.do?plcyBrfNo=%s\n%s" % (v.group(1), v.group(2).replace("\n", " ")))
            d = re.search(r"(20\d\d[.-]\d\d[.-]\d\d)", row)
            if not a or not d:
                continue
            title = html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", a.group(2)))).strip()
            if "사업공고" not in src and any(w in title for w in EXCLUDE["kasa"] + ["채용", "임기제", "면접"]):
                continue  # 사업공고 게시판은 모두 포함
            link = urllib.parse.urljoin(url, html.unescape(a.group(1)))
            link = re.sub(r";jsessionid=[^?]*", "", link)
            if any(o["url"] == link for o in out):
                continue
            out.append({"cat": "kasa", "title": title, "source": src, "url": link,
                        "date": d.group(1).replace(".", "-"), "ts": d.group(1)})
    return out


GLOSSARY = [("Starship", "스타십", ["우주선", "스타쉽"]), ("Super Heavy", "슈퍼헤비", ["슈퍼 헤비", "초중량"]),
            ("Neutron", "뉴트론", ["중성자"]), ("Electron", "일렉트론", ["전자"]), ("New Glenn", "뉴글렌", ["뉴 글렌", "새로운 글렌"]),
            ("Vulcan", "벌컨", ["불칸", "발칸"]), ("Falcon", "팰컨", ["팔콘", "매"]), ("Blue Origin", "블루오리진", ["블루 오리진"]),
            ("Rocket Lab", "로켓랩", ["로켓 랩", "로켓 연구소"]), ("Long March", "창정", ["장정", "롱 마치", "대장정"]),
            ("Firefly", "파이어플라이", ["반딧불이"]), ("Kairos", "카이로스", []), ("Ariane", "아리안", []),
            ("static fire", "정적연소시험", ["정적 화재", "정전기 화재"]), ("booster", "부스터", []), ("scrub", "발사 연기", ["문지르"])]


FIXES = [("launch", ["출시"], "발사"), ("fire", ["해고", "화재"], "점화"), ("scrub", ["스크럽"], "발사 연기"),
         ("pad", ["패드"], "발사대"), ("payload", ["페이로드"], "탑재체"), ("stack", ["스택"], "결합")]


def _fix(en, ko):
    low = en.lower()
    for k, kr, wrong in GLOSSARY:
        if k.lower() in low and kr not in ko:
            for w in wrong:
                if w in ko:
                    ko = ko.replace(w, kr, 1)
                    break
    for k, wrong, kr in FIXES:
        if k in low:
            for w in wrong:
                ko = ko.replace(w, kr)
    ko = ko.replace("발사 연기 발사", "발사 연기").replace("발사 발사", "발사")
    return ko.strip()


def translate_many(texts):
    """여러 제목을 줄바꿈으로 묶어 한 번에 번역 (요청 수 절약)"""
    out = list(texts)
    idx = [i for i, t in enumerate(texts) if t and not re.search("[가-힣]", t)]
    for k in range(0, len(idx), 25):
        chunk = idx[k:k + 25]
        q = "\n".join(texts[i].replace("\n", " ") for i in chunk)
        url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ko&dt=t&q=" + urllib.parse.quote(q)
        for attempt in range(3):
            try:
                data = json.loads(fetch(url, timeout=20).decode("utf-8"))
                joined = "".join(seg[0] for seg in data[0] if seg and seg[0])
                lines = [l for l in joined.split("\n")]
                if len(lines) == len(chunk):
                    for i, l in zip(chunk, lines):
                        out[i] = _fix(texts[i], l)
                break
            except Exception as e:
                print("  ! 번역 재시도", e, file=sys.stderr)
                time.sleep(3 * (attempt + 1))
        time.sleep(1.2)
    return out


KARI_BOARDS = [("https://www.kari.re.kr/kor/article/ATCL87374b48c", "항우연 보도자료"),
               ("https://www.kari.re.kr/kor/article/ATCL90a22172e", "항우연 공지사항"),
               ("https://www.kari.re.kr/kor/article/ATCLd4f64ac47", "항우연 연구사업공고")]
KARI_SPACE = re.compile("위성|발사체|누리호|로켓|추진기관|발사|우주|나로|큐브|규제자유특구|위탁연구|달 착륙|착륙선")
KARI_KEEP_DAYS = 365  # 항우연 게시판은 글이 드물어 1년치 유지
KARI_SKIP = re.compile("채용|명절|청탁|친인척|인사|직원|휴무|개인정보")
DATE_RE = r"(20\d\d)\s*[.\-년]\s*(\d{1,2})\s*[.\-월]\s*(\d{1,2})"


def find_deadline(text):
    for m in re.finditer(r"(제출\s*기한|제출\s*기간|접수\s*기간|신청\s*기간|접수\s*마감|마감\s*일|공모\s*기간|모집\s*기간)", text):
        seg = text[m.end(): m.end() + 80]
        ds = re.findall(DATE_RE, seg)
        if ds:
            y, mo, d = ds[-1] if len(ds) > 1 and ("~" in seg or "∼" in seg) else ds[0]
            return "%s-%02d-%02d" % (y, int(mo), int(d))
    return None


EVENT_RE = re.compile("설명회|포럼|컨퍼런스|콘퍼런스|세미나|워크숍|심포지엄|공청회|간담회|발표회|교류회|박람회|전시회")


def find_event_date(text):
    m = re.search(r"(일\s*시|일\s*정|개최\s*일|기\s*간)\s*[:：]?[^0-9]{0,15}" + DATE_RE, text)
    if m:
        y, mo, d = m.group(2), m.group(3), m.group(4)
        return "%s-%02d-%02d" % (y, int(mo), int(d))
    return None


def make_events(cands, known_events):
    """우주청·항우연 공지 중 포럼·설명회 등 행사 → 일정(event) 항목"""
    out = []
    for c in cands:
        if not EVENT_RE.search(c["title"]):
            continue
        ev = known_events.get(c["url"])
        if ev is None:
            try:
                body = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", fetch(c["url"]).decode("utf-8", "ignore"))))
            except Exception:
                continue
            d = find_event_date(body)
            if not d:
                continue
            ev = {"id": hid("ev" + c["url"]), "cat": "event", "date": c["date"], "source": c["source"], "title": c["title"],
                  "url": c["url"], "eventDate": d, "summary": "", "related": [], "addedAt": NOW.isoformat(timespec="minutes")}
        out.append(ev)
    return out


def kari_boards(known):
    out = []
    for url, src in KARI_BOARDS:
        try:
            h = fetch(url).decode("utf-8", "ignore")
        except Exception as e:
            print("  ! 항우연 게시판 실패", src, e, file=sys.stderr)
            continue
        for m in re.finditer(r'href="(/kor/article/ATCL[0-9a-f]+/\d+)"[^>]*>\s*(?:<strong[^>]*>)?(.*?)</', h, re.S):
            link = "https://www.kari.re.kr" + m.group(1)
            title = html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", m.group(2)))).strip()
            if not title or KARI_SKIP.search(title):
                continue
            tail = h[m.end(): m.end() + 4000].split("/kor/article/ATCL")[0]
            d = re.search(r"(20\d\d-\d\d-\d\d)", tail)
            days = 120 if "보도자료" in src else KARI_KEEP_DAYS
            if not d or dt.date.fromisoformat(d.group(1)) < (NOW - dt.timedelta(days=days)).date():
                continue
            item = known.get(link)
            if item is None:
                body = ""
                try:
                    body = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", fetch(link).decode("utf-8", "ignore"))))
                except Exception:
                    pass
                if not (KARI_SPACE.search(title) or KARI_SPACE.search(body[:1500])):
                    continue  # 항우연은 위성·발사체 관련만
                item = {"id": hid(link), "cat": "kari", "date": d.group(1), "source": src, "title": title, "url": link,
                        "summary": "", "deadline": find_deadline(body), "related": [], "addedAt": NOW.isoformat(timespec="minutes")}
            out.append(item)
    return out


def dday_iso(s):
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s or "")
    return dt.date.fromisoformat(m.group(1)) if m else None


EVENT_WORDS = re.compile("설명회|포럼|컨퍼런스|콘퍼런스|세미나|공청회|심포지엄|워크숍|간담회|교류회|박람회|전시회|토론회")


def find_event(text):
    """본문에서 '일시' 날짜·시간과 '장소' 추출"""
    m = re.search(r"일\s*시\s*[:：]?\s*" + DATE_RE + r"[^0-9]{0,12}(\d{1,2}:\d{2})?", text)
    if not m:
        return None
    d = "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))
    p = re.search(r"장\s*소\s*[:：]?\s*([^\n※]{2,40}?)(?:\s{2,}|\s\d\.|\s[가-하]\.|$)", text)
    return {"eventDate": d, "eventTime": m.group(4) or "", "place": (p.group(1).strip() if p else "")}


def kasa_events(kasa_items, known):
    out = []
    for x in kasa_items:
        if not EVENT_WORDS.search(x["title"]) or "kasa.go.kr" not in x["url"]:
            continue
        key = x["url"]
        if key in known:
            continue
        try:
            body = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", fetch(x["url"]).decode("utf-8", "ignore"))))
        except Exception:
            continue
        ev = find_event(body)
        if ev and (dday_iso(ev["eventDate"]) or NOW.date()) >= NOW.date():
            out.append({"id": hid(key + "ev"), "cat": "event", "date": x["date"], "source": "우주항공청", "title": re.sub(r"\s*개최\s*안내$", "", x["title"]),
                        "url": x["url"], "summary": "", "related": [], "addedAt": NOW.isoformat(timespec="minutes"), **ev})
    return out


G2B_WORDS = ["발사체", "우주", "위성", "로켓", "추진기관", "발사대", "발사장", "궤도", "탑재체", "누리호", "달 탐사", "달착륙", "지상국", "우주센터"]
G2B_SKIP = re.compile(r"위성(방송|안테나 설치|TV)|우주(복|인|산 )|청소|급식|피복|위성도시")


def g2b_bids():
    """조달청 나라장터 입찰공고 (공공데이터포털 API, 깃허브 Secrets의 G2B_KEY 필요)"""
    key = os.environ.get("G2B_KEY", "").strip()
    if not key:
        print("  - G2B_KEY 없음: 나라장터 자동 수집 건너뜀", file=sys.stderr)
        return []
    out, seen, fails = [], set(), 0
    paths = ["/1230000/ad/BidPublicInfoService/", "/1230000/BidPublicInfoService05/", "/1230000/BidPublicInfoService04/"]
    bgn = (NOW - dt.timedelta(days=14)).strftime("%Y%m%d0000")
    end = NOW.strftime("%Y%m%d2359")
    ops = ["getBidPblancListInfoServcPPSSrch", "getBidPblancListInfoThngPPSSrch", "getBidPblancListInfoCnstwkPPSSrch"]
    for word in G2B_WORDS:
        for op in ops:
            q = {"numOfRows": "100", "pageNo": "1", "inqryDiv": "1", "inqryBgnDt": bgn, "inqryEndDt": end,
                 "bidNtceNm": word, "type": "json"}
            url = os.environ.get("G2B_BASE", "http://apis.data.go.kr") + paths[0] + op + "?serviceKey=" + key + "&" + urllib.parse.urlencode(q)
            if fails >= 3:
                break  # 연속 실패면 이번 회차는 건너뜀
            try:
                raw = fetch(url, 15).decode("utf-8", "ignore")
                if raw.lstrip().startswith("<"):
                    print("  ! 나라장터 응답(XML):", re.sub(r"\s+", " ", raw)[:200], file=sys.stderr)
                    fails += 1
                    continue
                body = json.loads(raw)
                fails = 0
                rows = body.get("response", {}).get("body", {}).get("items") or []
                if isinstance(rows, dict):
                    rows = rows.get("item", [])
                if isinstance(rows, dict):
                    rows = [rows]
            except urllib.error.HTTPError as e:
                try:
                    msg = re.sub(r"\s+", " ", e.read().decode("utf-8", "ignore"))[:160]
                except Exception:
                    msg = ""
                print("  ! 나라장터 실패", paths[0], word, op, e.code, msg[:110], file=sys.stderr)
                if (e.code == 404 or "NOT_REGISTERED" in msg) and len(paths) > 1:
                    paths.pop(0); fails = 0  # 다른 주소 형식으로 재시도
                    continue
                fails += 1
                continue
            except Exception as e:
                print("  ! 나라장터 실패", word, op, type(e).__name__, file=sys.stderr)
                fails += 1
                continue
            print("  - 나라장터", word, op[-15:], len(rows), "건", file=sys.stderr)
            for r in rows:
                no = "%s-%s" % (r.get("bidNtceNo", ""), r.get("bidNtceOrd", "00"))
                name = (r.get("bidNtceNm") or "").strip()
                if not name or no in seen or G2B_SKIP.search(name) or not any(w in name for w in G2B_WORDS):
                    continue
                seen.add(no)
                pub = (r.get("bidNtceDt") or "")[:10] or NOW.strftime("%Y-%m-%d")
                close = (r.get("bidClseDt") or "").strip()[:16]
                out.append({"id": hid("g2b" + no), "cat": "g2b", "date": pub, "source": "나라장터", "title": name,
                            "url": r.get("bidNtceDtlUrl") or ("https://www.g2b.go.kr/link/PNPE027_01/single/?bidPbancNo=" + r.get("bidNtceNo", "")),
                            "summary": "", "bidNo": no, "agency": r.get("dminsttNm") or r.get("ntceInsttNm") or "",
                            "deadline": close, "related": [], "addedAt": NOW.isoformat(timespec="minutes")})
            time.sleep(0.2)
    return out


# ── 유튜브: 공식 채널 RSS(최근 15개)만 사용 ─────────────────────────
YT_CHANNELS = [  # (이름, 주소 또는 채널ID, 국내?, 제목 필터)
    ("우주항공청", "https://www.youtube.com/@kasamedia", True, None),
    ("항우연 KARI TV", "https://www.youtube.com/user/KARItelevision", True, None),
    ("한화에어로스페이스", "https://www.youtube.com/@hanwhaaerospaceofficial", True, "우주|발사|누리|위성|로켓|스페이스|space|launch|엔진"),
    ("SpaceX", "UCtI0Hodo5o5dUb67FeUjDeA", False, None),
    ("Rocket Lab", "UCsWq7LZaizhIi-c-Yo_bcpw", False, None),
    ("Blue Origin", "UCVxTHEKKLxNjGcvVaZindlg", False, None),
    ("NASA", "UCLA_DiR1FfKNvjuUpBHmylQ", False, "launch|rocket|artemis|sls|starship|crew|cargo|발사"),
    ("ESA", "UCIBaDdAbGlFDeS33shmlD0A", False, "ariane|vega|launch|rocket"),
    ("NASASpaceflight", "UCSUu1lih2RifWkKtDOJdsBA", False, None),
    ("Everyday Astronaut", "UC6uKrU_WqJ1R2HMTY3LIx5Q", False, None),
    ("Scott Manley", "UCxzC4EngIsMrPmbm6Nxvb-A", False, None),
]
YT_DAYS = 60


def yt_backfill(cid):
    """채널 '동영상' 탭(약 30개)과 업로드 재생목록(최대 100개)에서 지난 영상을 읽는다. 날짜는 'N개월 전' 표기로 어림."""
    hd = dict(UA, **{"Accept-Language": "ko-KR,ko;q=0.9", "Cookie": "PREF=hl=ko&gl=KR"})
    unit = [("년|year|yr", 365), ("개월|month|mo", 30), ("주|week|wk", 7), ("일|day|d", 1), ("시간|hour|h|분|min", 0)]
    TP = r'(\d+) ?(years?|months?|weeks?|days?|hours?|minutes?|yr|mo|wk|d|h|min) ago|(\d+)(년|개월|주|일|시간|분) 전'
    out, seen = [], set()
    for url in ("https://www.youtube.com/channel/%s/videos?hl=ko&gl=KR" % cid,
                "https://www.youtube.com/playlist?list=UU%s&hl=ko&gl=KR" % cid[2:]):
        try:
            h = urllib.request.urlopen(urllib.request.Request(url, headers=hd), timeout=30).read().decode("utf-8", "ignore")
        except Exception as e:
            print("  ! 유튜브 과거분 실패", url[-40:], e, file=sys.stderr)
            continue
        n0 = len(out)
        for ch in re.split(r'"lockupViewModel":\{|"playlistVideoRenderer":\{', h)[1:]:
            vid = re.search(r'/vi/([\w-]{11})/', ch[:600]) or re.search(r'"videoId":"([\w-]{11})"', ch[:3000])
            ti = re.search(r'"title":\{"content":"((?:[^"\\]|\\.)*)"', ch) or re.search(r'"title":\{"runs":\[\{"text":"((?:[^"\\]|\\.)*)"', ch)
            pt = re.search(TP, ch[:20000])
            if not (vid and ti and pt) or vid.group(1) in seen:
                continue
            n = int(pt.group(1) or pt.group(3)); u = pt.group(2) or pt.group(4); days = None
            for pat, d in unit:
                if re.fullmatch("(?:%s)s?" % pat, u):
                    days = d * n; break
            if days is None or days > 400:
                continue
            ts = NOW - dt.timedelta(days=days)
            try:
                title = json.loads('"%s"' % ti.group(1))
            except Exception:
                title = ti.group(1)
            seen.add(vid.group(1))
            out.append({"title": title.strip(), "vid": vid.group(1), "date": ts.date().isoformat(),
                        "ts": ts.isoformat(timespec="minutes"), "approx": True})
        print("  유튜브 과거분", "재생목록" if "playlist" in url else "동영상탭", len(out) - n0, len(h), file=sys.stderr)
    return out


def youtube(old_videos, idcache):
    out, ok = [], set()
    for name, ref, kr, flt in YT_CHANNELS:
        cid = ref if ref.startswith("UC") else idcache.get(ref)
        try:
            if not cid:
                h = fetch(ref).decode("utf-8", "ignore")
                m = re.search(r'<link rel="canonical" href="https://www.youtube.com/channel/(UC[\w-]{22})"', h) \
                    or re.search(r'"channelId":"(UC[\w-]{22})"', h)
                if not m:
                    raise ValueError("채널 ID 없음")
                cid = idcache[ref] = m.group(1)
        except Exception as e:
            print("  ! 유튜브 실패", name, e, file=sys.stderr)
            continue
        try:
            x = fetch("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid).decode("utf-8", "ignore")
            ok.add(name)
        except Exception as e:
            print("  ! 유튜브 피드 실패", name, e, file=sys.stderr)
            if not kr:
                continue
            x = ""
        for ent in re.findall(r"<entry>(.*?)</entry>", x, re.S):
            vid = re.search(r"<yt:videoId>(.*?)</yt:videoId>", ent)
            title = re.search(r"<title>(.*?)</title>", ent, re.S)
            pub = re.search(r"<published>(.*?)</published>", ent)
            if not (vid and title and pub):
                continue
            t = html.unescape(title.group(1)).strip()
            if flt and not re.search(flt, t, re.I):
                continue
            ts = dt.datetime.fromisoformat(pub.group(1)).astimezone(NOW.tzinfo)
            if not kr and ts < NOW - dt.timedelta(days=YT_DAYS):
                continue
            out.append({"ch": name, "kr": kr, "title": t, "vid": vid.group(1),
                        "url": "https://www.youtube.com/watch?v=" + vid.group(1),
                        "date": ts.date().isoformat(), "ts": ts.isoformat(timespec="minutes")})
        if kr:  # 국내 채널: 예전 영상도 유지 + 채널 영상 목록에서 과거분 보충
            have = {v["vid"] for v in out}
            for v in old_videos:
                if v["ch"] == name and v["vid"] not in have and v["date"] >= (NOW - dt.timedelta(days=400)).date().isoformat():
                    out.append(v); have.add(v["vid"])
            try:
                for v in yt_backfill(cid):
                    if v["vid"] in have or (flt and not re.search(flt, v["title"], re.I)):
                        continue
                    v.update(ch=name, kr=True, url="https://www.youtube.com/watch?v=" + v["vid"])
                    out.append(v); have.add(v["vid"])
            except Exception as e:
                print("  ! 유튜브 과거분 실패", name, e, file=sys.stderr)
        print("  유튜브", name, sum(1 for v in out if v["ch"] == name), "개", file=sys.stderr)
    # 실패한 채널은 이전 목록 유지
    cut = (NOW - dt.timedelta(days=YT_DAYS)).date().isoformat()
    out += [v for v in old_videos if v["ch"] not in ok and (v.get("kr") or v["date"] >= cut)]
    prev = {v["vid"]: v for v in old_videos}
    for v in out:  # 번역은 이전 결과 재사용
        if v["vid"] in prev and prev[v["vid"]].get("orig"):
            v["orig"], v["title"] = prev[v["vid"]]["orig"], prev[v["vid"]]["title"]
    new = [v for v in out if not v["kr"] and not v.get("orig")]
    if new:
        ko = translate_many([v["title"] for v in new])
        for v, t in zip(new, ko):
            if t != v["title"]:
                v["orig"], v["title"] = v["title"], t
    seen, uniq = set(), []
    for v in out:
        if v["vid"] not in seen:
            seen.add(v["vid"]); uniq.append(v)
    uniq.sort(key=lambda v: v["ts"], reverse=True)
    return uniq


def main():
    try:
        old = json.load(open(DATA, encoding="utf-8"))
    except Exception:
        old = {"items": []}
    items = old.get("items", [])
    cutoff = (NOW - dt.timedelta(days=KEEP_DAYS)).date()

    keep = []
    for x in items:
        if x["cat"] == "event":
            if (dday_iso(x.get("eventDate")) or NOW.date()) >= NOW.date():
                keep.append(x)  # 지난 행사는 정리
        elif x["cat"] in ("conf", "g2b", "kari"):
            keep.append(x)
        elif x["cat"] == "event":
            if dt.date.fromisoformat(x["eventDate"]) >= NOW.date():
                keep.append(x)  # 학회·나라장터는 수동/별도 관리
        elif dt.date.fromisoformat(x["date"][:10]) >= cutoff:
            keep.append(x)
    items = keep

    fresh = []
    for cat, qs in QUERIES.items():
        for q, lang in qs:
            got = gnews(q, lang)
            if lang == "ko":
                nv = naver_api(q)
                if nv is None:
                    nv = naver_news(q) or daum_news(q)
                got = [dict(x, via="google") for x in got] + nv
            for a in got:
                if dt.date.fromisoformat(a["date"]) < cutoff:
                    continue
                a["cat"] = cat
                if any(w in a["title"] for w in EXCLUDE.get(cat, [])):
                    continue
                if not relevant(cat, a):
                    continue
                fresh.append(a)
    kb = kasa_board()
    fresh += kb
    known_ev = {x["url"] for x in items if x["cat"] == "event"}
    new_events = kasa_events(kb, known_ev)

    # 카테고리 간 중복 제거: 한화 > 국내 > 우주청 > 해외 순으로 우선
    seen, uniq = set(), []
    for a in sorted(fresh, key=lambda x: (["hanwha", "kr", "kasa", "intl"].index(x["cat"]), x.get("via") == "google")):
        k = norm(a["title"])
        if a["url"] in seen or k in seen:
            continue
        seen.update([a["url"], k])
        uniq.append(a)

    # 구글에서만 잡힌 국내 기사는 네이버로 실제 날짜 확인 (옛 기사가 최신으로 뜨는 문제 방지)
    stale = set(old.get("stale", []))  # 날짜 확인 결과 옛 기사로 밝혀진 주소 (다시 넣지 않음)
    known_urls = {x["url"] for x in items} | {r["url"] for x in items for r in x.get("related", [])}
    todo = [a for a in uniq if a.get("via") == "google" and a["url"] not in known_urls and a["url"] not in stale]
    for a in todo[:int(os.environ.get("VERIFY_MAX", "60"))]:
        verify_date(a)
    if os.environ.get("VERIFY_EXISTING"):
        for x in items:
            if x["cat"] in ("hanwha", "kr", "kasa") and not x["source"].startswith("우주항공청"):
                verify_date(x)
    stale |= {a["url"] for a in uniq + items if a["cat"] in ("hanwha", "kr", "kasa", "intl") and dt.date.fromisoformat(a["date"][:10]) < cutoff}
    uniq = [a for a in uniq if a["url"] not in stale]
    uniq = [a for a in uniq if dt.date.fromisoformat(a["date"]) >= cutoff and a["date"] <= NOW.strftime("%Y-%m-%d")]
    items = [x for x in items if x["cat"] not in ("hanwha", "kr", "kasa", "intl") or dt.date.fromisoformat(x["date"][:10]) >= cutoff]

    known_events = {x["url"]: x for x in items if x["cat"] == "event"}
    existing = [x for x in items if x["cat"] not in ("conf", "g2b", "kari", "event")]
    others = [x for x in items if x["cat"] in ("conf", "event")]
    bids = {x["bidNo"]: x for x in items if x["cat"] == "g2b"}
    for b in g2b_bids():
        bids.setdefault(b["bidNo"], b)
    others += list(bids.values())
    known_kari = {x["url"]: x for x in items if x["cat"] == "kari"}
    kari = kari_boards(known_kari)
    if not kari:  # 접속 실패 시 기존 유지
        kari = [x for x in known_kari.values() if dt.date.fromisoformat(x["date"]) >= NOW.date() - dt.timedelta(days=KARI_KEEP_DAYS)]
    others += kari + new_events
    evs = make_events([a for a in uniq if a["cat"] == "kasa" and a["source"].startswith("우주항공청")] + kari, known_events)
    got = {e["url"] for e in evs}
    evs += [e for e in known_events.values() if e["url"] not in got and dt.date.fromisoformat(e["eventDate"]) >= NOW.date()]
    others += [e for e in evs if dt.date.fromisoformat(e["eventDate"]) >= NOW.date()]
    # 기존 묶음을 풀어서 새 기사와 함께 처음부터 다시 묶음 (규칙이 바뀌어도 일관되게)
    flat = []
    for x in existing:
        flat.append({"cat": x["cat"], "title": x["title"], "source": x["source"], "url": x["url"], "date": x["date"][:10],
                     "ts": x.get("ts") or x["date"][:10] + "T09:00", "orig": x.get("orig"), "addedAt": x.get("addedAt")})
        for z in x.get("related", []):
            flat.append({"cat": x["cat"], "title": z["title"], "source": z.get("source", ""), "url": z["url"],
                         "date": (z.get("date") or x["date"])[:10], "ts": (z.get("date") or x["date"])[:10] + "T09:00",
                         "orig": z.get("orig"), "addedAt": x.get("addedAt")})
    have = {f["url"] for f in flat}
    new_rows = [a for a in uniq if a["url"] not in have]
    # 구글 뉴스 중계 주소는 사내망·앱에서 빈 화면이라 언론사 원문 주소로 바꿈
    gcache = old.get("gnmap", {})
    n_new = resolve_links(new_rows, gcache, int(os.environ.get("GN_NEW_MAX", "150")))
    new_rows = [a for a in new_rows if not gn_id(a["url"])]  # 원문을 못 찾은 새 기사는 넣지 않음
    n_old = resolve_links(sorted(flat, key=lambda f: f["date"], reverse=True), gcache, int(os.environ.get("GN_OLD_MAX", "120")))
    print("  원문 주소 변환 시도", n_new, "+", n_old, "건, 남은 중계 주소", sum(1 for f in flat if gn_id(f["url"])), file=sys.stderr)
    dedup, seen_f = [], set()
    for f in flat:  # 변환 후 같은 주소가 된 기사 정리
        if f["url"] in seen_f:
            continue
        seen_f.add(f["url"]); dedup.append(f)
    flat = dedup
    have = {f["url"] for f in flat}
    merged = group(flat + [a for a in new_rows if a["url"] not in have], [])

    uniq_o, seen_o = [], set()
    for x in others:  # 같은 행사·공고가 여러 번 들어가지 않게
        k = (x["cat"], x["url"], x.get("eventDate") or x.get("bidNo") or x["title"])
        if k in seen_o:
            continue
        seen_o.add(k); uniq_o.append(x)
    res = uniq_o
    for cat, n in MAX_PER_CAT.items():
        c = sorted([x for x in merged if x["cat"] == cat], key=lambda x: x["date"], reverse=True)[:n]
        res += c
    # g2b 마감 7일 지난 공고 정리
    def g2b_ok(x):
        m = re.match(r"(\d{4}-\d{2}-\d{2})", x.get("deadline") or "")
        return not m or dt.date.fromisoformat(m.group(1)) >= (NOW - dt.timedelta(days=7)).date()
    res = [x for x in res if x["cat"] != "g2b" or g2b_ok(x)]

    # 해외 기사 번역 (새 항목만)
    slots = []
    for x in res:
        if x["cat"] != "intl":
            continue
        if not x.get("orig"):
            slots.append(x)
        slots += [r for r in x.get("related", []) if not r.get("orig")]
    if slots:
        ko = translate_many([z["title"] for z in slots])
        for z, t in zip(slots, ko):
            if t != z["title"]:
                z["orig"], z["title"] = z["title"], t

    for x in res:
        x.pop("d0", None)
    live = {gn_id(u) for u in stale} | {gn_id(f["url"]) for f in flat}
    gcache = {k: v for k, v in gcache.items() if v and k not in live} | {k: v for k, v in gcache.items() if k in live}
    gcache = dict(list(gcache.items())[-4000:])
    out = {"updatedAt": NOW.isoformat(timespec="minutes"), "items": res, "stale": sorted(stale)[-3000:], "gnmap": gcache}
    if old.get("roadmap"):
        out["roadmap"] = old["roadmap"]  # 로드맵은 직접 관리
    ytc = dict(old.get("ytc") or {})
    out["videos"] = youtube(old.get("videos") or [], ytc)
    out["ytc"] = ytc
    json.dump(out, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    cnt = {c: sum(1 for x in res if x["cat"] == c) for c in ["kr", "intl", "hanwha", "kasa", "kari", "event", "g2b", "conf"]}
    print("완료", cnt)


if __name__ == "__main__":
    main()
