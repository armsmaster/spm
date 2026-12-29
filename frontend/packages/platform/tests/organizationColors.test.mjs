import assert from 'node:assert/strict'
import { test } from 'node:test'
import { automaticColor, createPalette, luminance, parseHex, similar } from '../src/organizationColors.ts'

test('automatic colors preserve old defaults and are independent of lookup order', () => {
  const names = Array.from({ length: 20 }, (_, i) => 'Эмитент ' + i)
  const colors = names.map((name) => automaticColor('catalog', name))
  assert.equal(automaticColor('catalog', 'Сбер'), '#F2A600')
  assert.deepEqual(names.reverse().map((name) => automaticColor('catalog', name)), colors.reverse())
  assert.ok(new Set(colors).size > 8)
  for (const color of colors) assert.equal(parseHex(color), color)
})

test('manual colors are validated and similar or very light colors can be flagged', () => {
  assert.equal(parseHex(' aabbcc '), '#AABBCC')
  assert.equal(parseHex('#12345678'), null)
  assert.equal(parseHex('#GGGGGG'), null)
  assert.equal(similar('#123456', '#113457'), true)
  assert.equal(similar('#123456', '#FF0000'), false)
  assert.ok(luminance('#FDFDFD') > 0.65)
})

test('an override is scoped to one domain, survives a failed save and can be removed', async () => {
  const issuer = createPalette('catalog')
  const company = createPalette('funds')
  const name = 'Организация'
  const original = issuer.color(name)
  const http = {
    async patch(path, body) {
      assert.equal(path, '/api/catalog/organization-colors')
      return [{ name, count: 1, color: body.changes[name] }]
    },
  }
  await issuer.save(http, new Map([[name, '#ABCDEF']]))
  assert.equal(issuer.color(name), '#ABCDEF')
  assert.equal(company.color(name), original)
  const failing = { async patch() { throw new Error('Отказ') } }
  await assert.rejects(issuer.save(failing, new Map([[name, null]])), /Отказ/)
  assert.equal(issuer.color(name), '#ABCDEF')
  await issuer.save(http, new Map([[name, null]]))
  assert.equal(issuer.color(name), original)
})
