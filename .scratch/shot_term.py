import asyncio
from playwright.async_api import async_playwright
from pathlib import Path
p=Path('airport_radar/country-ae.html').resolve().as_uri()
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch()
        pg=await b.new_page(viewport={'width':1440,'height':1000}, device_scale_factor=1)
        await pg.goto(p, wait_until='load')
        await pg.check('#cp-t1')
        await pg.wait_for_timeout(400)
        el=await pg.query_selector('#cp-t1')
        row=await pg.evaluate_handle("document.querySelector('#cp-t1').closest('tr').nextElementSibling")
        await row.as_element().screenshot(path='.scratch/term-ae.png')
        await b.close()
asyncio.run(main())
