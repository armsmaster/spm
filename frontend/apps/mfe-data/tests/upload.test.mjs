import { test } from 'node:test'
import assert from 'node:assert/strict'
import { normalize, sendTransfer, takeTransfer } from '../src/upload.ts'

const fund = { management_company: 'УК', name: 'Фонд' }
const product = { issuer_group: 'Банк' }

test('bare cards and arrays are wrapped for their own service', () => {
  for (const input of [fund, [fund], { funds: [fund] }]) {
    assert.deepEqual(normalize(input, 'catalog'), {
      domain: 'funds', envelope: { format: 'pfm.funds.v1', funds: [fund], mode: 'merge' },
    })
  }
  assert.deepEqual(normalize([product], 'funds').envelope, { format: 'spm.products.v1', products: [product] })
})

test('explicit mode, source and updates by ID survive the switch once', () => {
  const envelope = { funds: [{ investfunds_id: 123 }], format: 'pfm.funds.v1', mode: 'upsert', source: 'test' }
  const file = { ...normalize(envelope, 'catalog'), name: 'sample.json' }
  sendTransfer(file)
  assert.deepEqual(takeTransfer('funds'), { domain: 'funds', envelope, name: 'sample.json' })
  assert.equal(takeTransfer('funds'), null)
})

test('mixed collections, mismatched formats and empty files are rejected', () => {
  for (const input of [[product, fund], { products: [product], funds: [] },
    { format: 'pfm.funds.v1', products: [product] }, { funds: [product] }, [], null]) {
    assert.throws(() => normalize(input, 'catalog'))
  }
})
