import { neon } from '@neondatabase/serverless'
import { createRemoteJWKSet, jwtVerify } from 'jose'
import snapshot from '../../snapshot.json'

const issuer = 'https://token.actions.githubusercontent.com'
const keys = createRemoteJWKSet(new URL(issuer + '/.well-known/jwks'))
const audience = 'https://no-claude-tracker.vercel.app/api/data'

async function authorized(header) {
  if (!header?.startsWith('Bearer ')) return false
  try {
    const { payload: p } = await jwtVerify(header.slice(7), keys, {
      issuer, audience, algorithms: ['RS256'], requiredClaims: ['exp', 'iat']
    })
    return p.repository_id === '1509291943' && p.ref === 'refs/heads/main'
      && p.workflow_ref === p.repository + '/.github/workflows/refresh.yml@refs/heads/main'
      && ['schedule','workflow_dispatch'].includes(p.event_name)
  } catch { return false }
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control','private, no-store')
  const writer = await authorized(req.headers.authorization)
  if (!writer && (req.method !== 'GET' || req.headers.authorization)) return res.status(403).end()
  if (!['GET','POST','PATCH'].includes(req.method)) return res.status(405).end()
  try {
    const sql = neon(process.env.DATABASE_URL || process.env.POSTGRES_URL)
    if (writer) {
      await sql`CREATE TABLE IF NOT EXISTS license_tracker (id int PRIMARY KEY, stamp bigint NOT NULL, content jsonb NOT NULL)`
      await sql`INSERT INTO license_tracker VALUES (1,${snapshot.at},${JSON.stringify(snapshot)}::jsonb) ON CONFLICT(id) DO NOTHING`
    }
    if (req.method === 'PATCH') {
      const {previous,work,progress} = req.body
      if (!Number.isSafeInteger(previous) || !Array.isArray(work?.pending) ||
          !Number.isSafeInteger(progress?.checked)) return res.status(400).end()
      const result = await sql`UPDATE license_tracker SET content=jsonb_set(content,'{coverage}',
        (content->'coverage') || ${JSON.stringify({incrementalState:work,incremental:progress})}::jsonb)
        WHERE id=1 AND stamp=${previous} RETURNING stamp`
      return result.length ? res.json({saved:true}) : res.status(409).end()
    }
    if (req.method === 'POST') {
      const d = req.body
      if (!Number.isSafeInteger(d?.at) || !Array.isArray(d.rows) || !d.coverage ||
          d.history?.at(-1)?.[0] !== d.at || d.remaining !== 0) return res.status(400).end()
      const result = await sql`UPDATE license_tracker SET stamp=${d.at},content=${JSON.stringify(d)}::jsonb
        WHERE id=1 AND stamp=${d.previous} AND stamp<${d.at} RETURNING stamp`
      if (!result.length) return res.status(409).end()
    }
    const [row] = await sql`SELECT content FROM license_tracker WHERE id=1`
    const state = row.content
    if (!writer) {
      delete state.coverage.cursor
      delete state.coverage.incrementalState
    }
    return res.json({...state, storage:'postgres'})
  } catch {
    return writer ? res.status(503).end() : res.json({...snapshot,storage:'snapshot'})
  }
}
