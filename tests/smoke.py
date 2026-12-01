"""화면 스모크 테스트. 사용: python3 tests/smoke.py [섹션...]
index.html을 로컬 서버로 띄우고 헤드리스 크롬에서 확인한다. 픽스처 에세이는 localStorage(ielts.essays)에 주입."""
import json, sys, threading, functools, http.server, socketserver, pathlib, time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIX = json.loads((ROOT / "tests/fixtures/essays.json").read_text())
fails = []

def check(name, cond, info=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  [{info}]"))
    if not cond: fails.append(name)

def serve():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Q, directory=str(ROOT))
    s = socketserver.TCPServer(("127.0.0.1", 0), h); threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_address[1]}/index.html"

def page_with(browser, url, essays=True, extra=None):
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    init = "localStorage.clear();" if not essays else f"if(!sessionStorage.seeded){{localStorage.clear();localStorage.setItem('ielts.essays',{json.dumps(json.dumps(FIX))});sessionStorage.seeded=1}}"
    if extra: init += extra
    ctx.add_init_script("if(window===window.top){" + init + "}")
    ctx.route("https://www.youtube-nocookie.com/**", lambda r: r.fulfill(status=200, body=""))
    p = ctx.new_page(); errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errs.append(m.text))
    p.set_default_timeout(4000); p.goto(url); p.wait_for_timeout(300)
    return p, errs

def go(p, h): p.evaluate(f"location.hash='{h}'"); p.wait_for_timeout(150)

def shell(b, url):
    p, errs = page_with(b, url)
    check("앱 이름 IELTS Trainer", p.title() == "IELTS Trainer" and p.inner_text("nav .brand") == "IELTS Trainer", p.title())
    tabs = p.locator("nav.tabs a:not(.brand)").all_inner_texts()
    check("상단 탭 6개 순서", tabs == ["오늘", "리딩", "리스닝", "스피킹", "라이팅", "기록"], tabs)
    for h in ["#today", "#reading", "#listening", "#speaking", "#writing", "#log"]:
        go(p, h); check(f"{h} 렌더", p.locator("main h1").count() == 1)
    go(p, "#reading"); check("리딩 준비 중", "준비 중" in p.inner_text("main"))
    go(p, "#today"); check("오늘: 전체 카드 수 7", "7" in p.inner_text("#dueTotal"), p.inner_text("main")[:200])
    go(p, "#log"); check("기록: 토큰 입력칸", p.locator("#tok").count() == 1)
    check("기록: 저장소 기본값", p.input_value("#repo") == "bom5252/ielts-study-data")
    go(p, "#writing"); sub = p.locator("nav.sub a").all_inner_texts()
    check("라이팅 하위 탭", sub == ["에세이", "표현 카드", "다시 짜보기", "써보기", "북마크"], sub)
    check("콘솔 에러 없음", not errs, errs)
    p2, errs2 = page_with(b, url, essays=False)
    go(p2, "#writing"); check("토큰·캐시 없음 → 안내", "기록 탭" in p2.inner_text("main"))
    check("빈 상태 콘솔 에러 없음", not errs2, errs2)

def mock_gh(ctx, status=200, essays=None, puts=None):
    import base64
    def h(route):
        r = route.request; u = r.url
        if status != 200: return route.fulfill(status=status, body="{}")
        if "/contents/" not in u: return route.fulfill(status=200, content_type="application/json", body="{}")
        if r.method == "PUT":
            if puts is not None: puts.append(json.loads(r.post_data))
            return route.fulfill(status=201, content_type="application/json", body=json.dumps({"content": {"sha": "new"}}))
        if u.endswith("essays.json"):
            return route.fulfill(status=200, content_type="application/json", body=json.dumps({"sha": "e1", "content": base64.b64encode(json.dumps(essays or FIX, ensure_ascii=False).encode()).decode()}))
        return route.fulfill(status=404, body="{}")
    ctx.route("https://api.github.com/**", h)

