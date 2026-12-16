import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import CatalogPage from '../src/CatalogPage.vue'

afterEach(() => vi.unstubAllGlobals())

describe('CatalogPage', () => {
  it('distinguishes loading, results and an empty result', async () => {
    let resolveFirst!: (response: Response) => void
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(
        () =>
          new Promise<Response>((resolve) => {
            resolveFirst = resolve
          }),
      )
      .mockResolvedValueOnce(Response.json({ items: [] }))
    vi.stubGlobal('fetch', fetchMock)

    const wrapper = mount(CatalogPage)
    expect(wrapper.get('[role="status"]').text()).toBe('正在查询')
    resolveFirst(
      Response.json({ items: [{ id: 'blue-cube', title: '蓝色立方体' }] }),
    )
    await flushPromises()
    expect(wrapper.text()).toContain('蓝色立方体')

    await wrapper.get('input').setValue('无匹配')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('没有匹配的展品。')
  })

  it('shows a failure state and recovers after a retry', async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error('network'))
      .mockResolvedValueOnce(
        Response.json({ items: [{ id: 'paper-moon', title: '纸月亮' }] }),
      )
    vi.stubGlobal('fetch', fetchMock)

    const wrapper = mount(CatalogPage)
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toBe('加载失败，请重试。')

    await wrapper.get('input').setValue('纸')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('纸月亮')
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })
})
