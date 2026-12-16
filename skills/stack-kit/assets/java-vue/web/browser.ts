import { chromium } from 'playwright'
import assert from 'node:assert/strict'

const baseUrl = process.argv[2]
assert.ok(baseUrl, 'Expected application URL')

const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL })
try {
  const page = await browser.newPage({ viewport: { width: 375, height: 740 } })
  page.setDefaultTimeout(6000)
  const search = async (value: string) => {
    await page.getByRole('searchbox').fill(value)
    await page.getByRole('button', { name: '搜索' }).click()
  }
  await page.goto(baseUrl)
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
    true,
    'Page overflows a narrow viewport',
  )
  await page.getByText('纸月亮').waitFor()

  await page.keyboard.press('Tab')
  assert.equal(
    await page.evaluate(() => document.activeElement?.id),
    'exhibit-query',
  )
  await page.keyboard.type('蓝色')
  await page.keyboard.press('Enter')
  await page.getByText('蓝色立方体').waitFor()
  await page.getByText('纸月亮').waitFor({ state: 'hidden' })

  await search('无匹配')
  await page.getByText('没有匹配的展品。').waitFor()
  for (const status of [500, 200]) {
    await page.route(
      '**/api/exhibits?*',
      (route) => route.fulfill({ status, body: '{' }),
      { times: 1 },
    )
    await search('失败')
    await page.getByRole('alert').waitFor()
    await search('纸月亮')
    await page.getByText('纸月亮').waitFor()
  }
  assert.deepEqual(await page.getByRole('listitem').allTextContents(), [
    '纸月亮',
  ])
} finally {
  await browser.close()
}
