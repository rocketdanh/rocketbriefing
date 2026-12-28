import urllib.request,urllib.parse,json
UA={"User-Agent":"rocketbriefing-linkcheck/1.0 (github.com/rocketdanh)"}
C={
"국제우주정거장 (ISS)":["ko:국제우주정거장"],
"톈궁 (天宫)":["ko:톈궁 우주정거장","ko:톈궁","en:Tiangong space station"],
"Haven-1":["en:Haven-1","en:Vast (company)"],
"Axiom Station":["en:Axiom Station","ko:액시엄 스페이스","en:Axiom Space"],
"Starlab":["en:Starlab Space Station","en:Starlab (space station)"],
"Orbital Reef":["en:Orbital Reef"],
"루나 게이트웨이":["ko:루나 게이트웨이","ko:달 궤도 플랫폼-게이트웨이","en:Lunar Gateway"],
"ROS (러시아 궤도정거장)":["en:Russian Orbital Station"],
"크루 드래건":["ko:크루 드래곤","ko:드래곤 2","en:SpaceX Dragon 2"],
"스타라이너":["ko:CST-100 스타라이너","ko:보잉 스타라이너","en:Boeing Starliner"],
"소유즈 MS":["ko:소유즈 MS","en:Soyuz MS"],
"선저우":["ko:선저우 (우주선)","ko:선저우호","en:Shenzhou (spacecraft)"],
"멍저우":["ko:멍저우","en:Mengzhou"],
"오리온":["ko:오리온 (우주선)","en:Orion (spacecraft)"],
"가간얀":["ko:가간얀","en:Gaganyaan"],
"카고 드래건":["ko:드래곤 2","en:SpaceX Dragon 2"],
"시그너스":["ko:시그너스 (우주선)","en:Cygnus (spacecraft)"],
"프로그레스":["ko:프로그레스 (우주선)","en:Progress (spacecraft)"],
"톈저우":["ko:톈저우","en:Tianzhou (spacecraft)"],
"HTV-X":["ko:HTV-X","en:HTV-X"],
"드림 체이서":["ko:드림 체이서","en:Dream Chaser"],
"ION 위성 캐리어":["en:D-Orbit"],
"Vigoride":["en:Momentus Inc.","en:Momentus Space"],
"Helios":["en:Impulse Space"],
"Mira":["en:Impulse Space"],
"Elytra":["en:Firefly Aerospace"],
"스타십 HLS":["ko:스타십 HLS","en:Starship HLS"],
"블루문":["ko:블루 문 (우주선)","en:Blue Moon (spacecraft)"],
"블루 고스트":["en:Blue Ghost (spacecraft)","en:Blue Ghost Mission 1"],
"Nova-C":["ko:노바-C","en:Nova-C"],
"창어 7호":["ko:창어 7호","en:Chang'e 7"],
"란웨 (揽月)":["en:Lanyue (spacecraft)","en:Lanyue"],
"W 시리즈 캡슐":["en:Varda Space Industries"],
"한국 달 착륙선":["ko:한국형 달 탐사","ko:대한민국의 달 탐사","ko:한국의 달 탐사 계획"],
}
out={}
for name,cands in C.items():
    hit=None
    for c in cands:
        lang,t=c.split(":",1)
        try:
            r=urllib.request.urlopen(urllib.request.Request(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/"+urllib.parse.quote(t.replace(' ','_')),headers=UA),timeout=20)
            j=json.loads(r.read())
            if j.get("type")=="standard" and len(j.get("extract",""))>80:
                hit=j["content_urls"]["mobile"]["page"];break
        except Exception as e: pass
    out[name]=hit
    print("RES",json.dumps([name,hit],ensure_ascii=False))
