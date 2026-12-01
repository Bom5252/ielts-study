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
    ctx.add_init_script(init)
    p = ctx.new_page(); errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errs.append(m.text))
    p.set_default_timeout(4000); p.goto(url); p.wait_for_timeout(300)
    return p, errs

def go(p, h): p.evaluate(f"location.hash='{h}'"); p.wait_for_timeout(150)

def shell(b, url):
    p, errs = page_with(b, url)
    tabs = p.locator("nav.tabs a:not(.brand)").all_inner_texts()
    check("상단 탭 6개 순서", tabs == ["오늘", "리딩", "리스닝", "스피킹", "라이팅", "기록"], tabs)
    for h in ["#today", "#reading", "#listening", "#speaking", "#writing", "#log"]:
        go(p, h); check(f"{h} 렌더", p.locator("main h1").count() == 1)
    go(p, "#reading"); check("리딩 준비 중", "준비 중" in p.inner_text("main"))
    go(p, "#today"); check("오늘: 전체 카드 수 7", "7" in p.inner_text("#dueTotal"), p.inner_text("main")[:200])
    go(p, "#log"); check("기록: 토큰 입력칸", p.locator("#tok").count() == 1)
    check("기록: 저장소 기본값", p.input_value("#repo") == "bom5252/ielts-study-data")
    go(p, "#writing"); sub = p.locator("nav.sub a").all_inner_texts()
    check("라이팅 하위 탭", sub == ["에세이", "표현 카드", "다시 짜보기", "북마크"], sub)
    check("콘솔 에러 없음", not errs, errs)
    p2, errs2 = page_with(b, url, essays=False)
    go(p2, "#writing"); check("토큰·캐시 없음 → 안내", "기록 탭" in p2.inner_text("main"))
    check("빈 상태 콘솔 에러 없음", not errs2, errs2)

def mock_gh(ctx, status=200, essays=None, puts=None):
    import base64
    def h(route):
        r = route.request; u = r.url
        if status != 200: return route.fulfill(status=status, body="{}")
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
    p2.goto(url + "#writing"); p2.wait_for_timeout(400)
    check("401이어도 화면 정상", "기록 탭" in p2.inner_text("main"))

def shots(b, url):
    for scheme in ["light", "dark"]:
        ctx = b.new_context(viewport={"width": 390, "height": 844}, color_scheme=scheme)
        ctx.add_init_script(f"localStorage.setItem('ielts.essays',{json.dumps(json.dumps(FIX))})")
        p = ctx.new_page()
        for h in ["today", "writing", "log"] + [a for a in sys.argv[2:]]:
            p.goto(url + "#" + h); p.wait_for_timeout(400); p.screenshot(path=f"/tmp/shot-{h}-{scheme}.png", full_page=True)
    check("스크린샷 저장", True)

SECTIONS = {"shell": shell, "sync": sync, "shots": shots}

if __name__ == "__main__":
    url = serve()
    want = [a for a in sys.argv[1:] if a in SECTIONS] or [k for k in SECTIONS if k != 'shots']
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        for s in want: print(f"== {s}"); SECTIONS[s](b, url)
        b.close()
    print(f"\n{'FAIL ' + str(len(fails)) if fails else 'ALL OK'}")
    sys.exit(1 if fails else 0)
