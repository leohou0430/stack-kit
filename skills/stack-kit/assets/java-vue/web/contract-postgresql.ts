import { randomUUID } from 'node:crypto'
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import Ajv2020 from 'ajv/dist/2020.js'
import type { AnySchemaObject } from 'ajv'

interface Operation {
  operationId?: string
  parameters?: { in?: string; name?: string; required?: boolean }[]
  requestBody?: {
    content: Record<string, { schema: AnySchemaObject }>
  }
  responses: Record<
    string,
    { content: Record<string, { schema: AnySchemaObject }> }
  >
}

interface Specification {
  paths: Record<string, { get?: Operation; post?: Operation }>
  components: Record<string, unknown>
}

const baseUrl = process.argv[2]
assert.ok(baseUrl, 'Expected application URL')
const spec = JSON.parse(
  readFileSync(new URL('../postgresql/openapi.json', import.meta.url), 'utf8'),
) as Specification
const path = spec.paths['/api/exhibits']
assert.ok(path, 'Expected /api/exhibits')
const list = path.get
const create = path.post
assert.equal(list?.operationId, 'listExhibits')
assert.equal(create?.operationId, 'createExhibit')
assert.ok(
  create.parameters?.some(
    (p) => p.in === 'header' && p.name === 'Idempotency-Key' && p.required,
  ),
)
const ajv = new Ajv2020()
ajv.addKeyword('components')
const compile = (schema: AnySchemaObject) =>
  ajv.compile({ ...schema, components: spec.components } as AnySchemaObject)
const validateList = compile(
  list.responses['200'].content['application/json'].schema,
)
const validateExhibit = compile(
  create.responses['201'].content['application/json'].schema,
)
const validateProblem = compile(
  create.responses['400'].content['application/problem+json'].schema,
)

const listResponse = await fetch(new URL('/api/exhibits?q=', baseUrl), {
  redirect: 'error',
  signal: AbortSignal.timeout(5000),
})
assert.equal(listResponse.status, 200)
assert.equal(
  listResponse.headers.get('content-type')?.split(';')[0],
  'application/json',
)
const listed: unknown = await listResponse.json()
assert.ok(validateList(listed), ajv.errorsText(validateList.errors))

const key = `contract-${randomUUID()}`
const request = {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Idempotency-Key': key,
  },
  body: JSON.stringify({ title: '契约样例', published: true }),
  redirect: 'error' as const,
  signal: AbortSignal.timeout(5000),
}
const first = await fetch(new URL('/api/exhibits', baseUrl), request)
assert.equal(first.status, 201)
assert.equal(
  first.headers.get('content-type')?.split(';')[0],
  'application/json',
)
const created: unknown = await first.json()
assert.ok(validateExhibit(created), ajv.errorsText(validateExhibit.errors))
const replay = await fetch(new URL('/api/exhibits', baseUrl), request)
assert.equal(replay.status, 200)
const repeated: unknown = await replay.json()
assert.deepEqual(repeated, created)

const missingHeader = await fetch(new URL('/api/exhibits', baseUrl), {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ title: '缺少回执键' }),
  redirect: 'error',
  signal: AbortSignal.timeout(5000),
})
assert.equal(missingHeader.status, 400)
assert.equal(
  missingHeader.headers.get('content-type')?.split(';')[0],
  'application/problem+json',
)
const problem: unknown = await missingHeader.json()
assert.ok(validateProblem(problem), ajv.errorsText(validateProblem.errors))
