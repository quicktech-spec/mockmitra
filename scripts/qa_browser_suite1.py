import asyncio
import time
import urllib.request
import json
from playwright.async_api import async_playwright


async def main():
    roles = json.loads(urllib.request.urlopen("http://127.0.0.1:8010/roles", timeout=5).read().decode())["roles"]
    wav_path = r"C:\Users\shubh\Documents\ai-interviewer\data\accuracy_benchmarks\en_sample_1.wav"

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-audio-capture={wav_path}",
            ],
        )
        context = await browser.new_context(permissions=["microphone"])
        page = await context.new_page()

        # Redirect frontend's hardcoded localhost:8000 API calls to 127.0.0.1:8010
        await page.route("http://localhost:8000/**", lambda route: route.continue_(url=route.request.url.replace("http://localhost:8000", "http://127.0.0.1:8010")))

        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type in ("error", "warning") else None)

        t0 = time.perf_counter()
        await page.goto("http://127.0.0.1:5183/", wait_until="networkidle")
        title = await page.title()
        print(f"PAGE_LOADED title={title!r} elapsed={time.perf_counter()-t0:.2f}s console_err_warn={len(console_errors)}")

        # Click first role + Continue + Start
        for r in roles[:3]:
            rid = r["id"]
            t_r = time.perf_counter()
            await page.goto("http://127.0.0.1:5183/", wait_until="networkidle")
            rname = r.get("name") or r.get("title") or rid
            card = page.get_by_text(rname).first
            await card.click(timeout=5000)
            cont = page.locator("button:has-text('Continue')").first
            await cont.click(timeout=5000)
            cb = page.locator('input[type="checkbox"]').first
            if await cb.count() > 0:
                await cb.check()
            start_btn = page.locator("button:has-text('Start')").first
            await start_btn.click(timeout=5000)
            await page.wait_for_timeout(3000)
            body_text = await page.locator("body").inner_text()
            has_err = "error" in body_text.lower() and "INVALID" in body_text
            print(f"SUITE1 role={rid} elapsed={time.perf_counter()-t_r:.2f}s has_err={has_err}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