def sync(b, url):
    tok = "localStorage.setItem('ielts.sync',JSON.stringify({repo:'bom5252/ielts-study-data',token:'t'}));"
    ctx = b.new_context(); ctx.add_init_script("if(!sessionStorage.s){localStorage.clear();" + tok + "sessionStorage.s=1}")
    puts = []; mock_gh(ctx, puts=puts); p = ctx.new_page(); p.set_default_timeout(4000)
    p.goto(url + "#writing"); p.wait_for_timeout(600)
    check("토큰 있음 → API에서 에세이 불러옴(한글 포함)", "도시 공원과 텃밭" in p.inner_text("main"))
    p.reload(); p.wait_for_timeout(300)
    check("불러온 에세이 캐시됨", p.evaluate("JSON.parse(localStorage.getItem('ielts.essays')).length") == 2)
    p.evaluate("addLog('card')"); p.wait_for_timeout(3200)
    check("변경 후 progress.json PUT", len(puts) >= 1 and "content" in puts[-1])
    ctx2 = b.new_context(); ctx2.add_init_script("localStorage.clear();" + tok)
    mock_gh(ctx2, status=401); p2 = ctx2.new_page(); p2.set_default_timeout(4000)
    p2.goto(url + "#log"); p2.wait_for_timeout(600)
    check("401 → 토큰 안내 문구", "토큰이 맞지 않거나" in p2.inner_text("#syncStatus"))
    ctx3 = b.new_context(); ctx3.add_init_script("localStorage.clear();" + tok)
    mock_gh(ctx3, status=404); p3 = ctx3.new_page(); p3.set_default_timeout(4000)
    p3.goto(url + "#log"); p3.wait_for_timeout(600)
    check("404(저장소 없음·권한 없음) → 저장소 안내", "저장소를 찾을 수 없어요" in p3.inner_text("#syncStatus"), p3.inner_text("#syncStatus"))
    p2.goto(url + "#writing"); p2.wait_for_timeout(400)
    check("401이어도 화면 정상", "기록 탭" in p2.inner_text("main"))

def essay(b, url):
    p, errs = page_with(b, url)
    go(p, "#writing"); m = p.inner_text("main")
    check("목록에 영어 문제 없음", "Some people think" not in m and "Handwriting" not in m)
    check("목록 숙련도 점 4개", p.locator(".essay-row").first.locator(".dots i").count() == 4)
    go(p, "#essay-901")
    check("문제 표시", "vegetable gardens" in p.inner_text(".question"))
    check("문단 4개", p.locator(".para").count() == 4)
    check("영어 문단 처음엔 가려짐", p.locator(".para .en-body:visible").count() == 0)
    p.locator(".para").nth(1).locator(".para-head").click()
    check("탭하면 펼침", p.locator(".para .en-body:visible").count() == 1)
    p.click("text=모두 펼치기")
    check("모두 펼치기", p.locator(".para .en-body:visible").count() == 4)
    want = p.evaluate("(()=>{const e=essayById('901');return e.paragraphs.reduce((n,q)=>n+highlight(q.sentences.join(' '),e.expressions).filter(s=>s.x!==undefined).length,0)})()")
    check("하이라이트 수 = 매치 수", p.locator(".para .hl").count() == want, f"{p.locator('.para .hl').count()} vs {want}")
    check("종류별 클래스", p.locator(".para .hl-frame").count() >= 1 and p.locator(".para .hl-link").count() >= 1 and p.locator(".para .hl-topic").count() >= 1)
    p.locator(".para .hl-frame").first.click()
    sh = p.inner_text("#sheet")
    check("표현 시트: 뜻·예문 2개", "흔히" in sh and "exams are unfair" in sh and "cars should be banned" in sh)
    p.click("#sheet [data-act=star]"); p.wait_for_timeout(100)
    go(p, "#bookmarks")
    check("북마크 탭에 나옴", "It is often argued that" in p.inner_text("main"))
    go(p, "#essay-901"); p.click("text=모두 펼치기"); p.click("[data-act=editMode]")
    p.fill(".label-input >> nth=1", "바뀐 라벨"); p.locator(".label-input").nth(1).dispatch_event("change")
    p.locator(".rm[data-en='However']").click(); p.wait_for_timeout(100)
    p.evaluate("""(()=>{const el=[...document.querySelectorAll('.para')][1].querySelector('.en-body');const w=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);let n;while((n=w.nextNode())){const i=n.data.indexOf('residents');if(i>=0){const r=document.createRange();r.setStart(n,i);r.setEnd(n,i+9);getSelection().removeAllRanges();getSelection().addRange(r);break}}})()""")
    p.wait_for_timeout(100); p.click("#addSel")
    p.fill("#addKo", "주민"); p.select_option("#addKind", "topic"); p.click("[data-act=addSave]")
    p.reload(); p.wait_for_timeout(300); p.click("text=모두 펼치기")
    hls = p.locator(".para .hl").all_inner_texts()
    check("빼기 유지(새로고침 후)", not any(t.lower() == "however" for t in hls), hls)
    check("선택 → 표현 추가 유지", "residents" in hls, hls)
    check("라벨 수정 유지", "바뀐 라벨" in p.inner_text(".para >> nth=1"))
    check("에세이 화면 콘솔 에러 없음", not errs, errs)

