import asyncio
from pathlib import Path
from playwright.async_api import async_playwright
BASE=Path('.').resolve()
CHROME=r'D:/WPS Comate/scripts/apps/basic/tools/chromium/versions/1.61.0/chromium-1228/chrome-win64/chrome.exe'
urls=['airport_radar/index.html','airport_radar/leads.html','airport_radar/tenders.html','airport_radar/history.html','airport_radar/economy.html']+[f'airport_radar/country-{x}.html' for x in ('sa','ae','qa','kw','bh','om','iq','jo','lb','sy','ye','cy')]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME)
        pg=await b.new_page()
        for u in urls:
            await pg.goto((BASE/u).as_uri(), wait_until='load')
            print(u, '|', await pg.title())
        await b.close()
asyncio.run(main())
