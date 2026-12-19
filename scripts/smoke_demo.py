"""Browser regression test for the exported Pages file, with no running backend."""

from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "test-results"
URL = (ROOT / "docs/index.html").as_uri()


def check():
    OUTPUT.mkdir(exist_ok=True)
    with sync_playwright() as api:
        browser = api.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1440, "height": 1000}, locale="zh-CN"
        )
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda req: errors.append(req.url)
            if req.url.startswith(("http:", "https:"))
            else None,
        )
        page.goto(URL)
        expect(page.get_by_role("heading", name="城市运行回放")).to_be_visible(
            timeout=20000
        )
        assert page.get_by_role("button", name="保存实验").count() == 0

        def capture(name):
            page.screenshot(path=str(OUTPUT / (name + ".png")), animations="disabled")

        def go(name):
            page.locator("nav").get_by_role("button", name=name, exact=True).click()

        capture("replay")
        go("路网与排班")
        length = page.locator(".readout strong")
        expect(length).to_have_text("572")
        capture("roads")
        page.get_by_role("button", name="交换起终点").click()
        expect(length).to_have_text("186")
        slider = page.get_by_role("slider", name="月里程预算")
        slider.press("Home")
        expect(page.get_by_text("没有满足预算的方案").first).to_be_visible()
        go("需求预测")
        capture("forecast")
        page.goto(URL + "#tour")
        page.reload()
        guide = page.get_by_role("region", name="分步导览")
        questions = [
            "为什么有车",
            "车从哪里来",
            "早高峰",
            "哪辆货车",
            "去程和返程",
            "整个月",
            "复查做过",
            "哪些是真实记录",
        ]
        for i, question in enumerate(questions, 1):
            expect(guide.get_by_role("heading")).to_contain_text(question)
            expect(guide).to_contain_text(f"{i} / 8")
            guide.get_by_role("button", name="下一步" if i < 8 else "结束导览").click()
        expect(guide).to_have_count(0)
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="导航菜单").click()
        go("城市回放")
        expect(page.get_by_role("heading", name="城市运行回放")).to_be_visible()
        assert page.locator("body").evaluate(
            "(el)=>el.scrollWidth<=window.innerWidth+1"
        )
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    check()
