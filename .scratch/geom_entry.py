import asyncio
from playwright.async_api import async_playwright
URL='file:///C:/Users/Alexf/.wpscomate/agent/projects/bhs-radar/index.html'
CHROME=r'D:/WPS Comate/scripts/apps/basic/tools/chromium/versions/1.61.0/chromium-1228/chrome-win64/chrome.exe'
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME)
        pg=await b.new_page(viewport={'width':1440,'height':1000})
        await pg.goto(URL, wait_until='load')
        vals=await pg.evaluate('''() => [...document.querySelectorAll('.entry')].map(e=>{const r=e.getBoundingClientRect();const g=e.querySelector('.go').getBoundingClientRect();const p=e.querySelector('p').getBoundingClientRect();return {t:e.querySelector('h3').textContent,x:Math.round(r.x),w:Math.round(r.width),h:Math.round(r.height),pbottom:Math.round(p.bottom-r.top),gobottom:Math.round(g.bottom-r.top)}})''')
        print(vals)
        await b.close()
asyncio.run(main())