def cards(b, url):
    p, errs = page_with(b, url)
    go(p, "#cards")
    due = p.evaluate("dueCards(allCards(),progress.srs,Date.now()).length")
    check("오늘 범위 카드 수 = dueCards", p.inner_text("#cardCount").strip().startswith(f"{due}"), p.inner_text("#cardCount"))
    front = p.inner_text(".flash")
    cid = p.evaluate("drill.queue[drill.i]"); en = cid.split("|", 1)[1]
    check("앞면: 영어 정답 안 보임", en not in front, front)
    check("앞면: 빈칸 문장", "____" in front, front)
    p.click("text=정답 보기")
    check("뒷면: 영어 정답", en in p.inner_text(".flash"))
    p.click("[data-act=grade][data-g='2']"); p.wait_for_timeout(100)
    st = p.evaluate(f"progress.srs.cards[{json.dumps(cid)}]")
    check("알아 → box 1, due 미래", st and st["box"] == 1 and st["due"] > p.evaluate("Date.now()"), st)
    check("다음 카드로", p.evaluate("drill.queue[drill.i]") != cid and "____" in p.inner_text(".flash"))
    check("남은 수 줄어듦", p.inner_text("#cardCount").strip().startswith(f"{due-1}"), p.inner_text("#cardCount"))
    check("카드 기록 남음", p.evaluate("Object.values(progress.logs).flat().filter(e=>e.what==='card').length") == 1)
    p.click("[data-act=scope][data-s=kind]"); p.select_option("#scopeArg", "link")
    check("종류별(연결어) 4개", p.inner_text("#cardCount").strip().startswith("4"), p.inner_text("#cardCount"))
    p.click("[data-act=scope][data-s=essay]"); p.select_option("#scopeArg", "902")
    check("에세이별(#902) 1개", p.inner_text("#cardCount").strip().startswith("1"), p.inner_text("#cardCount"))
    p.click("[data-act=scope][data-s=bm]")
    check("북마크 없음 → 안내", "북마크" in p.inner_text(".flash-wrap"))
    check("카드 콘솔 에러 없음", not errs, errs)

