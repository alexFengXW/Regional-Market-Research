import asyncio
from playwright.async_api import async_playwright
URL='file:///C:/Users/Alexf/.wpscomate/agent/projects/bhs-radar/index.html'
CHROME=r'D:/WPS Comate/scripts/apps/basic/tools/chromium/versions/1.61.0/chromium-1228/chrome-win64/chrome.exe'
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME)
        pg=await b.new_page(viewport={'width':1440,'height':1000})
        await pg.goto(URL, wait_until='load')
        bad=await pg.evaluate('''() => [...document.querySelectorAll('h1,h2,h3,p,a,span,b')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>({tag:e.tagName,cls:e.className,txt:e.textContent.slice(0,40),sw:e.scrollWidth,cw:e.clientWidth})).slice(0,20)''')
        print('overflow',bad)
        for sel in ['.entries','.entry','.countries','.country','.how','.use','.hero-stats']:
            vals=await pg.evaluate('''sel=>[...document.querySelectorAll(sel)].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)]})''',sel)
            print(sel,vals[:6])
        await b.close()
asyncio.run(main())
