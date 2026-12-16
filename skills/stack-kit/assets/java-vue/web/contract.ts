import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import Ajv2020 from 'ajv/dist/2020.js'
import type { AnySchemaObject } from 'ajv'

interface Operation {
  operationId?: string
  parameters?: { in?: string; name?: string }[]
  responses: Record<
    string,
    { content: Record<string, { schema: AnySchemaObject }> }
  >
}

interface Specification {
  paths: Record<string, { get?: Operation }>
  components: Record<string, unknown>
}

const baseUrl = process.argv[2]
assert.ok(baseUrl, 'Expected application URL')
const spec = JSON.parse(
  readFileSync(new URL('../api/openapi.json', import.meta.url), 'utf8'),
) as Specification
const operations = Object.entries(spec.paths).filter(
  ([, path]) => path.get?.operationId === 'listExhibits',
)
assert.equal(operations.length, 1, 'Expected one listExhibits GET')
const entry = operations[0]
const [path, { get }] = entry
assert.ok(get)
assert.equal(path, '/api/exhibits')
assert.ok(get.parameters?.some((p) => p.in === 'query' && p.name === 'q'))
const okResponse = get.responses['200']
const badRequest = get.responses['400']
const schema = okResponse.content['application/json'].schema
const problemSchema = badRequest.content['application/problem+json'].schema
const ajv = new Ajv2020()
ajv.addKeyword('components')
const validate = ajv.compile({
  ...schema,
  components: spec.components,
} as AnySchemaObject)
const validateProblem = ajv.compile({
  ...problemSchema,
  components: spec.components,
} as AnySchemaObject)
for (const [query, ids] of [
  [null, ['blue-cube', 'paper-moon']],
  ['', ['blue-cube', 'paper-moon']],
  ['蓝色', ['blue-cube']],
  ['无匹配', []],
] as [string | null, string[]][]) {
  const requestUrl: URL = new URL(path, baseUrl)
  if (query !== null) requestUrl.searchParams.set('q', query)
  const response: Response = await fetch(requestUrl, {
    redirect: 'error',
    signal: AbortSignal.timeout(5000),
  })
  assert.equal(response.status, 200)
  assert.equal(
    response.headers.get('content-type')?.split(';')[0],
    'application/json',
  )
  const body: unknown = await response.json()
  assert.ok(validate(body), ajv.errorsText(validate.errors))
  assert.deepEqual(
    (body as { items: { id: string }[] }).items.map((item) => item.id),
    ids,
  )
}

const invalidUrl = new URL(path, baseUrl)
invalidUrl.searchParams.set('q', 'a'.repeat(101))
const rejected = await fetch(invalidUrl, {
  redirect: 'error',
  signal: AbortSignal.timeout(5000),
})
assert.equal(rejected.status, 400)
assert.equal(
  rejected.headers.get('content-type')?.split(';')[0],
  'application/problem+json',
)
const problem: unknown = await rejected.json()
assert.ok(validateProblem(problem), ajv.errorsText(validateProblem.errors))
