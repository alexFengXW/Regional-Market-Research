import asyncio
from playwright.async_api import async_playwright
URL='file:///C:/Users/Alexf/.wpscomate/agent/projects/bhs-radar/index.html'
CHROME=r'D:/WPS Comate/scripts/apps/basic/tools/chromium/versions/1.61.0/chromium-1228/chrome-win64/chrome.exe'
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME)
        for w,h in [(1440,1000),(390,844)]:
            pg=await b.new_page(viewport={'width':w,'height':h}, device_scale_factor=1)
            await pg.goto(URL, wait_until='load')
            sw=await pg.evaluate('document.documentElement.scrollWidth')
            iw=await pg.evaluate('window.innerWidth')
            print(w,'scrollWidth',sw,'innerWidth',iw,'overflow',sw>iw)
            await pg.screenshot(path=f'.scratch/landing_{w}.png', full_page=(w==390))
            await pg.close()
        await b.close()
asyncio.run(main())