def rebuild(b, url):
    p, errs = page_with(b, url)
    go(p, "#rebuild")
    check("다시 짜보기 목록", "도시 공원과 텃밭" in p.inner_text("main"))
    go(p, "#rebuild-901")
    outl = p.evaluate("essayById('901').paragraphs.map(q=>q.outlineKo)")
    p.locator(".pick", has_text=outl[2]).click()
    check("틀린 순서 → 다시", p.locator(".picked .pick-done").count() == 0 and "다시" in p.inner_text(".rb"))
    for o in outl: p.locator(".pick:not(.pick-done)", has_text=o).click()
    check("문단 순서 완료 → 문장 순서", "문장 순서" in p.inner_text(".rb"))
    sents = p.evaluate("rb.sents")
    for t in sents: p.locator(".pick:not(.pick-done)", has_text=t).first.click()
    check("문장 순서 완료 → 빈칸", p.locator(".rb input.blank-in").count() > 0)
    want = p.evaluate("(()=>{const e=essayById('901');const s=new Set();e.paragraphs.forEach(q=>highlight(q.sentences.join(' '),e.expressions).forEach(h=>h.x!==undefined&&s.add(h.x)));return s.size})()")
    check("빈칸 수 = 하이라이트된 표현 수", p.locator(".rb input.blank-in").count() == want, f"{p.locator('.rb input.blank-in').count()} vs {want}")
    for inp in p.locator(".rb input.blank-in").all():
        ans = inp.get_attribute("data-a"); inp.fill("wrong answer" if ans == "This is because" else ans.upper() + ".")
    p.click("[data-act=rbCheck]"); p.wait_for_timeout(100)
    cg = p.locator(".rb .good", has_text="community gardens").count()
    check("문장 속 형태(복수형)로 쓴 답 정답", cg == 1)
    check("채점: 틀린 것 정답 표시", "This is because" in p.inner_text(".rb .bad"))
    st = p.evaluate("progress.srs.cards['901|This is because']")
    check("틀린 표현 카드 box 0·지금 복습", st and st["box"] == 0 and st["due"] <= p.evaluate("Date.now()"), st)
    r = p.evaluate("progress.rebuild['901']")
    check("완료 기록(오늘 날짜, 점수)", r and p.evaluate("ymd(Date.now())") in r["dates"] and r["score"] == want - 1, r)
    go(p, "#writing")
    check("목록에 완료 표시", "다시 짜보기 ✓" in p.inner_text(".essay-row >> nth=0"))
    check("다시 짜보기 콘솔 에러 없음", not errs, errs)

def oldtoken(b, url):
    ctx = b.new_context(); ctx.add_init_script("if(!sessionStorage.s){localStorage.clear();localStorage.setItem('sync',JSON.stringify({token:'github_pat_OLD',repo:'Bom5252/english-review-data',last:0}));sessionStorage.s=1}")
    mock_gh(ctx); p = ctx.new_page(); p.set_default_timeout(4000)
    p.goto(url + "#log"); p.wait_for_timeout(300)
    check("기존 앱 토큰 가져오기 버튼", p.locator("[data-act=importOld]").count() == 1)
    p.click("[data-act=importOld]"); p.wait_for_timeout(500)
    sv = p.evaluate("JSON.parse(localStorage.getItem('ielts.sync'))")
    check("토큰 복사·저장소는 ielts-study-data 유지", sv["token"] == "github_pat_OLD" and sv["repo"] == "bom5252/ielts-study-data", sv)
    check("기존 앱 데이터는 그대로", p.evaluate("JSON.parse(localStorage.getItem('sync')).repo") == "Bom5252/english-review-data")
    check("가져온 뒤 동기화 실행", "동기화됨" in p.inner_text("#syncStatus") or "essays.json" in p.inner_text("#syncStatus"), p.inner_text("#syncStatus"))
    check("토큰 있으면 버튼 숨김", p.locator("[data-act=importOld]").count() == 0)

FAKE_TTS = """(()=>{const said=[];window.__said=said;let cur=null;
 window.SpeechSynthesisUtterance=function(t){this.text=t};
 Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{name:'Fake UK',lang:'en-GB'},{name:'Fake US',lang:'en-US'}],
  speak(u){said.push({text:u.text,rate:u.rate,voice:u.voice&&u.voice.name});cur=u},cancel(){window.__cancelled=(window.__cancelled||0)+1;cur=null},speaking:false},configurable:true});
 window.__finish=()=>{const u=cur;cur=null;u&&u.onend&&u.onend()}})();"""

