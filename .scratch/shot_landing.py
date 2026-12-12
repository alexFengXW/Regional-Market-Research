import asyncio
from playwright.async_api import async_playwright
URL='file:///C:/Users/Alexf/.wpscomate/agent/projects/bhs-radar/index.html'
CHROME=r'D:/WPS Comate/scripts/apps/basic/tools/chromium/versions/1.61.0/chromium-1228/chrome-win64/chrome.exe'
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME)
        pg=await b.new_page(viewport={'width':1440,'height':1000}, device_scale_factor=1)
        await pg.goto(URL, wait_until='load')
        await pg.screenshot(path='.scratch/landing_top.png')
        await pg.screenshot(path='.scratch/landing_full.png', full_page=True)
        print(await pg.title())
        print(await pg.evaluate('document.body.scrollHeight'))
        await b.close()
asyncio.run(main())