def listen(b, url):
    p, errs = page_with(b, url, extra=FAKE_TTS)
    go(p, "#essay-901")
    s1 = p.evaluate("essayById('901').paragraphs[1].sentences")
    p.locator(".para").nth(1).locator("[data-act=sayPara]").click(); p.wait_for_timeout(50)
    check("문단 듣기: 첫 문장부터", p.evaluate("__said.map(s=>s.text)") == [s1[0]], p.evaluate("__said"))
    check("듣기 버튼 눌러도 문단 안 펼쳐짐", p.locator(".para").nth(1).locator(".en-body:visible").count() == 0)
    check("영국식 목소리 우선", p.evaluate("__said[0].voice") == "Fake UK")
    check("버튼이 멈추기로", "멈추기" in p.locator(".para").nth(1).locator("[data-act=sayPara]").inner_text())
    p.evaluate("__finish()"); p.wait_for_timeout(50)
    check("끝나면 다음 문장", p.evaluate("__said.length") == 2 and p.evaluate("__said[1].text") == s1[1])
    p.click("text=모두 펼치기")
    check("읽는 문장 표시", p.locator(".para >> nth=1").locator(".ln-sent.speaking").inner_text().strip() == s1[1])
    p.locator(".para").nth(1).locator("[data-act=sayPara]").click(); p.wait_for_timeout(50)
    check("멈추기 → 표시 사라짐", p.locator(".ln-sent.speaking").count() == 0 and p.evaluate("window.__cancelled") >= 1)
    n = p.evaluate("__said.length"); p.evaluate("__finish()"); p.wait_for_timeout(50)
    check("멈춘 뒤엔 이어 읽지 않음", p.evaluate("__said.length") == n)
    p.locator(".para").nth(2).locator(".ln-sent").nth(1).dispatch_event("click"); p.wait_for_timeout(50)
    s2 = p.evaluate("essayById('901').paragraphs[2].sentences")
    check("문장 탭 → 그 문장만", p.evaluate("__said[__said.length-1].text") == s2[1])
    p.evaluate("__finish()"); p.wait_for_timeout(50)
    check("한 문장만 읽고 멈춤", p.evaluate("__said[__said.length-1].text") == s2[1])
    p.click("text=속도"); 
    p.locator(".para").nth(3).locator("[data-act=sayPara]").click(); p.wait_for_timeout(50)
    check("속도 바꾸기", p.evaluate("__said[__said.length-1].rate") != 0.95)
    check("듣기 콘솔 에러 없음", not errs, errs)
    p2, _ = page_with(b, url, extra="Object.defineProperty(window,'speechSynthesis',{value:undefined,configurable:true});")
    go(p2, "#essay-901")
    check("음성 미지원 브라우저 → 버튼 없음", p2.locator("[data-act=sayPara]").count() == 0)

def extras(b, url):
    p, errs = page_with(b, url)
    go(p, "#essay-901")
    check("해석은 영어 펼치기 전엔 안 보임", p.locator(".ko-tr:visible").count() == 0)
    p.click("text=모두 펼치기")
    check("문단마다 해석 토글", p.locator(".para .ko-tr").count() == 4)
    p.locator(".para").nth(1).locator(".ko-tr summary").click()
    check("해석 내용", "신선한 농산물" in p.locator(".para").nth(1).locator(".ko-tr").inner_text())
    rv = p.inner_text(".review")
    check("평가 카드 맨 아래", "이 에세이 평가" in rv and "예시가 부족하다" in rv and "예시 한 문장" in rv)
    vids = p.locator(".videos iframe")
    check("관련 영상 임베드", vids.count() == 1 and "abcdefghijk" in vids.first.get_attribute("src"))
    check("영상은 평가 다음(맨 아래)", p.evaluate("(()=>{const r=document.querySelector('.review'),v=document.querySelector('.videos');return !!(r&&v&&(r.compareDocumentPosition(v)&Node.DOCUMENT_POSITION_FOLLOWING))})()"))
    check("영상 메모·제목", "가짜 영상" in p.inner_text(".videos") and "Fake talk" in p.inner_text(".videos"))
    go(p, "#essay-902"); check("영상 없으면 섹션 없음", p.locator(".videos").count() == 0)
    check("평가 없으면 카드 없음", p.locator(".review").count() == 0)
    check("평가·해석 콘솔 에러 없음", not errs, errs)

def write(b, url):
    p, errs = page_with(b, url, extra=FAKE_TTS)
    go(p, "#writing"); sub = p.locator("nav.sub a").all_inner_texts()
    check("하위 탭에 써보기", sub == ["에세이", "표현 카드", "다시 짜보기", "써보기", "북마크"], sub)
    go(p, "#write"); check("써보기 목록", "도시 공원과 텃밭" in p.inner_text("main"))
    go(p, "#write-901")
    s0 = p.evaluate("essayById('901').paragraphs[0].sentences[0]")
    check("필사: 영어 문장 보임", s0 in p.inner_text(".wprompt"))
    p.fill("#wIn", s0.upper()); p.click("[data-act=wCheck]")
    check("필사 정답 100%", "100%" in p.inner_text(".wresult"), p.inner_text(".wresult"))
    p.click("[data-act=wNext]")
    s1 = p.evaluate("essayById('901').paragraphs[0].sentences[1]")
    check("다음 문장", s1 in p.inner_text(".wprompt") and "2 /" in p.inner_text(".wpos"))
    p.reload(); p.wait_for_timeout(300)
    check("위치 기억(새로고침)", s1 in p.inner_text(".wprompt"))
    p.click("[data-act=wMode][data-m=trans]")
    ko0 = p.evaluate("essayById('901').paragraphs[0].sentencesKo[0]")
    pr = p.inner_text(".wprompt")
    check("영작: 한국어만 보이고 영어 안 보임", ko0 in pr and s0 not in pr, pr)
    p.click("[data-act=wHint]")
    check("힌트: 이 문장의 표현", "It is often argued that" in p.inner_text(".whint"))
    p.fill("#wIn", "It is argued that parks should be gardens")
    p.click("[data-act=wCheck]")
    res = p.inner_text(".wresult")
    check("영작 비교: 모범 문장과 빠진 단어 표시", p.locator(".wresult .w-miss").count() >= 3 and "%" in res)
    p.locator(".wresult [data-act=wSay]").click(); p.wait_for_timeout(50)
    check("모범 문장 듣기", p.evaluate("__said[__said.length-1].text") == s0)
    check("기록 남음", p.evaluate("Object.values(progress.logs).flat().filter(e=>e.what==='write').length") == 2)
    go(p, "#write-902"); p.click("[data-act=wMode][data-m=trans]")
    check("다른 에세이 영작도 동작", "요즘은 손으로" in p.inner_text(".wprompt"))
    check("써보기 콘솔 에러 없음", not errs, errs)

def nav(b, url):
    p, errs = page_with(b, url)
    for base, back in [("essay", "#writing"), ("rebuild", "#rebuild"), ("write", "#write")]:
        go(p, f"#{base}-901")
        check(f"{base}: 첫 에세이엔 이전 없음", p.locator(".lnav .lnav-btn.off", has_text="이전").count() == 1)
        p.locator(".lnav a", has_text="다음").click(); p.wait_for_timeout(150)
        check(f"{base}: 다음 → 902", p.evaluate("location.hash") == f"#{base}-902")
        check(f"{base}: 마지막엔 다음 없음", p.locator(".lnav .lnav-btn.off", has_text="다음").count() == 1)
        p.locator(".lnav a", has_text="이전").click(); p.wait_for_timeout(150)
        check(f"{base}: 이전 → 901", p.evaluate("location.hash") == f"#{base}-901")
        p.locator(".lnav a", has_text="목록").click(); p.wait_for_timeout(150)
        check(f"{base}: 목록으로", p.evaluate("location.hash") == back)
    go(p, "#essay-901")
    bot = p.locator(".lnav-bot")
    check("에세이 맨 아래 다음 카드(주제 표시)", bot.count() == 1 and "손글씨의 쇠퇴" in bot.inner_text())
    check("이동 콘솔 에러 없음", not errs, errs)

def vnotes(b, url):
    p, errs = page_with(b, url)
    go(p, "#essay-901")
    check("영상 아래 메모 칸", p.locator(".videos #vnText").count() == 1)
    p.fill("#vnText", "출소자 3분의 2가 3년 안에 재체포"); p.click("[data-act=vnAdd]")
    p.fill("#vnText", "두 번째 메모"); p.click("[data-act=vnAdd]")
    cards = p.locator(".vnote").all_inner_texts()
    check("메모 2개, 최신이 위", len(cards) == 2 and "두 번째" in cards[0], cards)
    check("입력칸 비워짐", p.input_value("#vnText") == "")
    p.reload(); p.wait_for_timeout(300)
    check("새로고침 후 유지", p.locator(".vnote").count() == 2)
    p.locator(".vnote").nth(1).locator("[data-act=vnEdit]").click()
    p.fill("#vnEditText", "고친 메모"); p.click("[data-act=vnSave]")
    check("수정 + 수정됨 표시", "고친 메모" in p.inner_text(".vnote >> nth=1") and "수정됨" in p.inner_text(".vnote >> nth=1"))
    p.locator(".vnote").nth(0).locator("[data-act=vnDel]").click()
    check("삭제는 한 번 더 확인", p.locator(".vnote").count() == 2 and "한 번 더" in p.inner_text(".vnote >> nth=0"))
    p.locator(".vnote").nth(0).locator("[data-act=vnDel]").click()
    check("삭제됨", p.locator(".vnote").count() == 1)
    p.fill("#vnText", "   "); p.click("[data-act=vnAdd]")
    check("빈 메모는 저장 안 함", p.locator(".vnote").count() == 1)
    go(p, "#essay-902"); check("다른 에세이엔 안 보임(영상 없음)", p.locator(".vnote").count() == 0)
    check("메모 콘솔 에러 없음", not errs, errs)

def revised(b, url):
    p, errs = page_with(b, url)
    go(p, "#essay-902")
    check("고쳐 쓴 버전 안내", "6.0" in p.inner_text(".revised") and "Claude" in p.inner_text(".revised"))
    check("원본은 접혀 있음", p.locator(".orig-body:visible").count() == 0)
    p.click(".revised summary")
    check("원본 펼치면 문단별 원문", "Less people write by hand now." in p.inner_text(".revised") and p.locator(".revised .orig-body p").count() == 2)
    go(p, "#essay-901"); check("원본 없는 에세이엔 안내 없음", p.locator(".revised").count() == 0)
    check("원본 콘솔 에러 없음", not errs, errs)

def shots(b, url):
    for scheme in ["light", "dark"]:
        ctx = b.new_context(viewport={"width": 390, "height": 844}, color_scheme=scheme)
        ctx.add_init_script(f"localStorage.setItem('ielts.essays',{json.dumps(json.dumps(FIX))})")
        p = ctx.new_page()
        for h in ["today", "writing", "log"] + [a for a in sys.argv[2:]]:
            p.goto(url + "#" + h); p.wait_for_timeout(400); p.screenshot(path=f"/tmp/shot-{h}-{scheme}.png", full_page=True)
    check("스크린샷 저장", True)

SECTIONS = {"shell": shell, "sync": sync, "essay": essay, "cards": cards, "rebuild": rebuild, "oldtoken": oldtoken, "listen": listen, "extras": extras, "write": write, "nav": nav, "vnotes": vnotes, "revised": revised, "shots": shots}

if __name__ == "__main__":
    url = serve()
    want = [a for a in sys.argv[1:] if a in SECTIONS] or [k for k in SECTIONS if k != 'shots']
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        for s in want: print(f"== {s}"); SECTIONS[s](b, url)
        b.close()
    print(f"\n{'FAIL ' + str(len(fails)) if fails else 'ALL OK'}")
    sys.exit(1 if fails else 0)
